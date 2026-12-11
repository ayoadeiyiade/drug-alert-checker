import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import nafdac as N  # noqa: E402

FIX = Path(__file__).parent / "fixtures"


def alert(name):
    return N.parse_alert((FIX / f"{name}.html").read_text(encoding="utf-8", errors="ignore"))


def test_list_page():
    rows = N.parse_list((FIX / "list.html").read_text(encoding="utf-8"))
    assert len(rows) > 350
    first = rows[0]
    assert first["date"] == "2026-08-19" and first["url"].startswith("https://nafdac.gov.ng/")
    assert "Mofus" in first["title"]
    assert all(r["date"] for r in rows)
    assert len({r["url"] for r in rows}) == len(rows)
    assert {"Drugs", "Food", "Cosmetics"} <= {r["product_type"] for r in rows}


@pytest.mark.parametrize("text,iso", [("19-Aug-26", "2026-08-19"), ("2-Jun-13", "2013-06-02"),
                                      ("August 19, 2026", "2026-08-19"), ("soon", None)])
def test_parse_date(text, iso):
    assert N.parse_date(text) == iso


def test_label_value_table():
    a = alert("fake_artemether")
    assert a["batches"] == ["BP5203"]
    assert a["regs"] == ["02-3457"]  # "(Fake)" stripped
    assert "Artemether/Lumefantrine" in a["text"]
    assert any("Batch Number" in r[0] for t in a["tables"] for r in t)


def test_one_row_per_product():
    assert set(alert("multi_product_rows")["batches"]) >= {"24L069", "ACH479"}
    assert set(alert("counterfeit_forxiga")["batches"]) >= {"ATE-262"}


def test_merged_cells_and_two_tables():
    assert set(alert("merged_cells")["batches"]) == {"H0223B08", "H4239A70"}
    assert {"8054HA", "S68516", "T26686"} <= set(alert("two_tables_lots")["batches"])


def test_registration_numbers():
    assert {"B1-2780", "B1-2783"} <= set(alert("reg_numbers_table")["regs"])
    # genuine numbers named in an alert are still picked up; the site shows them in context
    assert {"A7-103321L", "A7-103342L"} <= set(alert("unregistered_menofix")["regs"])


def test_all_batches_flag():
    assert alert("all_batches")["all_batches"] is True
    assert alert("fake_artemether")["all_batches"] is False


def test_genuine_vs_fake_table_kept_for_display():
    a = alert("genuine_vs_fake_toothpaste")
    assert any("Genuine" in c for t in a["tables"] for r in t for c in r)


@pytest.mark.parametrize("value,expect", [
    ("BP5203", ["BP5203"]), ("All Batches", []), ("H0223B08, H4239A70", ["H0223B08", "H4239A70"]),
    ("02-3457 (Fake)", ["02-3457"]), ("Not declared", []), ("Unknown", []), ("8054HA and 8054HB", ["8054HA", "8054HB"]), ("12/2017", []), ("2018", []), ("05-27", []), ("04-1234", ["04-1234"]), ("569", ["569"])])
def test_split_ids(value, expect):
    assert N.split_ids(value) == expect


def test_text_batches():
    b, _ = N.ids_from_text("recall of Sporidex Suspension 125 mg/5 ml Batch No: DFG4606A due to")
    assert "DFG4606A" in b
    _, r = N.ids_from_text("bears NAFDAC Reg. No. A4-1234 which")
    assert r == {"A4-1234"}


def test_kinds():
    assert N.kinds("Alert on Suspected Counterfeit Pulmicort", "Safety Alert") == ["falsified"]
    assert "substandard" in N.kinds("Adulterated and Substandard Medicines Recalled", "Safety Alert")
    assert N.kinds("Risk of drug poisoning with gabapentinoids", "Safety Alert") == ["safety"]
    assert N.kinds("Voluntary recall of Sporidex", "Recall") == ["recall"]


def test_product_type():
    assert N.normalise_product_type("Cosmetic") == "Cosmetics"
    assert N.normalise_product_type("Medical Device(s)") == "Medical devices"
    assert N.normalise_product_type("") == "Other"


def test_is_fresh():
    assert N.is_fresh("2026-08-19", date(2026, 9, 1))
    assert not N.is_fresh("2026-08-19", date(2026, 12, 31))
