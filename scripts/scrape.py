"""Fetch NAFDAC's alert list and any alert pages we have not parsed yet.

    python scripts/scrape.py            # incremental: only new alerts
    python scripts/scrape.py --refresh  # re-fetch every alert page

Writes public/data/alerts.json. Alert pages are fetched one at a time with a
pause between them, so a full first run takes a while; weekly runs only fetch
what is new.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import nafdac as N  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "public" / "data" / "alerts.json"
LIST_URL = "https://nafdac.gov.ng/category/recalls-and-alerts/"
UA = {"User-Agent": "drug-alert-checker/1.0 (+https://github.com/ayoadeiyiade/drug-alert-checker)"}
PAUSE = 1.0


def get(url: str, timeout: int = 120) -> str:
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:
            last = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{url}: {last!r}")


def main(refresh: bool = False) -> int:
    old = {}
    if OUT.exists():
        old = {a["url"]: a for a in json.loads(OUT.read_text(encoding="utf-8"))["alerts"]}
    rows = N.parse_list(get(LIST_URL))
    if len(rows) < 50:  # the list page changed shape; keep what we have
        print(f"only {len(rows)} rows parsed from the list page, not updating")
        return 1
    alerts, fetched, failed = [], 0, 0
    for row in rows:
        prev = old.get(row["url"])
        if prev and not refresh and "text" in prev:
            parsed = {k: prev[k] for k in ("text", "tables", "batches", "regs", "all_batches")}
        else:
            try:
                parsed = N.parse_alert(get(row["url"]))
                fetched += 1
                time.sleep(PAUSE)
            except RuntimeError as e:
                print("  failed:", e)
                failed += 1
                if prev:
                    parsed = {k: prev[k] for k in ("text", "tables", "batches", "regs", "all_batches") if k in prev}
                else:
                    parsed = {"text": "", "tables": [], "batches": [], "regs": [], "all_batches": False}
        parsed["batches"] = [b for b in parsed.get("batches", []) if N.keep_id(b)]  # rules may have tightened
        alerts.append({**row, "kinds": N.kinds(row["title"], row["type"]), **parsed})
    alerts.sort(key=lambda a: a["date"] or "", reverse=True)
    if old and not refresh and list(old.values()) == alerts:
        print(f"{len(alerts)} alerts, nothing new")
        return 0
    payload = {
        "updated": date.today().isoformat(),
        "newest_alert": alerts[0]["date"] if alerts else None,
        "source": LIST_URL,
        "alerts": alerts,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(alerts)} alerts, {fetched} pages fetched, {failed} failed, newest {payload['newest_alert']}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    sys.exit(main(ap.parse_args().refresh))
