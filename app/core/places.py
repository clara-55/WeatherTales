""" Places of the world map: the only list of cities, countries and regions we follow."""
import math

from typing import NamedTuple

class Place(NamedTuple):
    name: str
    country: str    #ISO code, like "ES"
    region: str | None #ISO code, like "ES-CT". None when we have no regional holidays there
    lat: float
    lon: float

PLACES = [
    # Spain: one city per autonomous community, plus Lleida
    Place("Lleida", "ES", "ES-CT", 41.617, 0.62),
    Place("Barcelona", "ES", "ES-CT", 41.39, 2.17),
    Place("Madrid", "ES", "ES-MD", 40.42, -3.70),
    Place("Sevilla", "ES", "ES-AN", 37.39, -5.98),
    Place("Saragossa", "ES", "ES-AR", 41.65, -0.89),
    Place("Oviedo", "ES", "ES-AS", 43.36, -5.85),
    Place("Palma", "ES", "ES-IB", 39.57, 2.65),
    Place("Las Palmas", "ES", "ES-CN", 28.12, -15.43),
    Place("Santander", "ES", "ES-CB", 43.46, -3.81),
    Place("Toledo", "ES", "ES-CM", 39.86, -4.02),
    Place("Valladolid", "ES", "ES-CL", 41.65, -4.72),
    Place("Mérida", "ES", "ES-EX", 38.92, -6.34),
    Place("Santiago de Compostel·la", "ES", "ES-GA", 42.88, -8.54),
    Place("Logronyo", "ES", "ES-RI", 42.47, -2.45),
    Place("Múrcia", "ES", "ES-MC", 37.98, -1.13),
    Place("Pamplona", "ES", "ES-NC", 42.82, -1.64),
    Place("Vitòria", "ES", "ES-PV", 42.85, -2.67),
    Place("València", "ES", "ES-VC", 39.47, -0.38),
    # Europe
    Place("París", "FR", None, 48.85, 2.35),
    Place("Lisboa", "PT", None, 38.72, -9.14),
    Place("Roma", "IT", None, 41.90, 12.50),
    Place("Berlín", "DE", "DE-BE", 52.52, 13.40),
    Place("Londres", "GB", "GB-ENG", 51.51, -0.13),
    # America
    Place("Nova York", "US", "US-NY", 40.71, -74.01),
    Place("Toronto", "CA", "CA-ON", 43.65, -79.38),
    Place("Ciutat de Mèxic", "MX", None, 19.43, -99.13),
    Place("São Paulo", "BR", "BR-SP", -23.55, -46.63),
    Place("Buenos Aires", "AR", None, -34.60, -58.38),
    Place("Bogotà", "CO", None, 4.71, -74.07),
    # Africa
    Place("Ciutat del Cap", "ZA", None, -33.92, 18.42),
    Place("El Caire", "EG", None, 30.04, 31.24),
    Place("Casablanca", "MA", None, 33.57, -7.59),
    Place("Lagos", "NG", None, 6.52, 3.38),
    Place("Nairobi", "KE", None, -1.29, 36.82),
    # Asia
    Place("Pequín", "CN", None, 39.90, 116.41),
    Place("Tòquio", "JP", None, 35.68, 139.69),
    Place("Seül", "KR", None, 37.57, 126.98),
    Place("Jakarta", "ID", None, -6.21, 106.85),
    Place("Istanbul", "TR", None, 41.01, 28.98),
    # Oceania
    Place("Sydney", "AU", "AU-NSW", -33.87, 151.21),
    Place("Auckland", "NZ", "NZ-AUK", -36.85, 174.76),
]

# Every country once, in a fixed order
COUNTRIES = sorted({place.country for place in PLACES})

# Further than this from all our cities, we do not guess the country or the region
MAX_DISTANCE_KM = 150
def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance between two points over the surface of the Earth (haversine formula)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    a = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(a))


def nearest_place(lat: float, lon: float) -> Place | None:
    """Our closest city to a point, or None when they are all too far."""
    place = min(PLACES, key=lambda p: distance_km(lat, lon, p.lat, p.lon))
    return place if distance_km(lat, lon, place.lat, place.lon) <= MAX_DISTANCE_KM else None