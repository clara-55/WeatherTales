from datetime import datetime, timezone

from app.clients.http import ExternalAPIError, get_json
from app.db.mongo import db
from app.etl.runs import save_run   

HOLIDAYS_URL = "https://date.nager.at/api/v3/PublicHolidays/{year}/{country}"
COUNTRIES = [
    "ES", "FR", "PT", "IT", "DE", "GB",     # Europe
    "US", "CA", "MX", "BR", "AR", "CO",     # America
    "ZA", "EG", "MA", "NG", "KE",           # Africa
    "CN", "JP", "KR", "ID", "TR",           # Asia
    "AU", "NZ",                             # Oceania
]

async def fetch_holidays(country: str, year: int) -> list[dict]:
    """Ask Nager.Date for the public holidays of a country in a year"""
    return await get_json(HOLIDAYS_URL.format(year=year, country=country))

def clean_holiday(holiday:dict) -> dict:
    """Keep only the fields we need, with the date as a real UTC datetime"""
    return {
        "date": datetime.fromisoformat(holiday["date"]).replace(tzinfo=timezone.utc),
        "local_name": holiday["localName"],
        "name": holiday["name"],
        "country": holiday["countryCode"],
        # Regions that celebrate it, like "ES-CT". Empty? the whole country
        "regions": holiday.get("counties") or [],
        "fetched_at": datetime.now(timezone.utc),
    }

async def save_holiday(holiday: dict) -> bool:
    """Insert the holiday, or update it if it already exists. True when it was new."""
    key = {field: holiday[field] for field in ("country", "date", "name")}
    fields = {name: value for name, value in holiday.items() if name != "regions"}
    result = await db.holidays.update_one(
        key,
        # The same holiday can come split in several entries, each with its regions: join them
        {"$set": fields, "$addToSet": {"regions": {"$each": holiday["regions"]}}},
        upsert=True,
    )
    return result.upserted_id is not None

async def run_holidays_etl(run_id: str | None = None) -> dict:
    """Refresh the holidays of this year and the next one, and record the execution."""
    started_at = datetime.now(timezone.utc)
    read = saved = inserted = 0
    errors = []
    for country in COUNTRIES:
        # Next year  too: in December there is almost nothing left of this one."""
        for year in (started_at.year, started_at.year + 1):
            try:
                holidays = await fetch_holidays(country, year)
                read += len(holidays)
                for holiday in holidays:
                    inserted += await save_holiday(clean_holiday(holiday))
                    saved += 1
            except ExternalAPIError as error:
                errors.append(str(error))
            except Exception as error:
                errors.append(f"{country} {year}: {type(error).__name__}: {error}")
    return await save_run("nager-date", started_at, read, saved, errors, run_id, inserted)