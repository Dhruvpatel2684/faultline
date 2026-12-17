# Receiving desk loses label information

Plant deliveries exported through a supplier's spreadsheet sometimes fail with
a header error. Even when a file loads, the receiving team sees trays marked as
duplicates and finds handling instructions squeezed onto one line. Repair the
importer in `/app`. Use `python -I /app/main.py < /app/shipment.csv` to reproduce
a delivery. The sample can be regenerated with `python /app/generate.py`.

## Import contract

The CLI reads a single UTF-8 CSV from standard input. Accept an optional byte
order mark at the start of the file. Suppliers use commas, double-quoted fields
and doubled quotes inside quoted fields. Files use LF or CRLF. An embedded
line break, including CRLF, is data inside a quoted field. Ignore empty records
outside quoted fields. Number the remaining logical records from 1, including
the header.

The first record must contain exactly `tray_id`, `cultivar`, `stems` and `note`
in any order. Lowercase the headings, trim whitespace and replace each run of
internal whitespace with an underscore. For example, `Tray ID` maps to
`tray_id`. Reject missing, extra or repeated headings.

Return one tray per data record in input order. Trim the first three fields
below, regardless of their order in the file.

- `tray_id` is a string of 1 to 12 ASCII digits. Preserve every digit.
  `007` and `7` refer to distinct trays. Repeating the same ID is an error.
- `cultivar` is nonempty text.
- `stems` is 1 to 6 ASCII digits representing a positive integer. Return a
  JSON number, so `004` becomes `4`.
- `note` retains every character after CSV decoding, including spaces, quotes,
  commas and embedded line breaks. Empty notes are valid.

On success, exit 0, leave stderr empty and write only the JSON document to
stdout. For example, the following shipment

```csv
Tray ID,Cultivar,Stems,Note
007,Viola,004,"bay B, left"
```

produces

```json
{"trays":[{"tray_id":"007","cultivar":"Viola","stems":4,"note":"bay B, left"}]}
```

On failure, exit 2, leave stdout empty and write just the first error as JSON
on stderr, for example `{"error":"duplicate","record":3}`. Use `encoding` at
record 0 for invalid UTF-8, `header` at record 1 for missing or invalid headings,
`csv` for malformed quoting, `width` for a wrong column count, the field name
for invalid values, and `duplicate` for a repeated ID. Validate width before
field values, and check duplicates last. No partial slips.

Grading runs `python -I /app/main.py` from `/app` for each input, with a
five-second limit. It compares exit status, stream selection and decoded
JSON, including all field names, types and list order.
