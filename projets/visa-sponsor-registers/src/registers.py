"""Download, parse and match the official registers. No Apify code here, so it can be tested alone."""
import csv
import datetime as dt
import html
import io
import json
import re
import time
import unicodedata
import urllib.error
import urllib.request

import openpyxl

USER_AGENT = "Mozilla/5.0 (compatible; visa-sponsor-registers/0.1)"
UK_API = "https://www.gov.uk/api/content/government/publications/register-of-licensed-sponsors-workers"
UK_PAGE = "https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers"
NL_PAGE = "https://ind.nl/en/public-register-recognised-sponsors/public-register-work"
IE_PAGE = ("https://www.gov.ie/en/department-of-enterprise-tourism-and-employment/"
           "publications/employment-permit-statistics-{year}")
IE_ARCHIVE = "https://www.enterprise.gov.ie/en/publications/publication-files/permits-issued-to-companies-{year}.xlsx"
COUNTRIES = ("GB", "NL", "IE")


class SourceError(RuntimeError):
    """A register could not be read, or no longer looks like it used to."""


def fetch(url, attempts=4):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code < 500 and error.code != 429:
                raise SourceError(f"HTTP {error.code} on {url}") from error
            reason = f"HTTP {error.code}"
        except OSError as error:
            reason = str(error)
        if attempt < attempts - 1:
            time.sleep(2 ** attempt)
    raise SourceError(f"{reason} on {url}")


def squeeze(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()


def record(country, name, source, updated, **fields):
    base = dict(country=country, organisation=name, city=None, county=None, routes=[], ratings=[],
                kvkNumber=None, permitsByYear=None, latestPermitMonth=None)
    return {**base, **fields, "registerUpdatedAt": updated, "sourceUrl": source}


# --- Private individuals ---------------------------------------------------

TITLE = re.compile(r"(?:mr|mrs|ms|miss|dr|prof|professor|rev)\b\.?\s", re.I)
CORPORATE = re.compile(r"\b(?:ltd|limited|llp|plc|dac|clg|company|b\.?v|n\.?v)\b", re.I)


def without_individuals(records):
    """Registers include a few people trading under their own name ("Dr J Smith").

    Keep only their trading name when there is one, and leave them out otherwise.
    """
    kept = []
    for item in records:
        name = item["organisation"]
        if TITLE.match(name) and not CORPORATE.search(name):
            name = trading_names(name)[-1].strip()
            if not name or TITLE.match(name):
                continue
            item = {**item, "organisation": name}
        kept.append(item)
    return kept


# --- United Kingdom -------------------------------------------------------

def parse_uk(raw, updated):
    """The CSV has one line per route. Group it into one record per organisation and town."""
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    expected = {"Organisation Name", "Town/City", "County", "Type & Rating", "Route"}
    if not expected <= set(rows.fieldnames or ()):
        raise SourceError(f"UK register: unexpected columns {rows.fieldnames}")
    found = {}
    for row in rows:
        name, city, county = (squeeze(row[k]) for k in ("Organisation Name", "Town/City", "County"))
        if not name:
            continue
        item = found.setdefault((name.lower(), city.lower()), None)
        if item is None:
            item = found[name.lower(), city.lower()] = record(
                "GB", name, UK_PAGE, updated, city=city or None, county=county or None)
        for key, value in (("routes", squeeze(row["Route"])), ("ratings", squeeze(row["Type & Rating"]))):
            if value and value not in item[key]:
                item[key].append(value)
    return list(found.values())


def load_uk():
    page = json.loads(fetch(UK_API))
    links = [a["url"] for a in page["details"]["attachments"] if a.get("url", "").lower().endswith(".csv")]
    if not links:
        raise SourceError("UK register: no CSV on the publication page")
    return parse_uk(fetch(links[0]), page["public_updated_at"][:10])


# --- Netherlands ----------------------------------------------------------

def parse_nl(raw):
    text = raw.decode("utf-8")
    rows = re.findall(r'<tr>\s*<th scope="row">(.*?)</th>\s*<td>(.*?)</td>\s*</tr>', text, re.S)
    if not rows:
        raise SourceError("NL register: table not found")
    match = re.search(r"last updated on (\d{1,2} \w+ \d{4})", text)
    updated = dt.datetime.strptime(match[1], "%d %B %Y").date().isoformat() if match else None
    clean = lambda cell: squeeze(html.unescape(re.sub(r"<[^>]+>", " ", cell)))
    return [record("NL", clean(name), NL_PAGE, updated, kvkNumber=clean(kvk) or None,
                   routes=["Work and highly skilled migrant"]) for name, kvk in rows if clean(name)]


def load_nl():
    return parse_nl(fetch(NL_PAGE))


# --- Ireland --------------------------------------------------------------

MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


def parse_ie(raw, year):
    """Return {employer: (total, latest month)}. The header wording changes from year to year."""
    sheet = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True).worksheets[0]
    rows = sheet.iter_rows(values_only=True)
    for header in rows:
        months = {}
        for position, cell in enumerate(header):
            word = squeeze(cell).lower().removeprefix("permits issued ")
            if word[:3] in MONTHS:
                months[position] = MONTHS.index(word[:3]) + 1
        if months:
            break
    else:
        raise SourceError(f"IE permits {year}: header not found")
    result = {}
    for row in rows:
        name = squeeze(row[0])
        if not name or name.lower() in ("total", "grand total"):
            continue
        counts = {m: int(row[p]) for p, m in months.items() if p < len(row) and row[p]}
        if counts:
            result[name] = (sum(counts.values()), f"{year}-{max(counts):02d}")
    if not result:
        raise SourceError(f"IE permits {year}: no employer found")
    return result, f"{year}-{max(months.values()):02d}"


