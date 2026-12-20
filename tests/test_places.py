from app.core.places import COUNTRIES, PLACES
from app.etl.weather import clean_weather, region_key


def test_every_place_has_its_own_weather_cell():
    # Two places in the same cell would overwrite each other's weather
    cells = {region_key(place.lat, place.lon) for place in PLACES}
    assert len(cells) == len(PLACES)


def test_coordinates_are_valid():
    assert all(-90 <= place.lat <= 90 and -180 <= place.lon <= 180 for place in PLACES)


def test_region_belongs_to_its_country():
    assert all(place.region.startswith(f"{place.country}-") for place in PLACES if place.region)


def test_countries_are_not_repeated():
    assert len(COUNTRIES) == len(set(COUNTRIES)) == 24


def test_clean_weather_keeps_the_cell_and_the_reading():
    weather = clean_weather(41.617, 0.62, {"time": "2026-12-20T10:15", "temperature_2m": 8.5, "weather_code": 45})
    assert weather["region_key"] == "41.50_0.50"
    assert (weather["temperature"], weather["weather_code"]) == (8.5, 45)
    assert weather["observed_at"].isoformat() == "2026-12-20T10:15:00+00:00"