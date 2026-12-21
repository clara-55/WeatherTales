# WeatherTales

Book and film recommendations based on the weather, local culture, public holidays, and your personal tastes!

<p align="center">
  <img width="650" alt="WeatherTales Architecture" src="https://github.com/user-attachments/assets/1f2fc6ba-a67a-49b7-9e0a-2aae32af920c" />
</p>

## Overview

**WeatherTales** is a distributed web application built for the **Distributed Computing — Project 2 (2026/27)** course at the University of Lleida. It integrates four public APIs into a MongoDB database through scheduled ETL pipelines and exposes a REST API (FastAPI) alongside two web interfaces: a user dashboard (with an interactive world map) and an admin panel.

### Data Sources

- **Weather:** [Open-Meteo](https://open-meteo.com/) — current conditions and weather codes.
- **Public Holidays:** [Nager.Date](https://date.nager.at/) — national and regional holidays.
- **Movies:** [TMDB](https://www.themoviedb.org/) — film catalogue and genres.
- **Books:** [Open Library](https://openlibrary.org/) — book catalogue by subject.

> *This product uses the TMDB API but is not endorsed or certified by TMDB.*

## Key Features

- **Context-Aware Recommendations:** Combines weather mood mapping (10 shared genres), upcoming holiday themes, log-scaled popularity, and the user's `taste_profile` (explicit preferences + feedback with Laplace smoothing).
- **Automated Ingestion (DISL):** Background ETL jobs scheduled with APScheduler, idempotent upserts into MongoDB, execution history logging (`etl_runs`), and precalculated recommendations for 41 cities.
- **Analytics Endpoints:** 5 endpoints under `/analytics/*` with UTC date validation, pagination, and explicit `incomplete_data` / `missing_sources` flags.
- **Security & Auth:** JWT authentication (short-lived access tokens + rotating single-use refresh tokens in MongoDB), salted Argon2 password hashing, indistinguishable login responses against timing attacks, RBAC (`user` / `admin`), restricted CORS, and a unified JSON error format.
- **Resilience & Observability:** Explicit HTTP timeouts, exponential backoff retries (timeouts, 429, 5xx), stale cache fallback, `/health` check, structured JSON logging with `X-Request-ID`, and per-endpoint / per-user usage stats (`request_stats`, `user_request_stats`).

## Quick Start

> **TODO (Agustí):** Verify the exact Docker Compose commands, local Mongo profile flag, and first-admin creation steps.

1. **Clone the repository:**

```bash
git clone https://github.com/clara-55/WeatherTales.git
cd WeatherTales
```

2. **Configure environment variables:**

Copy the template and fill in your credentials (never commit `.env`):

```bash
cp .env.example .env
```

Main variables: `MONGO_URI`, `JWT_SECRET`, `ACCESS_MINUTES`, `REFRESH_DAYS`, `CORS_ORIGINS`, and `TMDB_API_KEY`.

3. **Start the application:**

```bash
docker compose up --build
```

*(If running without internet/Atlas, start with the local MongoDB profile configured in `docker-compose.yml`.)*

4. **Open the app and API docs:**

- **Web App / Map:** `http://localhost:8000`
- **Swagger UI (OpenAPI):** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

## Main API Endpoints

| Group | Method & Path | Access | Description |
| :--- | :--- | :--- | :--- |
| **Auth** | `POST /auth/register` | Public | Create a `user` account |
| | `POST /auth/login` | Public | Authenticate and issue JWT pair |
| | `POST /auth/refresh` | Refresh token | Rotate refresh token and issue new pair |
| | `POST /auth/logout` | Refresh token | Revoke refresh token in MongoDB |
| **Users** | `GET /users` | Admin | Paginated list of users (filterable by role) |
| | `GET/PUT/DELETE /users/{id}` | Owner / Admin | View, edit, or soft-delete account |
| | `PUT /users/{id}/role` | Admin | Update user role |
| **Me** | `POST /me/feedback` | User | Save feedback and update `taste_profile` |
| **Analytics** | `GET /analytics/map` | Public | Current weather + precalculated recommendations |
| | `GET /analytics/genre-by-weather` | Public | Genre counts aggregated by mood (`weather_obs`) |
| | `GET /analytics/holidays/upcoming` | Public | Upcoming holidays paired with themed works |
| | `GET /analytics/weather/trends` | Public | Paginated historical weather series |
| | `GET /analytics/usage` | Admin | ETL runs, `request_stats`, and `user_request_stats` |
| **ETL** | `POST /etl/{source}/run` | Admin | Trigger manual ETL run (`202`) |
| | `GET /etl/{source}/results` | Admin | Latest execution result |
| | `GET /etl/{source}/history` | Admin | Paginated execution history |
| **System** | `GET /health` | Public | MongoDB and external sources health status |

## Example API Calls

**Login:**

```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "your-password"}'
```

**Get upcoming holidays in Spain:**

```bash
curl "http://localhost:8000/analytics/holidays/upcoming?country=ES"
```

**Get admin usage statistics:**

```bash
curl http://localhost:8000/analytics/usage \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

## Running Tests

The repository includes **53 automated tests** (`pytest` + `pytest-asyncio`) using in-memory fakes and mocks—no network access or live MongoDB required:

```bash
python -m pytest -v
```

Test coverage includes:

- Authentication (Argon2 hashing, JWT roundtrip, invalid/wrong token type rejection)
- Analytics endpoints (UTC normalization, inverted ranges, `incomplete_data`, usage `avg_ms`)
- Recommendation scoring, genre/mood mapping, holiday theming, and precalculation
- ETL router security (401/403) and pagination validation (422)
- Resilience (stale cache fallback and 503 on database outage)

## Authors

- **Clara Escuer Roure**
- **Agustí Prat Creus**