def merge_ie(years):
    """years: [(year, source url, {employer: (total, latest)}, last month covered)], newest first."""
    merged = {}
    for year, source, employers, covered in years:
        for name, (total, latest) in employers.items():
            item = merged.setdefault(name.lower(), None)
            if item is None:
                item = merged[name.lower()] = record(
                    "IE", name, source, years[0][3], routes=["Employment permit"],
                    permitsByYear={str(y[0]): 0 for y in years}, latestPermitMonth=latest)
            item["permitsByYear"][str(year)] += total
    return list(merged.values())


def ie_file(year):
    """Recent years are linked from gov.ie, older ones have a fixed address."""
    page = IE_PAGE.format(year=year)
    try:
        link = re.search(r'https://assets\.gov\.ie/[^"\s]*companies[^"\s]*\.xlsx', fetch(page).decode("utf-8"))
        if link:
            return page, fetch(link[0])
    except SourceError:
        pass
    archive = IE_ARCHIVE.format(year=year)
    try:
        return archive, fetch(archive)
    except SourceError:
        return None


def load_ie(today=None):
    current = (today or dt.date.today()).year
    years = []
    for year in range(current, current - 3, -1):  # in January the new year's file does not exist yet
        found = ie_file(year)
        if found:
            years.append((year, found[0], *parse_ie(found[1], year)))
        if len(years) == 2:
            break
    if not years:
        raise SourceError("IE permits: no file found for the last three years")
    return merge_ie(years)


LOADERS = {"GB": load_uk, "NL": load_nl, "IE": load_ie}


def load(country):
    return without_individuals(LOADERS[country]())


# --- Matching -------------------------------------------------------------

LEGAL = {"ltd", "limited", "plc", "llp", "lp", "inc", "llc", "corp", "corporation", "company", "co", "bv", "nv", "vof",
         "dac", "uc", "ulc", "clg", "cic", "cio", "unlimited", "designated", "activity", "gmbh", "sa", "ag", "the"}


def tokens(name):
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower().replace("&", " and ")
    text = re.sub(r"['’.]", "", text)  # B.V. -> bv, Sainsbury's -> sainsburys
    words = re.findall(r"[a-z0-9]+", text)
    return tuple(w for w in words if w not in LEGAL) or tuple(words)


def trading_names(name):
    """'Foo Ltd t/a Bar' is known under both names."""
    return re.split(r"\s+(?:t/a|trading as)\s+", name, flags=re.I)


def is_kvk(query):
    return bool(re.fullmatch(r"\d{7,8}", query.replace(" ", "")))


class Index:
    def __init__(self, records):
        self.exact, self.words, self.kvk = {}, {}, {}
        for item in records:
            for name in {name for name in trading_names(item["organisation"]) if name.strip()}:
                words = tokens(name)
                self.exact.setdefault(words, []).append(item)
                for word in set(words):
                    self.words.setdefault(word, []).append((words, item))
            if item["kvkNumber"]:
                self.kvk.setdefault(item["kvkNumber"].zfill(8), []).append(item)

    def find(self, query, limit):
        """Return (match type, records): kvk, exact, partial (all query words present in order) or none."""
        if is_kvk(query):
            hits = self.kvk.get(query.replace(" ", "").zfill(8), [])
            return ("kvk" if hits else "none"), hits[:limit]
        wanted = tokens(query)
        if not wanted:
            return "none", []
        if wanted in self.exact:
            return "exact", self.exact[wanted][:limit]
        rarest = min((self.words.get(w, []) for w in wanted), key=len)
        size = len(wanted)
        hits = {}
        for words, item in rarest:
            places = [i for i in range(len(words) - size + 1) if words[i:i + size] == wanted]
            if places:  # a name that starts with the query is a better candidate
                hits.setdefault(id(item), (places[0], len(words), item["organisation"], item))
        ranked = sorted(hits.values(), key=lambda h: h[:3])
        return ("partial" if ranked else "none"), [h[3] for h in ranked[:limit]]


def search(records, keyword="", city="", route=""):
    keyword, city, route = keyword.lower().strip(), city.lower().strip(), route.lower().strip()
    for item in records:
        if (keyword in item["organisation"].lower()
                and (not city or city in (item["city"] or "").lower())
                and (not route or any(route in r.lower() for r in item["routes"]))):
            yield item
