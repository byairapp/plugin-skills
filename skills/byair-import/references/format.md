# byAir CSV v2 format

Contract version: **2**. The header must match `assets/template.csv` exactly. Version 2 is identified by this header; do not add a version marker or timezone columns. Keep this reference, the skill, template, validator and generated `instructions.txt` synchronized when the supported backend contract changes.

```csv
Flight Code,Departure Airport Code,Arrival Airport Code,Scheduled Departure,Scheduled Arrival,Actual Departure,Actual Arrival,Booking Code,Seat Number,Seat Type,Seat Class,Purpose,Notes,Ownership,byAir Flight ID,byAir Codeshare ID
```

| Column | Value |
| --- | --- |
| Flight Code | Full code such as `BA123`, `U2123` or `BAW123`, a bare number such as `123`, or empty. Flight numbers use 1–4 digits; letter suffixes are unsupported. Do not invent an airline. |
| Departure Airport Code / Arrival Airport Code | Specific IATA airport codes, three uppercase letters. The two airports must differ. |
| Scheduled Departure / Scheduled Arrival | Required for rows without a byAir ID. Full date and time in `YYYY-MM-DD HH:mm`, local to the corresponding airport. |
| Actual Departure / Actual Arrival | Independently optional actual date and time, also `YYYY-MM-DD HH:mm`, local to the corresponding airport. |
| Booking Code / Seat Number | Optional booking reference (PNR) and seat; preserve as strings. |
| Seat Type | Empty or `aisle`, `middle`, `window`, `pilot`, `jumpseat`. |
| Seat Class | Empty or `economy`, `economy_plus`, `premium_economy`, `business`, `first_class`, `private`. |
| Purpose | Empty or `business`, `leisure`, `crew`. |
| Notes | Optional text. Escape commas, double quotes and line breaks using CSV quoting. |
| Ownership | Set to `mine`; this import is for the user's own flights. |
| byAir Flight ID / byAir Codeshare ID | Empty for new flights. Positive integer IDs only from a genuine byAir export; `0` means absent. No `CS` prefix. Never insert another service's identifiers. |

## Time rules

All four datetime fields use the local time of the relevant airport, not the device timezone. Departure uses the departure airport's IANA timezone; arrival uses the arrival airport's IANA timezone. byAir resolves these local timestamps to absolute times using the airport timezone on the event date. The CSV contains neither `Z` nor an offset. Convert an explicitly supplied UTC or offset-aware source to the appropriate airport-local time before writing it. Ask if the source time basis is unclear.

Both scheduled timestamps are required for a new flight even if actual timestamps are present. Ask for missing scheduled times or agree on excluding the row; do not silently copy actual into scheduled or calculate missing scheduled times from duration.

After converting to UTC, scheduled duration must be greater than zero and at most 24 hours. The same limit applies to a complete actual pair. If only actual arrival is supplied, it must be later than scheduled departure in the file. Each event has its own date: an arrival can be on the previous local calendar day when crossing the date line. Never change a date merely to make local clock values appear ordered.

Nonexistent local times at a daylight-saving transition and ambiguous repeated local minutes are rejected. This format cannot disambiguate a repeated minute by adding an offset. Explain the limitation and clarify the source or agree on excluding that segment; never shift its time to pass the check.

An unknown airline or flight number is allowed with complete airports and scheduled times. A complete new row is created or reused without a paid flight-provider search; having a flight number does not imply that the server will look up missing required times.

## Existing byAir records and actual times

An internal ID selects an existing record; Codeshare ID takes priority over Flight ID. Route and scheduled fields in an ID row do not replace that record's flight data. A nonexistent ID does not fall back to creating a new flight. Local validation cannot verify IDs.

Actual times are stored as the user's personal corrections, including for reused flights, and appear in that user's export. Empty actual fields preserve existing values on reimport. When partially updating actual times, the server also checks the resulting pair against the user's saved correction or the provider's effective time. If actual departure is unavailable, actual arrival must be later than effective estimated departure or scheduled departure. The local validator cannot inspect those account values.

Actual updates can conflict with a user's fixed unfinished flight status. For a personal `unknown` status the server considers the provider's effective arrival threshold. An invalid update is rejected without changing the previous correction. A tracking record already added before an actual-time failure can remain saved and count in the import result. Check the history, correct the data or status, and retry; do not assume the whole operation was rolled back.

## File and import limits

Create UTF-8 CSV with comma separators and exactly 16 columns per nonempty record. Correctly quoted fields may contain commas, double quotes and line breaks. Maximum file size is **5 MiB**. A parser protection limit of 1024 fields per record does not change the 16-column v2 format.

Older 15-column byAir exports with IDs and older 16-column exports with `Arrival Date` use separate compatibility handling. Generate the v2 header above for this workflow; do not mix old and new columns.

Only upload the CSV. A timezone map used for local validation is not part of the import. Uploads may be subject to an interval of about a minute. Processing happens in the background: acceptance does not mean the flights have finished importing. Some flights can remain saved after a partial failure; check the history before retrying a corrected file.

The validator checks structure and time rules, not the byAir airport/airline catalogue, ID validity, account permissions or server dependencies. A successful local check is not a successful server import.
