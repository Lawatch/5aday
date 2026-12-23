# Visa Sponsor Checker: UK, Netherlands & Ireland

Check a list of employers against the official work visa registers of three countries in one run, or search and export the registers.

| Country | Official source | What a match means |
|---|---|---|
| United Kingdom (`GB`) | [Register of licensed sponsors: workers](https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers) | The organisation holds a sponsor licence, with its town, routes and rating |
| Netherlands (`NL`) | [IND public register, work](https://ind.nl/en/public-register-recognised-sponsors/public-register-work) | Recognised sponsor for work and highly skilled migrants, with its KvK number |
| Ireland (`IE`) | [Employment permits issued to companies](https://www.gov.ie/en/department-of-enterprise-tourism-and-employment/publications/employment-permit-statistics-2026) | Employment permits were issued, with the count for the last two years and the latest month |

The registers are downloaded at each run, so results are as fresh as the official files.

## Input

Check employers by name or Dutch KvK number:

```json
{ "companies": ["Booking.com", "Google", "33144302"], "countries": ["GB", "NL", "IE"], "maxMatchesPerCompany": 3 }
```

Or leave `companies` empty and search:

```json
{ "countries": ["GB"], "city": "Leeds", "route": "Skilled Worker", "maxItems": 500 }
```

## Output

```json
{
  "query": "Google",
  "match": "partial",
  "country": "IE",
  "organisation": "Google Ireland Limited",
  "city": null,
  "county": null,
  "routes": ["Employment permit"],
  "ratings": [],
  "kvkNumber": null,
  "permitsByYear": { "2026": 277, "2025": 368 },
  "latestPermitMonth": "2026-11",
  "registerUpdatedAt": "2026-11",
  "sourceUrl": "https://www.gov.ie/en/department-of-enterprise-tourism-and-employment/publications/employment-permit-statistics-2026"
}
```

`match` is `exact` (same name, ignoring case, accents and Ltd, B.V. and similar), `partial` (the name contains your query), `kvk`, or `none`. A `partial` match can be another company: check it before you rely on it.

## Price

$0.002 per record found. A company without a match is free.

## Limits

- A match does not mean that the employer has a vacancy or will sponsor someone.
- The Irish list shows past permits, not licences. An employer that is missing may still hire from abroad.
- Employers are often registered under a legal name that differs from the brand.
- People listed under their own name, such as "Dr J Smith", are left out.
- If one register is unavailable, the run continues with the others and says so in its status message.

Not affiliated with any government. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Source of the Dutch data: IND.

## For maintainers

The same data also feeds a free web page: `index.html`, `search.js` and `data/`.

```
pip install -r requirements.txt pytest
python3 build.py             # refresh data/ and the figures in index.html
python3 -m pytest tests && node tests/test_search.js
```

GOV.UK only keeps the latest UK register. Each run of `build.py` first logs what changed (added, removed, downgraded to B, no longer B-rated) in `data/changes-gb.csv`, so run it every working day. `python3 build.py GB` refreshes the UK only. The history starts on 22 December 2026. Weekly report:

```
python3 veille.py GB --since 2026-12-28 --care --out /tmp/changes.csv
```

`samples/` holds an example. `--care` recognises care and health providers by their name only, so it misses some.

Before publishing on Apify, copy the event of `.actor/pay_per_event.json` into the pricing settings and do not price `apify-default-dataset-item`, or users would pay for companies without a match.

## Student sponsors

`etudiants.py` keeps a daily history of the UK [register of student sponsors](https://www.gov.uk/government/publications/register-of-licensed-sponsors-students): sponsors added or removed, and changes of status, route or compliance mention such as "Subject To Action Plan". `python3 build.py GB` runs it too. Changes are in `data/changes-gb-students.csv`, from 23 December 2026 on.
