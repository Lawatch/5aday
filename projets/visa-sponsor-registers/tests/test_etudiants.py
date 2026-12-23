import csv
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import etudiants
from src.registers import SourceError

HEAD = "Sponsor Name,Town/City,Additional Locations,Sponsor Type,Status,Route,Immigration Compliance"


def register(day, *lines, head=HEAD):
    return etudiants.parse("\n".join([head, *lines]).encode("utf-8-sig"), day)


def test_routes_are_grouped():
    r = register("2026-12-23", "A School,Leeds, ,Independent school,Student Sponsor,Student, ",
                 "A School ,Leeds, ,Independent school,Student Sponsor,Child Student, ")
    assert len(r["sponsors"]) == 1
    assert r["sponsors"][0]["values"]["Route"] == ["Child Student", "Student"]


def test_changes_are_logged_once(tmp_path):
    saved, history = tmp_path / "s.json", tmp_path / "h.csv"
    first = register("2026-12-23", "Uni A,Leeds, ,HEI,Student Sponsor,Student, ", "Uni B,York, ,HEI,Student Sponsor,Student, ")
    second = register("2026-12-24", "Uni A,Leeds, ,HEI,Student Sponsor,Student,Subject To Action Plan",
                      "Uni C,Bath, ,HEI,Probationary Sponsor,Student, ")
    assert [etudiants.update(r, saved, history) for r in (first, second, second)] == [0, 3, 0]
    rows = list(csv.DictReader(history.open(encoding="utf-8")))
    assert [(r["change"], r["sponsor"], r["after"]) for r in rows] == [
        ("added", "Uni C", ""), ("removed", "Uni B", ""), ("changed", "Uni A", "Subject To Action Plan")]


def test_new_rating_column_is_followed():
    line = "Uni A,Leeds, ,HEI,Student Sponsor,Student, "
    before, after = register("2026-12-23", line), register("2027-01-05", line + ",Red", head=HEAD + ",RAG Rating")
    changes = list(etudiants.compare(before, after))
    assert [(c["field"], c["before"], c["after"]) for c in changes] == [("RAG Rating", "", "Red")]


def test_unexpected_file_is_refused():
    with pytest.raises(SourceError):
        register("2026-12-23", "x,y", head="Name,Town")
