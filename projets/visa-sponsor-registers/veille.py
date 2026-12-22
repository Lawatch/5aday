#!/usr/bin/env python3
"""Weekly change report: compare the registers saved in data/ with today's official files.

Run from this folder BEFORE build.py, which overwrites data/:
    python3 veille.py GB --out /tmp/changes.csv [--city London] [--care]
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("country", choices=["GB", "NL", "IE"])
    parser.add_argument("--out", required=True)
    parser.add_argument("--city", default="")
    parser.add_argument("--care", action="store_true", help="care and health providers, recognised by name only")
    parser.add_argument("--b-rated", action="store_true", help="list current B-rated sponsors instead of changes")
    options = parser.parse_args()
    today = load(options.country)
    if options.b_rated:
        changes = [("B-rated", item, []) for item in grouped(today).values() if b_rated(item)]
    else:
        old = saved(options.country)
        if len(today) < 0.9 * len(old):
            raise SystemExit(f"{len(today)} organisations against {len(old)} before: broken download, nothing written")
        changes = list(compare(old, today))
    rows = [(change, item, previous) for change, item, previous in changes
            if options.city.lower() in (item["city"] or "").lower()
            and (not options.care or CARE.search(item["organisation"]))]
    rows.sort(key=lambda r: (r[0], r[1]["organisation"].lower()))
    with open(options.out, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(FIELDS)
        for change, item, previous in rows:
            writer.writerow([change, item["organisation"], item["city"] or "", "; ".join(item["routes"]),
                             "; ".join(item["ratings"]), "; ".join(previous),
                             today[0]["registerUpdatedAt"], today[0]["sourceUrl"]])
    print(f"{len(rows)} lines, register of {today[0]['registerUpdatedAt']}, {len(today)} organisations")


if __name__ == "__main__":
    main()
