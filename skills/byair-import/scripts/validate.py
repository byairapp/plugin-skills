#!/usr/bin/env python3
"""Read-only byAir CSV validation. No API calls or file uploads."""
import argparse
import csv
import io
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

CONTRACT_VERSION = '2'
HEADER = [
    'Flight Code', 'Departure Airport Code', 'Arrival Airport Code',
    'Scheduled Departure', 'Scheduled Arrival', 'Actual Departure', 'Actual Arrival',
    'Booking Code', 'Seat Number', 'Seat Type', 'Seat Class', 'Purpose', 'Notes',
    'Ownership', 'byAir Flight ID', 'byAir Codeshare ID',
]
MAX_BYTES = 5 * 1024 * 1024
MAX_FIELDS_PER_RECORD = 1024
OPTIONAL_VALUES = {
    9: {'aisle', 'middle', 'window', 'pilot', 'jumpseat'},
    10: {'economy', 'economy_plus', 'premium_economy', 'business', 'first_class', 'private'},
    11: {'business', 'leisure', 'crew'},
    13: {'mine'},
}


def local_instant(value, zone):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}', value):
        raise ValueError('expected YYYY-MM-DD HH:mm')
    wall = datetime.strptime(value, '%Y-%m-%d %H:%M')
    if not zone:
        raise ValueError('airport timezone is required')
    location = ZoneInfo(zone)
    instants = set()
    for fold in (0, 1):
        candidate = wall.replace(tzinfo=location, fold=fold).astimezone(timezone.utc)
        if candidate.astimezone(location).replace(tzinfo=None) == wall:
            instants.add(candidate)
    if not instants:
        raise ValueError('local time does not exist in airport timezone')
    if len(instants) > 1:
        raise ValueError('local time is ambiguous in airport timezone')
    return instants.pop()


def check_quoting(text):
    """Match Go encoding/csv: a quote may only open a field or escape a quote."""
    state = 'start'
    fields = 1
    for char in text.replace('\r\n', '\n'):
        if state == 'quoted':
            if char == '"':
                state = 'closed'
        elif state == 'closed':
            if char == '"':
                state = 'quoted'
            elif char in ',\n':
                state = 'start'
            else:
                raise ValueError('unexpected character after closing quote')
        elif char == '"':
            if state != 'start':
                raise ValueError('bare quote in non-quoted field')
            state = 'quoted'
        elif char in ',\n':
            state = 'start'
        else:
            state = 'plain'
        if state != 'quoted':
            if char == ',':
                fields += 1
                if fields > MAX_FIELDS_PER_RECORD:
                    raise ValueError('too many fields in CSV record (max 1024)')
            elif char == '\n':
                fields = 1
    if state == 'quoted':
        raise ValueError('unclosed quoted field')


def validate_csv(path, timezones):
    result = {'rows': 0, 'valid_rows': 0, 'errors': [], 'warnings': [], 'catalog_verified': False}

    def message(kind, row, text):
        result[kind].append({'row': row, 'message': text})

    csv.field_size_limit(MAX_BYTES)
    seen = set()
    if path.stat().st_size > MAX_BYTES:
        message('errors', 0, 'file exceeds 5 MiB')
        return result
    try:
        with path.open(encoding='utf-8-sig', newline='') as source:
            text = source.read()
        check_quoting(text)
        with io.StringIO(text, newline='') as file:
            reader = csv.reader(file, strict=True)
            header = next(reader, [])
            if header != HEADER:
                message('errors', 1, 'expected the 16 canonical byAir columns in order')
                return result
            for record, raw in enumerate(reader, 2):
                if not any(value.strip() for value in raw):
                    continue
                result['rows'] += 1
                try:
                    if len(raw) != len(HEADER):
                        raise ValueError('expected exactly 16 fields')
                    row = [value.strip() for value in raw]
                    ids = []
                    for value in row[14:16]:
                        if value and (not re.fullmatch(r'[0-9]+', value) or int(value) > (1 << 64) - 1):
                            raise ValueError('invalid byAir ID; use only IDs from a byAir export')
                        ids.append(int(value or 0))
                    for column, values in OPTIONAL_VALUES.items():
                        if row[column] and row[column] not in values:
                            raise ValueError('unsupported value in ' + HEADER[column])
                    if any(ids):
                        key = ('id', ids[1]) if ids[1] else ('flight', ids[0])
                        message('warnings', record, 'byAir IDs require server verification; they take priority over flight data')
                    else:
                        dep_code, arr_code = row[1:3]
                        if not all(re.fullmatch(r'[A-Z]{3}', code) for code in (dep_code, arr_code)):
                            raise ValueError('specific IATA airport codes are required')
                        if dep_code == arr_code:
                            raise ValueError('departure and arrival airports must differ')
                        dep = local_instant(row[3], timezones.get(dep_code))
                        arr = local_instant(row[4], timezones.get(arr_code))
                        if not timedelta(0) < arr - dep <= timedelta(hours=24):
                            raise ValueError('duration must be greater than zero and at most 24 hours; check both dates')
                        actual_dep = local_instant(row[5], timezones.get(dep_code)) if row[5] else None
                        actual_arr = local_instant(row[6], timezones.get(arr_code)) if row[6] else None
                        if actual_arr:
                            duration = actual_arr - (actual_dep or dep)
                            if duration <= timedelta(0) or (actual_dep and duration > timedelta(hours=24)):
                                raise ValueError('invalid actual flight duration')
                        code = row[0]
                        if not code or re.fullmatch(r'[0-9]{1,4}', code):
                            normalized_code = code.lstrip('0') or ('0' if code else '')
                        else:
                            normalized_code = code.replace(' ', '').replace('-', '').upper()
                            match = re.fullmatch(r'([A-Z0-9]{2}\*?|[A-Z]{3})([0-9]{1,4})', normalized_code)
                            if not match or not match[2].lstrip('0') or code.isdigit():
                                raise ValueError('invalid Flight Code')
                            normalized_code = match[1] + match[2].lstrip('0')
                        key = (dep_code, arr_code, dep, normalized_code)
                    if key in seen:
                        message('warnings', record, 'possible duplicate; confirm before removing or combining records')
                    seen.add(key)
                    result['valid_rows'] += 1
                except (ValueError, KeyError) as error:
                    message('errors', record, str(error))
    except (csv.Error, UnicodeError, ValueError) as error:
        message('errors', 0, 'invalid CSV encoding or quoting: ' + str(error))
    if not result['valid_rows']:
        message('errors', 0, 'file contains no valid flights')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--timezones', required=True, type=Path, help='JSON map of verified IATA airport codes to IANA timezones')
    args = parser.parse_args()
    try:
        timezones = json.loads(args.timezones.read_text(encoding='utf-8'))
        if not isinstance(timezones, dict) or not all(isinstance(key, str) and isinstance(value, str) for key, value in timezones.items()):
            raise ValueError('timezones must be a JSON object mapping airport codes to IANA strings')
        result = validate_csv(args.csv, timezones)
    except (OSError, ValueError) as error:
        print(json.dumps({'errors': [{'row': 0, 'message': str(error)}]}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(result['errors']))


if __name__ == '__main__':
    raise SystemExit(main())
