#!/usr/bin/env python3
"""Daily history of the UK register of student sponsors (schools, colleges, universities).

GOV.UK only serves the latest file, so run this on every working day. build.py GB runs it too. From this folder:
    python3 etudiants.py                                       # log today's changes, then save the register
    python3 etudiants.py --since 2026-12-28 --out /tmp/w.csv   # change report
    python3 etudiants.py --plans --out samples/plans.csv       # sponsors currently subject to an action plan

Every column is followed, including new ones: the Home Office will add red/amber/green ratings.
"""
import argparse
import csv
import io
import json
import pathlib

from src.registers import SourceError, fetch, squeeze

HERE = pathlib.Path(__file__).resolve().parent
API = "https://www.gov.uk/api/content/government/publications/register-of-licensed-sponsors-students"
PAGE = "https://www.gov.uk/government/publications/register-of-licensed-sponsors-students"
SAVED = HERE / "data" / "gb-students.json"
HISTORY = HERE / "data" / "changes-gb-students.csv"
FIELDS = ["register_date", "change", "sponsor", "town", "sponsor_type", "field", "before", "after", "source"]
NAME, TOWN, KIND, COMPLIANCE = "Sponsor Name", "Town/City", "Sponsor Type", "Immigration Compliance"
MINIMUM = 700  # sponsors; a much smaller register means a broken download


def parse(raw, updated):
    """One entry per sponsor and town, with the sorted values of every other column."""
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    columns = [squeeze(c) for c in reader.fieldnames or ()]
    if not {NAME, TOWN, KIND, "Status", "Route", COMPLIANCE} <= set(columns):
        raise SourceError(f"UK student register: unexpected columns {columns}")
    reader.fieldnames = columns
    found = {}
    for row in reader:
        name, town = squeeze(row[NAME]), squeeze(row[TOWN])
        if not name:
            continue
        item = found.setdefault((name.lower(), town.lower()), {"name": name, "town": town, "values": {}})
        for column in columns:
            if column and column not in (NAME, TOWN):
                values = item["values"].setdefault(column, [])
                if squeeze(row[column]) and squeeze(row[column]) not in values:
                    values.append(squeeze(row[column]))
                    values.sort()
    return {"updated": updated, "columns": [c for c in columns if c and c not in (NAME, TOWN)],
            "sponsors": [found[k] for k in sorted(found)]}


def load():
    page = json.loads(fetch(API))
    links = [a["url"] for a in page["details"]["attachments"] if a.get("url", "").lower().endswith(".csv")]
    if not links:
        raise SourceError("UK student register: no CSV on the publication page")
    register = parse(fetch(links[0]), page["public_updated_at"][:10])
    if len(register["sponsors"]) < MINIMUM:
        raise SourceError(f"UK student register: only {len(register['sponsors'])} sponsors")
    return register


def compare(before, after):
    """A renamed sponsor shows up as removed and added."""
    old, new = ({(s["name"].lower(), s["town"].lower()): s for s in r["sponsors"]} for r in (before, after))

    def row(change, item, field="", was="", now=""):
        return dict(zip(FIELDS, [after["updated"], change, item["name"], item["town"],
                                 "; ".join(item["values"].get(KIND, [])), field, was, now, PAGE]))

    for k in sorted(new.keys() - old.keys()):
        yield row("added", new[k])
    for k in sorted(old.keys() - new.keys()):
        yield row("removed", old[k])
    for k in sorted(new.keys() & old.keys()):
        for column in dict.fromkeys(before["columns"] + after["columns"]):
            was, now = ("; ".join(s["values"].get(column, [])) for s in (old[k], new[k]))
            if was != now:
                yield row("changed", new[k], column, was, now)


def write_rows(path, fields, rows, mode="w"):
    with open(path, mode, newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fields, lineterminator="\n")
        if mode == "w":
            writer.writeheader()
        writer.writerows(rows)


def save(register, path=SAVED):
    """One sponsor per line, so that git only stores what changed."""
    head = json.dumps({"updated": register["updated"], "columns": register["columns"]})[:-1]
    lines = ",\n".join(json.dumps(s, ensure_ascii=False, separators=(",", ":")) for s in register["sponsors"])
    path.write_text(f'{head},\n"sponsors":[\n{lines}\n]}}\n', "utf-8")


def update(register, saved=SAVED, history=HISTORY):
    """Log the changes since the saved register, then replace it. Returns the number of changes."""
    rows = list(compare(json.loads(saved.read_text("utf-8")), register)) if saved.exists() else []
    if rows or not history.exists():
        write_rows(history, FIELDS, rows, "a" if history.exists() else "w")
    save(register, saved)
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--since", help="report the logged changes from this register date (YYYY-MM-DD)")
    parser.add_argument("--plans", action="store_true", help="list sponsors with a compliance mention")
    parser.add_argument("--out")
    options = parser.parse_args()
    if (options.since or options.plans) and not options.out:
        parser.error("--out is required for a report")
    if options.since:
        with open(HISTORY, newline="", encoding="utf-8") as file:
            rows = [r for r in csv.DictReader(file) if r["register_date"] >= options.since]
        write_rows(options.out, FIELDS, rows)
        print(f"{len(rows)} changes written to {options.out}")
        return
    if options.plans:
        saved = json.loads(SAVED.read_text("utf-8"))
        rows = [{"sponsor": s["name"], "town": s["town"], "sponsor_type": "; ".join(s["values"][KIND]),
                 "status": "; ".join(s["values"]["Status"]), "compliance": "; ".join(s["values"][COMPLIANCE]),
                 "register_date": saved["updated"], "source": PAGE}
                for s in saved["sponsors"] if s["values"].get(COMPLIANCE)]
        write_rows(options.out, list(rows[0]) if rows else ["sponsor"], rows)
        print(f"{len(rows)} sponsors written to {options.out}")
        return
    register = load()
    print(update(register), "UK student register changes logged,", len(register["sponsors"]), "sponsors,",
          register["updated"])


if __name__ == "__main__":
    main()
