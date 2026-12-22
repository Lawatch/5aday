import io
import sys
import pathlib

import openpyxl
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from src import registers as r

UK = ("Organisation Name,Town/City,County,Type & Rating,Route\n"
      " Acme Widgets Ltd ,London,,Worker (A rating),Skilled Worker\n"
      "ACME WIDGETS LTD,London ,,Temporary Worker (A rating),Creative Worker\n"
      "Acme Widgets Ltd,Leeds,,Worker (A rating),Skilled Worker\n"
      "Foo Holdings Ltd t/a Blue Café,York,,Worker (B rating),Skilled Worker\n").encode()
NL = (b'<p>last updated on 1 December 2026.</p><table><tr><th scope="col">Organisation</th></tr>'
      b'<tr><th scope="row">Smith &amp; Zonen B.V.</th><td>01234567</td></tr>'
      b'<tr><th scope="row">Acme Europe B.V.</th><td>7654321</td></tr></table>')


def workbook(rows):
    book, out = openpyxl.Workbook(), io.BytesIO()
    for row in rows:
        book.active.append(row)
    book.save(out)
    return out.getvalue()


IE_NEW = workbook([("Employer Name", "Permits Issued Jan", "Permits Issued Feb", "Total"),
                   ("Acme Ltd", 2, None, 2), ("Total", 2, 0, 2)])
IE_OLD = workbook([(None, "January", "December", "Grand Total", None), ("Grand Total", 5, 4, 9, None),
                   ("ACME Ltd", 1, 3, 4, None), ("Old Ltd", 4, 1, 5, None)])


def test_uk_groups_routes_by_organisation_and_town():
    records = r.parse_uk(UK, "2026-12-22")
    assert len(records) == 3
    assert records[0]["organisation"] == "Acme Widgets Ltd"
    assert records[0]["routes"] == ["Skilled Worker", "Creative Worker"]


def test_uk_changed_columns_are_an_error():
    with pytest.raises(r.SourceError):
        r.parse_uk(b"Name,Town\nA,B\n", "2026-12-22")


def test_nl():
    records = r.parse_nl(NL)
    assert [x["organisation"] for x in records] == ["Smith & Zonen B.V.", "Acme Europe B.V."]
    assert records[0]["registerUpdatedAt"] == "2026-12-01"
    with pytest.raises(r.SourceError):
        r.parse_nl(b"<html></html>")


def test_ie_merges_two_years_and_skips_totals():
    new, old = r.parse_ie(IE_NEW, 2026), r.parse_ie(IE_OLD, 2025)
    records = {x["organisation"]: x for x in r.merge_ie([(2026, "a", *new), (2025, "b", *old)])}
    assert set(records) == {"Acme Ltd", "Old Ltd"}
    assert records["Acme Ltd"]["permitsByYear"] == {"2026": 2, "2025": 4}
    assert records["Acme Ltd"]["latestPermitMonth"] == "2026-01"
    assert records["Old Ltd"]["latestPermitMonth"] == "2025-12"


def test_ie_in_january_uses_the_two_previous_years(monkeypatch):
    files = {2026: ("a", IE_NEW), 2025: ("b", IE_OLD)}
    monkeypatch.setattr(r, "ie_file", files.get)
    assert r.load_ie(r.dt.date(2027, 1, 5))[0]["permitsByYear"] == {"2026": 2, "2025": 4}


@pytest.mark.parametrize("query,match,count", [
    ("acme widgets limited", "exact", 2),
    ("Acme", "partial", 3),
    ("Blue Cafe", "exact", 1),
    ("Smith and Zonen BV", "exact", 1),
    ("01234567", "kvk", 1),
    ("1234567", "kvk", 1),
    ("07654321", "kvk", 1),
    ("Widgets Acme", "none", 0),
    ("Acm", "none", 0),
    ("???", "none", 0),
])
def test_matching(query, match, count):
    kind, records = r.Index(r.parse_uk(UK, "") + r.parse_nl(NL)).find(query, 10)
    assert (kind, len(records)) == (match, count)


def test_search_filters():
    records = r.parse_uk(UK, "")
    assert len(list(r.search(records, city="london"))) == 1
    assert len(list(r.search(records, keyword="acme", route="skilled"))) == 2


def test_individuals_are_left_out_but_not_companies():
    names = ["Dr J Smith", "Mrs A Jones T/A Corner Shop", "Mr B Ltd", "Dr. Oetker Nederland B.V.", "Drake Foods"]
    kept = r.without_individuals([r.record("GB", n, "", "") for n in names])
    assert [k["organisation"] for k in kept] == ["Corner Shop", "Mr B Ltd", "Dr. Oetker Nederland B.V.", "Drake Foods"]
