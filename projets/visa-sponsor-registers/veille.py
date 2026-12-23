#!/usr/bin/env python3
"""Change report for the UK register, read from the history that build.py keeps in data/changes-gb.csv.

GOV.UK only keeps the latest register, so build.py must run on every working day to miss nothing. From this folder:
    python3 build.py
    python3 veille.py GB --since 2026-12-28 --out /tmp/changes.csv [--city London] [--care]
Without --since, compare the saved register of a country with today's official file:
    python3 veille.py NL --out /tmp/changes.csv
    python3 veille.py GB --b-rated --care --out samples/b-rated.csv
"""
import argparse
import csv
import json
import pathlib
import re

from src.registers import load, tokens

HERE = pathlib.Path(__file__).resolve().parent
CARE = re.compile(r"care|nursing|residential|healthcare|supported living|support services|surgery|medical centre", re.I)
HISTORY = HERE / "data" / "changes-gb.csv"
FIELDS = ["change", "organisation", "town", "routes", "rating", "previous_rating", "register_date", "source"]


def saved(country):
    """Read data/<country>.json back into the shape returned by registers.load."""
    data = json.loads((HERE / "data" / f"{country.lower()}.json").read_text("utf-8"))
    names, result = data["labels"], []
    for row in data["rows"]:
        item = dict(organisation=row[0], city=None, routes=[], ratings=[], kvkNumber=None)
        if country == "GB":
            item.update(city=row[1] or None, routes=[names[i] for i in row[2]], ratings=[names[i] for i in row[3]])
        elif country == "NL":
            item.update(kvkNumber=row[1] or None)
        result.append(item)
    return result


def key(item):
    return item["kvkNumber"] or (tokens(item["organisation"]), (item["city"] or "").lower())


def grouped(records):
    """Two entries can share a key, such as 'Foo Ltd' and 'FOO LIMITED': merge them."""
    found = {}
    for item in records:
        kept = found.setdefault(key(item), {**item, "routes": [], "ratings": []})
        for field in ("routes", "ratings"):
            kept[field] = sorted({*kept[field], *item[field]})
    return found


def b_rated(item):
    return any("B rating" in rating for rating in item["ratings"])


def compare(before, after):
    """Yield (change, record, previous ratings). A renamed employer shows up as removed and added."""
    before, after = grouped(before), grouped(after)
    for k in after.keys() - before.keys():
        yield "added", after[k], []
    for k in before.keys() - after.keys():
        yield "removed", before[k], before[k]["ratings"]
    for k in after.keys() & before.keys():
        if b_rated(after[k]) != b_rated(before[k]):
            yield ("downgraded to B" if b_rated(after[k]) else "no longer B-rated"), after[k], before[k]["ratings"]


def as_row(change, item, previous, date, source):
    return dict(zip(FIELDS, [change, item["organisation"], item["city"] or "", "; ".join(item["routes"]),
                             "; ".join(item["ratings"]), "; ".join(previous), date, source]))


def write_rows(path, rows, mode="w"):
    with open(path, mode, newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        if mode == "w":
            writer.writeheader()
        writer.writerows(rows)


def log_changes(before, today, history=HISTORY):
    """Append today's changes to the history. Call it before the saved register is replaced."""
    date, source = today[0]["registerUpdatedAt"], today[0]["sourceUrl"]
    rows = sorted((as_row(*change, date, source) for change in compare(before, today)),
                  key=lambda r: (r["change"], r["organisation"].lower(), r["town"]))
    write_rows(history, rows, "a" if history.exists() else "w")
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("country", choices=["GB", "NL", "IE"])
    parser.add_argument("--out", required=True)
    parser.add_argument("--city", default="")
    parser.add_argument("--care", action="store_true", help="care and health providers, recognised by name only")
    parser.add_argument("--b-rated", action="store_true", help="list current B-rated sponsors instead of changes")
    parser.add_argument("--since", help="GB only: changes logged from this register date (YYYY-MM-DD)")
    options = parser.parse_args()
    if options.since:
        if options.country != "GB" or options.b_rated:
            parser.error("--since works with GB changes only")
        with open(HISTORY, newline="", encoding="utf-8") as file:
            rows = [r for r in csv.DictReader(file) if r["register_date"] >= options.since]
    else:
        today = load(options.country)
        if options.b_rated:
            changes = [("B-rated", item, []) for item in grouped(today).values() if b_rated(item)]
        else:
            old = saved(options.country)
            if len(today) < 0.9 * len(old):
                raise SystemExit(f"{len(today)} organisations against {len(old)} before: broken download, nothing written")
            changes = compare(old, today)
        date, source = today[0]["registerUpdatedAt"], today[0]["sourceUrl"]
        rows = [as_row(*change, date, source) for change in changes]
    rows = [r for r in rows if options.city.lower() in r["town"].lower()
            and (not options.care or CARE.search(r["organisation"]))]
    rows.sort(key=lambda r: (r["register_date"], r["change"], r["organisation"].lower()))
    write_rows(options.out, rows)
    print(f"{len(rows)} lines written to {options.out}")


if __name__ == "__main__":
    main()
