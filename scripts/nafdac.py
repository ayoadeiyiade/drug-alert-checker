"""Parse NAFDAC's Recalls and Safety Alerts pages.

The list page (https://nafdac.gov.ng/category/recalls-and-alerts/) is one table:
Date, Title (linked), Type, Product Type, Manufacturer. Each alert page has a
free-text body and often one or more product tables, laid out in many ways
(label/value pairs, one row per product, genuine vs counterfeit columns).

Rather than force every table into one schema, we keep the body text and the
tables as they are for display, and pull out the identifiers people actually
check against a pack: batch or lot numbers and NAFDAC registration numbers.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from bs4 import BeautifulSoup

MAX_TEXT = 2500
MAX_TABLE_ROWS = 25

# --- list page ---------------------------------------------------------------

def parse_date(text: str) -> str | None:
    t = text.strip()
    for fmt in ("%d-%b-%y", "%d-%b-%Y", "%d/%m/%Y", "%Y-%m-%d", "%B %d, %Y"):
        try:
            return datetime.strptime(t, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def parse_list(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table")
    if table is None:
        return []
    out, seen = [], set()
    for tr in table.select("tbody tr"):
        tds = tr.find_all("td")
        a = tr.find("a", href=True)
        if len(tds) < 2 or a is None:
            continue
        url = a["href"].strip()
        if url in seen:
            continue
        seen.add(url)
        cell = lambda i: tds[i].get_text(" ", strip=True) if len(tds) > i else ""
        out.append({
            "url": url,
            "date": parse_date(cell(0)),
            "title": clean(a.get_text(" ", strip=True)),
            "type": cell(2),
            "product_type": normalise_product_type(cell(3)),
            "manufacturer": clean(cell(4)),
        })
    return out


def normalise_product_type(t: str) -> str:
    t = t.strip().lower()
    if not t:
        return "Other"
    for key, label in (("drug", "Drugs"), ("food", "Food"), ("cosmetic", "Cosmetics"),
                       ("device", "Medical devices"), ("vet", "Veterinary"), ("chemical", "Chemicals")):
        if key in t:
            return label
    return "Other"


# --- alert pages -------------------------------------------------------------

def clean(s: str) -> str:
    s = s.replace(" ", " ").replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", s).strip()


def body_of(soup: BeautifulSoup):
    return (soup.select_one(".elementor-widget-theme-post-content")
            or soup.select_one(".entry-content")
            or soup.find("article"))


def table_rows(table) -> list[list[str]]:
    rows = []
    for tr in table.find_all("tr"):
        cells = [clean(c.get_text(" ", strip=True)) for c in tr.find_all(["td", "th"])]
        if any(cells):
            rows.append(cells)
    return rows[:MAX_TABLE_ROWS]


BATCH_LABEL = re.compile(r"\b(batch|lot)\b", re.I)
REG_LABEL = re.compile(r"nafdac|reg(istration)?\.?\s*(no|number|num)|\bnrn\b", re.I)
NOT_ID = re.compile(r"^(ALL|ALLBATCHES|ALLLOTS|NA|NIL|NONE|UNKNOWN|NOTDECLARED|NOTAVAILABLE|NOTSTATED|NOTINDICATED|FAKE|DETAILS|BATCH|LOT|NO|NUMBER)$")
REG_NO = re.compile(r"\b((?:[A-Z]\d|\d{2})\s?-\s?\d{3,7}[A-Z]?)\b")
BATCH_IN_TEXT = re.compile(
    r"\b(?:batch|lot)(?:es|s)?\s*(?:no\.?|nos\.?|number(?:s)?|#)?\s*[:\-]?\s*"
    r"((?:[A-Z0-9][A-Z0-9\-/.]{2,}(?:\s*(?:,|and|&)\s*)?)+)", re.I)


def norm_id(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


DATE_LIKE = re.compile(r"^((19|20)\d{2}|(0?[1-9]|1[0-2])[/-]((19|20)\d{2}|\d{2})|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})$")


def keep_id(tok: str) -> bool:
    n = norm_id(tok)
    return len(n) >= 3 and bool(re.search(r"\d", n)) and not NOT_ID.match(n) and not DATE_LIKE.match(tok.strip())


def split_ids(value: str) -> list[str]:
    value = re.sub(r"\(.*?\)", " ", value)  # "02-3457 (Fake)" -> "02-3457"
    parts = re.split(r"[,;]|\s+and\s+|\s*&\s*|\s{2,}|\s+/\s+", value)
    out = []
    for p in parts:
        for tok in p.split():
            tok = tok.strip(".,;:")
            if keep_id(tok):
                out.append(tok)
    return out


def ids_from_tables(rows_list: list[list[list[str]]]) -> tuple[set[str], set[str]]:
    batches, regs = set(), set()
    for rows in rows_list:
        if not rows:
            continue
        # label/value layout: first cell is a label, the rest are values
        for r in rows:
            if len(r) >= 2 and len(r[0]) < 60:
                target = batches if BATCH_LABEL.search(r[0]) else regs if REG_LABEL.search(r[0]) else None
                if target is not None:
                    for v in r[1:]:
                        target.update(split_ids(v))
        # header layout: a column headed batch/lot or NAFDAC number
        header = rows[0]
        for j, h in enumerate(header):
            target = batches if BATCH_LABEL.search(h) else regs if REG_LABEL.search(h) else None
            if target is None:
                continue
            for r in rows[1:]:
                if len(r) == len(header):  # skip rows shifted by merged cells
                    target.update(split_ids(r[j]))
    return batches, regs


def ids_from_text(text: str) -> tuple[set[str], set[str]]:
    batches, regs = set(), set()
    for m in BATCH_IN_TEXT.finditer(text):
        batches.update(split_ids(m.group(1)))
    for m in re.finditer(r"(?:nafdac|registration|reg\.)[^\n]{0,40}?" + REG_NO.pattern, text, re.I):
        regs.add(re.sub(r"\s", "", m.group(1)))
    return batches, regs


KIND_RULES = [
    ("falsified", r"counterfeit|falsified|fake|falsely labelled|mimicking|imitation"),
    ("substandard", r"substandard|adulterated|contaminat|low active|undeclared|toxin|benzene|impurit"),
    ("unregistered", r"unregistered|not registered|unapproved"),
    ("banned", r"\bban(ned)?\b|blacklist|withdraw"),
    ("recall", r"recall"),
]


def kinds(title: str, type_: str) -> list[str]:
    t = f"{title} {type_}".lower()
    found = [k for k, pat in KIND_RULES if re.search(pat, t)]
    return found or (["recall"] if "recall" in type_.lower() else ["safety"])


def parse_alert(html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    body = body_of(soup)
    if body is None:
        return {"text": "", "tables": [], "batches": [], "regs": [], "all_batches": False}
    for tag in body.find_all(["script", "style", "img", "figure", "noscript"]):
        tag.decompose()
    tables = [t for t in (table_rows(t) for t in body.find_all("table")) if t]
    for t in body.find_all("table"):
        t.decompose()
    paras = [clean(p.get_text(" ", strip=True)) for p in body.find_all(["p", "li", "h2", "h3", "h4"])]
    text = "\n".join(p for p in paras if p)
    if not text:
        text = clean(body.get_text(" ", strip=True))
    b1, r1 = ids_from_tables(tables)
    b2, r2 = ids_from_text(text)
    all_text = text + " " + " ".join(" ".join(r) for t in tables for r in t)
    return {
        "text": text[:MAX_TEXT],
        "tables": tables,
        "batches": sorted(b1 | b2),
        "regs": sorted(r1 | r2),
        "all_batches": bool(re.search(r"\ball (unexpired )?(batches|lots)\b", all_text, re.I)),
    }


def is_fresh(d: str | None, today: date | None = None, days: int = 120) -> bool:
    if not d:
        return False
    return ((today or date.today()) - date.fromisoformat(d)).days <= days
