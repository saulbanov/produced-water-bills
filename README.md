# produced-water-bills

Public page listing Texas bills on produced water and oil and gas waste, in Future Heist's fact-sheet design: https://saulbanov.github.io/produced-water-bills/ (with a PDF copy). Rebuilt every morning at 06:30 from the legislative tracker's saved data. The repo holds only code, curated text and tests; the built page lives on the `gh-pages` branch.

## How a run works

`run_daily.sh` runs three stages and logs one line per stage. State and logs go to `~/Documents/job-data/produced-water-bills/` (`last-run.json`, the view, the gh-pages clone).

1. `select_bills.py` reads the tracker's `TX-90R-*.json` bill files, applies the term rules (full text plus caption; weak terms like pit, spill, plugging and financial security only with a Railroad Commission mention; a caption pass for "Railroad Commission" and "brine"), drops the excludes, and writes `views/bills.view.json`. It carries `first_seen` forward so a bill is marked "(new)" for 7 days after the first run that sees it.
2. `render.py` reads only that view and `data/curated.yaml`, builds markdown, runs the FH builder (`--web`), removes the contents box, adds the PDF link, stamps provenance (HTML comment and `fh-provenance` meta), and prints the PDF with the fixes in `print.css`.
3. `publish.py` pushes `site/` to `gh-pages` only when the page content changed. It never forces.

Skips are loud and exit 0: `SKIPPED — no tracker views at <path>`, or tracker views older than 3 days.

Env vars (set in the launchd plist; each has a fallback): `PWB_TRACKER_VIEWS`, `PWB_FH_BUILDER` (the `_builder` folder), `PWB_DATA`. The job runs from detached pins at `~/Documents/runtime/produced-water-bills` and `~/Documents/runtime/fh-builder`; move a pin only with a deliberate `git checkout --detach <commit>`.

## Editing `data/curated.yaml`

- Add or change a description: under `descriptions_2027`, key it as it prints (`HB 262: ...`). A matched bill with no entry shows its caption and is flagged `auto: true` in the view.
- Exclude a bill that matched but is off subject: add its number to `exclude_90R`.
- The 2025 sections (`not_law_2025`, `became_law_2025`) and the refile bullets are final history and come only from this file.

After editing, commit and push to `main`, then update the pin: `cd ~/Documents/runtime/produced-water-bills && git fetch && git checkout --detach origin/main`.

## Tests

`cd <repo> && python3 -m unittest discover -s tests` checks that selection returns the eight bills in the approved PDF and that the page carries every approved bill link.

## The combined list

`render_combined.py` builds a second document in the same layout: produced water and oil and gas waste (read from the daily view and `curated.yaml`, so it matches the page), PFAS, and air pollution from fossil fuels (`data/combined.yaml`, selected 2026-12-03 from the tracker's captions, subjects and stored full text). It writes `$PWB_DATA/combined/index.html`, `combined-bills.pdf` and the markdown. It is run by hand, is not part of the daily job, and is not published.
