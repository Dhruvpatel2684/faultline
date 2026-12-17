# Restore the irrigation preview for clock changes

The greenhouse desk uses a preview to reserve water before programming each
valve controller. The calendar has dropped Sunday runs on schedules that also
name dates. Around clock changes we sometimes reserve water for a time that
never occurs, or reserve once when two cycles will run.

Update the application under `/app`. Run the example with

```sh
python -I /app/main.py < /app/nursery.json
```

The grader starts `python -I /app/main.py` in `/app` for each request, sends
one JSON object on stdin and allows five seconds. Valid requests must exit 0,
leave stderr empty and print exactly one JSON object. JSON whitespace and
object key order do not matter. Only valid requests are graded.

## Contract

The input fields are a string `job`, an IANA `time_zone`, a local `schedule`
and UTC bounds `after` and `until`. Bounds use `YYYY-MM-DDTHH:MMZ` and span
a positive interval of at most 14 days. Return only the unchanged job and
a list of UTC instants named `fires` in that format. Keep instants strictly
after the start and at or before the end. Sort chronologically with no
duplicates. Return an empty list when none qualify.

The five schedule fields are minute (0–59), hour (0–23), day of month
(1–31), month (1–12), and weekday (0 or 7 for Sunday, 1 for Monday through
6 for Saturday). Each is either `*` or a comma-separated list of integers.
Repeated values have no extra effect.

- Minute, hour and month must all match the station's local clock.
- When both day fields are lists, a match in **either** one qualifies.
  When just one is a list, apply that restriction. Two wildcards allow any
  day. A missing calendar date does not prevent a weekday match.
- A skipped local time has no run. Every real occurrence of a repeated
  local minute gets a distinct run. Use the station's actual offset changes,
  including changes shorter than an hour.

For example, this repeated hour is entirely inside the window.

```json
{"job":"east","time_zone":"America/Toronto","schedule":"15 1 * * *","after":"2024-11-03T05:00Z","until":"2024-11-03T06:15Z"}
```

```json
{"job":"east","fires":["2024-11-03T05:15Z","2024-11-03T06:15Z"]}
```
