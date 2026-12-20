"""Load test of two read endpoints, one of them analytic.

Run it against a local API, never against a shared one:
    locust -f loadtest/locustfile.py --headless --host http://localhost:8000 -u 10 -r 10 -t 60s
"""
import random

from locust import HttpUser, between, task

# Some of the cities refreshed by the weather ETL, so the test measures our API and not Open-Meteo
CITIES = [
    (41.617, 0.62),    # Lleida
    (41.39, 2.17),     # Barcelona
    (40.42, -3.70),    # Madrid
    (48.85, 2.35),     # Paris
    (51.51, -0.13),    # London
    (40.71, -74.01),   # New York
    (-23.55, -46.63),  # Sao Paulo
    (-1.29, 36.82),    # Nairobi
    (35.68, 139.69),   # Tokyo
    (-33.87, 151.21),  # Sydney
]


class Visitor(HttpUser):
    """Someone without login who looks at recommendations and at the map."""
    wait_time = between(0.5, 1.5)  # seconds between two requests of the same user

    @task
    def recommendations(self):
        lat, lon = random.choice(CITIES)
        # name: group every city in one line of the results
        self.client.get("/recommendations", params={"lat": lat, "lon": lon}, name="/recommendations")

    @task
    def world_map(self):
        self.client.get("/analytics/map", name="/analytics/map")
