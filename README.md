# Can you balance the budget?

An interactive classroom simulator of Canada's 2025–26 federal budget. Students try to close the $39.3B deficit by:

- cutting federal spending program by program (major legislated transfers and debt interest are locked),
- raising GST, personal income tax or corporate income tax rates,
- raising federal fees (passports, park passes, eTA, visitor visas, study and work permits, permanent residence and citizenship fees, the air travel security charge, firearms licences).

It shows the remaining deficit or surplus, public-service jobs eliminated (attrition vs. layoffs), cost per household, and rough, labelled effects on services, with "Learn more" pointers to Auditor General and other reports for back-office cuts. Every assumption is listed on the page.

## Files

- `index.html` – the whole app (no build step, no dependencies).
- `data.json` – program spending, staff and results data built from GC InfoBase.
- `build/build.py`, `build/plain.py` – regenerate `data.json`. `plain.py` holds the plain-language descriptions, locked programs and their reasons.

## Hosting

It is a static site: any static host works. With GitHub Pages: Settings → Pages → Deploy from a branch → `main`, folder `/ (root)`.

## Rebuilding the data

1. Download the CSVs of the GC InfoBase open dataset into a `raw/` folder at the repository root:
   https://open.canada.ca/data/en/dataset/a35cf382-690c-4221-a971-cf0fd189a46f
   (programs, programs_spending, programs_ftes, programs_voted_spending, programs_statutory_spending, organizations, programs_outcomes, programs_indicators, programs_results).
2. `pip install pandas` then `python3 build/build.py`.

## Sources

Listed at the bottom of the page: GC InfoBase (Treasury Board Secretariat), the 2025–26 Annual Financial Report, IRCC's 2024–25 Fees Report, RCMP and CRA fee pages, Parks Canada financial statements. Plain-language program descriptions were written for this tool and are not official text.
