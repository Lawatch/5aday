import asyncio

from apify import Actor

from .registers import COUNTRIES, Index, SourceError, is_kvk, load, search

EVENT = "sponsor-record"
BATCH = 500


async def push(items):
    """Save and bill found records. Return how many were delivered: the user's spending limit can stop it early."""
    delivered = 0
    for start in range(0, len(items), BATCH):
        result = await Actor.push_data(items[start:start + BATCH], charged_event_name=EVENT)
        delivered += result.charged_count
        if result.event_charge_limit_reached:
            Actor.log.warning("Spending limit reached, stopping here.")
            break
    return delivered


async def main():
    async with Actor:
        given = await Actor.get_input() or {}
        countries = [c for c in COUNTRIES if c in (given.get("countries") or COUNTRIES)]
        companies = list(dict.fromkeys(c.strip() for c in given.get("companies") or [] if c.strip()))
        if not countries:
            await Actor.fail(status_message=f"No valid country. Use one of: {', '.join(COUNTRIES)}.")
            return

        loaded = await asyncio.gather(*(asyncio.to_thread(load, c) for c in countries), return_exceptions=True)
        registers, failed = {}, []
        for country, result in zip(countries, loaded):
            if isinstance(result, SourceError):
                Actor.log.error(f"{country}: {result}")
                failed.append(country)
            elif isinstance(result, BaseException):
                raise result
            else:
                registers[country] = result
                Actor.log.info(f"{country}: {len(result)} organisations")
        if not registers:
            await Actor.fail(status_message="No register could be read. Nothing was charged for records.")
            return

        found = delivered = missing = 0
        if companies:
            limit = given.get("maxMatchesPerCompany") or 3
            indexes = {country: Index(records) for country, records in registers.items()}
            hits, misses = [], []
            for company in companies:
                for country, index in indexes.items():
                    if is_kvk(company) and country != "NL":
                        continue  # only the Dutch register has company numbers
                    match, records = index.find(company, limit)
                    hits += [{"query": company, "match": match, **r} for r in records]
                    if not records:
                        misses.append({"query": company, "match": "none", "country": country})
            found, missing = len(hits), len(misses)
            if misses:
                await Actor.push_data(misses)  # free: no event name
            delivered = await push(hits)
        else:
            left = given.get("maxItems") or 100
            for records in registers.values():
                hits = list(search(records, given.get("keyword") or "", given.get("city") or "",
                                   given.get("route") or ""))[:left]
                found, left = found + len(hits), left - len(hits)
                delivered += await push(hits)
                if delivered < found or not left:
                    break

        message = f"{delivered} records delivered"
        if delivered < found:
            message += f" of at least {found}: your spending limit was reached"
        if companies:
            message += f", {missing} company/country checks without a match (free)"
        if failed:
            message += f". Unavailable registers, not checked: {', '.join(failed)}"
        await Actor.set_status_message(message, is_terminal=True)
        Actor.log.info(message)
