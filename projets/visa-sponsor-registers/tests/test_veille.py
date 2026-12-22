import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from veille import compare


def sponsor(name, rating="Worker (A rating)", city="Leeds"):
    return dict(organisation=name, city=city, routes=["Skilled Worker"], ratings=[rating], kvkNumber=None)


def test_compare():
    before = [sponsor("Gone Ltd"), sponsor("Down Ltd"), sponsor("Up Ltd", "Worker (B rating)"), sponsor("Same Ltd")]
    after = [sponsor("New Ltd"), sponsor("Down Ltd", "Worker (B rating)"), sponsor("Up Ltd"), sponsor("SAME LIMITED")]
    changes = {(change, item["organisation"]) for change, item, _ in compare(before, after)}
    assert changes == {("added", "New Ltd"), ("removed", "Gone Ltd"),
                       ("downgraded to B", "Down Ltd"), ("no longer B-rated", "Up Ltd")}
