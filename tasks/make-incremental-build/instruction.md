# Keep the caption desk and rehearsal screens in sync

Our theatre exports a WebVTT track and a browser preview for each scene.
A full build works. During rehearsals the screens sometimes show old cues,
the projector delay fails to take effect, and rebuilding one scene can erase
a captioner's changes to another. Repair the incremental build in `/app`.
Keep the existing renderer's file formats and commands.

Run `make all` from `/app` to start. For the supplied rehearsal the products are
`/app/dist/arrival.vtt`, `/app/dist/arrival.html`, `/app/dist/interval.vtt`
and `/app/dist/interval.html`. The original inputs can be checked with
`python3 -I /app/generate.py --check` and regenerated with
`python3 -I /app/generate.py`.

## Expected behaviour

- Each JSON file in `/app/scenes` supplies one scene. Its cues have `start_ms`,
  `end_ms` and `text`. Add the nonnegative `offset_ms` from `/app/timing.json`
  to both times of every cue. A change to this setting applies to every
  scene. Editing just `/app/scenes/arrival.json` affects arrival alone.
  For example, revising the arrival cue to "First call" leaves interval untouched.
- The `.vtt` file for each scene must match the UTF-8 output of
  `python3 -I render.py captions scenes/arrival.json timing.json dist/arrival.vtt`
  with the corresponding scene name. Preserve the WEBVTT header, cue numbers,
  line breaks and millisecond precision.
- After export the captioner can edit a track directly. Preserve that work
  until its own scene or the timing settings are newer. Render its current
  text on screen, including edits, using the equivalent of
  `python3 -I render.py preview dist/arrival.vtt screen.html dist/arrival.html`.
  Replace `{captions}` in `/app/screen.html` with the complete HTML-escaped
  track. Changing the screen template refreshes every preview without
  rewriting any tracks.
- Use file modification times to decide freshness. A missing product must be
  created. Preserve the contents and modification times of all up-to-date
  products. A repeat build without changes must leave them untouched.
- Support `make all`, `make -j2 all` and individual or multiple file goals
  such as `make dist/interval.html` and
  `make dist/arrival.vtt dist/interval.vtt`. A file goal must refresh only
  the requested products and any inputs needed to produce them. Requesting
  a preview must pick up changes to its own source and timing in one build.

Checks run GNU Make from a fresh copy of `/app` with valid inputs and controlled
modification times. Each command must exit 0 within ten seconds. Grading
compares output bytes and modification times. Console text is unrestricted.
