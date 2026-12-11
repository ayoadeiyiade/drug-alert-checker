# NaijaDrugCheck

[![update alerts](https://github.com/ayoadeiyiade/drug-alert-checker/actions/workflows/update.yml/badge.svg)](https://github.com/ayoadeiyiade/drug-alert-checker/actions/workflows/update.yml)
![License](https://img.shields.io/badge/license-MIT-green)

Has NAFDAC flagged this medicine? Search every NAFDAC recall, fake-drug and
safety alert by medicine name, batch number or NAFDAC registration number.

Falsified and substandard medicines are a real risk in Nigeria, and NAFDAC
publishes alerts for the ones it finds. Those alerts are hard to search: a
long table of titles, with the batch numbers buried inside each page. This
tool pulls every alert, including the product tables, and makes them
searchable by what is printed on the pack.

## What it does

A batch or NAFDAC number is searched for anywhere in each alert, ignoring
spaces and dashes, and the matching sentence is shown. Alerts sometimes list
the genuine product's numbers next to the fake one's, so the site never says
"your medicine is fake"; it says "your number appears in this alert" and shows
the context.

Name searches cover every alert and catch close misspellings ("foxiga" finds
Forxiga, "artemeter" finds artemether), using edit distance against words in
alert titles, manufacturers and product tables.

No match is never presented as proof a medicine is genuine. The page explains
how to check the NAFDAC number on the Greenbook register, use the scratch
code, inspect the pack and report a suspect product.

## Data

Everything comes from NAFDAC's public
[Recalls and Safety Alerts](https://nafdac.gov.ng/category/recalls-and-alerts/)
page: about 400 alerts since 2013, each with a date, type, product type and
manufacturer, plus the alert page itself.

For each alert the scraper keeps the body text, the product tables as
published, and the batch, lot and NAFDAC numbers it can find. Tables come in
many layouts (label and value rows, one row per product, genuine and
counterfeit side by side, merged cells), so numbers are taken from columns or
rows labelled batch, lot or NAFDAC number and from phrases like "Batch No:".
The tests in `tests/` run against saved copies of real alert pages covering
each layout.

## How it runs

A GitHub Action runs every day. It fetches the alert list, downloads only
alert pages it hasn't seen (one at a time, with a pause), runs the tests and
commits `public/data/alerts.json` when something changed. Vercel redeploys on
that commit. Searching happens entirely in the browser; nothing typed is sent
anywhere.

```
scripts/nafdac.py    parse the list page and alert pages
scripts/scrape.py    incremental fetch, writes public/data/alerts.json
public/index.html    the site (no framework, no server)
tests/               pytest against real NAFDAC pages
```

```bash
pip install -r requirements.txt
pytest
python scripts/scrape.py
python -m http.server -d public 8000
```

This is an independent tool, not part of NAFDAC. NAFDAC's own alert is the
final word.

## Author

[Ayoade Victor Iyiade](https://ayoadeiyiade.vercel.app) ·
[GitHub](https://github.com/ayoadeiyiade) ·
[LinkedIn](https://www.linkedin.com/in/ayoadeiyiade/)

MIT licence.
