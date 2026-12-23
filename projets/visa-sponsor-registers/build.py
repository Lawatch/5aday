#!/usr/bin/env python3
"""Refresh the web page: download the registers, write data/*.json and the figures inside index.html.

Run from this folder, with openpyxl installed: python3 build.py [GB NL IE]
The UK changes since the saved register go to data/changes-gb.csv, see veille.py.
Those of the student sponsors go to data/changes-gb-students.csv, see etudiants.py.
"""
import datetime as dt
import html
import json
import pathlib
import re
import sys

import etudiants
import veille
from src.registers import COUNTRIES, SourceError, load

HERE = pathlib.Path(__file__).resolve().parent
MINIMUM = {"GB": 100_000, "NL": 9_000, "IE": 5_000}  # a much smaller register means a broken download
DETAILS = {
    "GB": lambda r: [r["city"] or "", r["routes"], r["ratings"]],
    "NL": lambda r: [r["kvkNumber"] or ""],
    "IE": lambda r: [list(r["permitsByYear"].values()), r["latestPermitMonth"]],
}


def day(iso):
    date = dt.date.fromisoformat(iso if len(iso) == 10 else iso + "-01")
    return f"{date.day} {date:%B %Y}" if len(iso) == 10 else f"{date:%B %Y}"


def write(country, records):
    """One organisation per line, so that git only stores what changed. Repeated labels become numbers."""
    labels, rows = [], []

    def number(label):
        if label not in labels:
            labels.append(label)
        return labels.index(label)

    for item in sorted(records, key=lambda r: (r["organisation"].lower(), r["city"] or "")):
        details = DETAILS[country](item)
        if country == "GB":
            details = [details[0], [number(x) for x in details[1]], [number(x) for x in details[2]]]
        rows.append(json.dumps([item["organisation"], *details], ensure_ascii=False, separators=(",", ":")))
    head = {"updated": records[0]["registerUpdatedAt"], "labels": labels}
    if country == "IE":
        head["years"] = list(records[0]["permitsByYear"])
    text = json.dumps(head, ensure_ascii=False)[:-1] + ',\n"rows":[\n' + ",\n".join(rows) + "\n]}\n"
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / f"{country.lower()}.json").write_text(text, "utf-8")


def fill(page, name, content):
    page, count = re.subn(rf"(<!--{name}-->).*?(<!--/{name}-->)", lambda m: m[1] + content + m[2], page, flags=re.S)
    if not count:
        raise SystemExit(f"index.html: marker {name} not found")
    return page


def main():
    registers = {country: load(country) for country in sys.argv[1:] or COUNTRIES}
    for country, records in registers.items():
        if len(records) < MINIMUM[country]:
            raise SystemExit(f"{country}: only {len(records)} organisations, nothing written")
    page = (HERE / "index.html").read_text("utf-8")
    for country, records in registers.items():
        if country == "GB":
            print(veille.log_changes(veille.saved("GB"), records), "UK changes logged")
        write(country, records)
        page = fill(page, f"{country}-count", f"{len(records):,}")
        page = fill(page, f"{country}-date", day(records[0]["registerUpdatedAt"]))
        print(country, len(records), records[0]["registerUpdatedAt"])
    if "GB" in registers:  # a second register, for the change history only: it must not block the page
        try:
            print(etudiants.update(etudiants.load()), "UK student register changes logged")
        except SourceError as error:
            print("WARNING, student register not logged:", error)
    if "IE" in registers:
        year, previous = registers["IE"][0]["permitsByYear"]
        top = sorted(registers["IE"], key=lambda r: -r["permitsByYear"][year])[:50]
        page = fill(page, "IE-year", year)
        page = fill(page, "IE-top", f"<tr><th>Employer</th><th>{year}</th><th>{previous}</th></tr>" + "".join(
            f"<tr><td>{html.escape(r['organisation'])}</td><td>{r['permitsByYear'][year]:,}</td>"
            f"<td>{r['permitsByYear'][previous]:,}</td></tr>" for r in top))
    (HERE / "index.html").write_text(page, "utf-8")


if __name__ == "__main__":
    main()
