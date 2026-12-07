import csv
import tempfile
import unittest
from pathlib import Path

from validate import CONTRACT_VERSION, HEADER, MAX_FIELDS_PER_RECORD, check_quoting, validate_csv

ZONES = {'LHR': 'Europe/London', 'JFK': 'America/New_York'}


class ValidateTests(unittest.TestCase):
    def check(self, rows):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'flights.csv'
            with path.open('w', newline='', encoding='utf-8') as file:
                writer = csv.writer(file)
                writer.writerow(HEADER)
                writer.writerows(rows)
            return validate_csv(path, ZONES)

    def row(self):
        return ['123', 'LHR', 'JFK', '2005-06-01 10:30', '2005-06-01 13:00', '', '', '', '', '', '', '', 'note, "quoted"\nnext line', 'mine', '', '']

    def test_template_contract(self):
        template = Path(__file__).resolve().parents[1] / 'assets' / 'template.csv'
        with template.open() as file:
            self.assertEqual(HEADER, next(csv.reader(file)))
        self.assertEqual('2', CONTRACT_VERSION)

    def test_ready_historical_multiline_file(self):
        result = self.check([self.row()])
        self.assertEqual([], result['errors'])
        self.assertEqual([], result['warnings'])
        self.assertEqual(1, result['valid_rows'])

    def test_missing_or_invalid_required_data(self):
        for column, value in [(3, '03/04/2005 10:00'), (3, ''), (4, '2005-06-01 25:00'), (4, ''), (2, 'LHR'), (14, 'foreign-id'), (0, 'BA123A')]:
            with self.subTest(column=column):
                row = self.row()
                row[column] = value
                self.assertTrue(self.check([row])['errors'])

    def test_no_automatic_arrival_rollover(self):
        row = self.row()
        row[3], row[4] = '2005-06-01 23:00', '2005-06-01 01:00'
        self.assertTrue(self.check([row])['errors'])

    def test_explicit_midnight_needs_no_confirmation(self):
        row = self.row()
        row[3], row[4] = '2005-06-01 00:00', '2005-06-01 03:00'
        self.assertEqual([], self.check([row])['errors'])
        self.assertEqual([], self.check([row])['warnings'])

    def test_gap_and_overlap(self):
        for date, clock in [('2026-03-08', '02:30'), ('2026-11-01', '01:30')]:
            row = self.row()
            row[1:5] = ['JFK', 'LHR', date + ' ' + clock, date + ' 12:00']
            self.assertTrue(self.check([row])['errors'])

    def test_optional_actual_times(self):
        for dep, arr in [('', ''), ('2005-06-01 10:40', ''), ('', '2005-06-01 13:20'), ('2005-06-01 10:40', '2005-06-01 13:20')]:
            row = self.row()
            row[5:7] = [dep, arr]
            self.assertEqual([], self.check([row])['errors'])

    def test_actual_does_not_replace_scheduled(self):
        row = self.row()
        row[5:7], row[3:5] = row[3:5], ['', '']
        self.assertTrue(self.check([row])['errors'])

    def test_actual_validation(self):
        for dep, arr in [('bad', ''), ('', '2005-06-01 00:00'), ('2005-06-01 10:30', '2005-06-03 13:00'), ('2026-03-29 01:30', '')]:
            row = self.row()
            row[5:7] = [dep, arr]
            self.assertTrue(self.check([row])['errors'])

    def test_duplicates_and_empty_file(self):
        result = self.check([self.row(), self.row()])
        self.assertTrue(any('duplicate' in item['message'] for item in result['warnings']))
        self.assertTrue(self.check([])['errors'])

    def test_invalid_quoting_rejects_entire_file(self):
        for invalid in ['bare"quote', ' "quote"', '"closed"tail', '"unclosed', 'bare\r"quote"']:
            with self.subTest(invalid=invalid), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'flights.csv'
                row = self.row()
                row[12] = 'PLACEHOLDER'
                with path.open('w', newline='', encoding='utf-8') as file:
                    writer = csv.writer(file)
                    writer.writerow(HEADER)
                    writer.writerow(row)
                path.write_bytes(path.read_bytes().replace(b'PLACEHOLDER', invalid.encode()))
                result = validate_csv(path, ZONES)
                self.assertTrue(result['errors'])
                self.assertEqual(0, result['valid_rows'])

    def test_id_rows_do_not_require_manual_times(self):
        row = [''] * 16
        row[14] = '42'
        result = self.check([row])
        self.assertEqual([], result['errors'])
        self.assertEqual(1, result['valid_rows'])

    def test_wide_records_rejected_before_csv_decoding(self):
        header = ','.join(HEADER) + '\n'
        for text in [header + ',' * (256 * 1024), header.rstrip() + ',' * (256 * 1024),
                     header + '"",' * (256 * 1024)]:
            with self.subTest(text_size=len(text)), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'flights.csv'
                path.write_text(text, encoding='utf-8')
                result = validate_csv(path, ZONES)
                self.assertEqual(0, result['valid_rows'])
                self.assertTrue(any('too many fields' in item['message'] for item in result['errors']))

    def test_field_limit_and_quoted_delimiters(self):
        check_quoting(',' * (MAX_FIELDS_PER_RECORD - 1))
        with self.assertRaisesRegex(ValueError, 'too many fields'):
            check_quoting(',' * MAX_FIELDS_PER_RECORD)
        row = self.row()
        row[12] = 'line,"quoted"\n' * 20000
        self.assertEqual([], self.check([row])['errors'])


if __name__ == '__main__':
    unittest.main()
