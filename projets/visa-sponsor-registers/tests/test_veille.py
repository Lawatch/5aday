import csv
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from veille import compare, log_changes


def sponsor(name, rating="Worker (A rating)", city="Leeds"):
    return dict(organisation=name, city=city, routes=["Skilled Worker"], ratings=[rating], kvkNumber=None)


def test_compare():
    before = [sponsor("Gone Ltd"), sponsor("Down Ltd"), sponsor("Up Ltd", "Worker (B rating)"), sponsor("Same Ltd")]
    after = [sponsor("New Ltd"), sponsor("Down Ltd", "Worker (B rating)"), sponsor("Up Ltd"), sponsor("SAME LIMITED")]
    changes = {(change, item["organisation"]) for change, item, _ in compare(before, after)}
    assert changes == {("added", "New Ltd"), ("removed", "Gone Ltd"),
                       ("downgraded to B", "Down Ltd"), ("no longer B-rated", "Up Ltd")}


def test_log_changes(tmp_path):
    history = tmp_path / "changes.csv"
    days = [[sponsor("A Ltd")], [sponsor("A Ltd", "Worker (B rating)")], [sponsor("B Ltd")], [sponsor("B Ltd")]]
    for number, day in enumerate(days):
        for item in day:
            item.update(registerUpdatedAt=f"2026-12-2{number}", sourceUrl="https://example.org")
    assert [log_changes(a, b, history) for a, b in zip(days, days[1:])] == [1, 2, 0]
    rows = list(csv.DictReader(history.open(encoding="utf-8")))
    assert [(r["register_date"], r["change"], r["organisation"]) for r in rows] == [
        ("2026-12-21", "downgraded to B", "A Ltd"), ("2026-12-22", "added", "B Ltd"), ("2026-12-22", "removed", "A Ltd")]
