# WeatherTales

Book and film recommendations based on the weather, local culture, public holidays, and your personal tastes!

<p align="center">
  <img width="650" alt="WeatherTales Architecture" src="https://github.com/user-attachments/assets/1f2fc6ba-a67a-49b7-9e0a-2aae32af920c" />
</p>

## Overview

**WeatherTales** is a distributed web application built for the **Distributed Computing — Project 2 (2026/27)** course at the University of Lleida. It integrates four public APIs into a MongoDB database through scheduled ETL pipelines and exposes a REST API (FastAPI) and a web app served by the same API: today's recommendations for a place, an interactive world map, a profile page and, only for admins, an admin page.

### Data Sources

- **Weather:** [Open-Meteo](https://open-meteo.com/) — current conditions and weather codes.
- **Public Holidays:** [Nager.Date](https://date.nager.at/) — national and regional holidays.
- **Movies:** [TMDB](https://www.themoviedb.org/) — film catalogue and genres.
- **Books:** [Open Library](https://openlibrary.org/) — book catalogue, through its search API.

> *This product uses the TMDB API but is not endorsed or certified by TMDB.*

## Key Features

- **Context-Aware Recommendations:** Combines weather mood mapping (10 shared genres), upcoming holiday themes, log-scaled popularity, and the user's `taste_profile` (explicit preferences + feedback with Laplace smoothing).
- **Automated Ingestion (DISL):** Background ETL jobs scheduled with APScheduler, idempotent upserts into MongoDB, execution history logging (`etl_runs`), and precalculated recommendations for 41 cities.
- **Web App:** Plain JavaScript (no build step) in a magazine style whose colours follow the weather mood of the chosen place (a storm turns the page into a "night edition"). Like, dislike, want-to-read and read buttons on every item, a world map with the mood and day/night of 41 cities, a profile page to edit your data and genres, see your tastes and manage your list, and an admin page (`#admin`, only shown to admins) with the state of each data source and a button to run its ETL, the users with their roles, and the API usage stats.
- **Analytics Endpoints:** 5 endpoints under `/analytics/*` with UTC date validation, pagination, and explicit `incomplete_data` / `missing_sources` flags.
- **Security & Auth:** JWT authentication (short-lived access tokens + rotating single-use refresh tokens in MongoDB), salted Argon2 password hashing, indistinguishable login responses against timing attacks, RBAC (`user` / `admin`), restricted CORS, and a unified JSON error format.
- **Resilience & Observability:** Explicit HTTP timeouts, exponential backoff retries (timeouts, 429, 5xx), stale cache fallback, `/health` check, structured JSON logging with `X-Request-ID`, and per-endpoint / per-user usage stats (`request_stats`, `user_request_stats`).

## Quick Start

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

Variables read by the app (`app/core/config.py`):

| Variable | Required | Default | What it is |
| :--- | :--- | :--- | :--- |
| `JWT_SECRET` | Yes | — | Secret used to sign the JWT tokens. The app does not start without it. |
| `MONGO_URI` | No | `mongodb://mongo:27017` with Docker Compose (the local container) | MongoDB connection string. Put your Atlas URI here to use Atlas. |
| `MONGO_DB` | No | `weathertales` | Database name. |
| `TMDB_TOKEN` | For movies | empty | TMDB **API Read Access Token** (sent as `Bearer`). Without it there are no movies; the other sources still work. |
| `CORS_ORIGINS` | No | `http://localhost:3000,http://localhost:5173` | Allowed origins, comma separated. The web at `:8000` is served by the API itself and does not need it. |

Token lifetimes are constants in `app/core/config.py`, not variables: access token 15 minutes, refresh token 7 days.

3. **Start the application:**

With **MongoDB Atlas** (`MONGO_URI` set in `.env`), only the API container starts:

```bash
docker compose up --build
```

Without Atlas, start also the **local MongoDB** container. It belongs to the `local` profile, so it only starts when you ask for it, and the default `MONGO_URI` already points to it (leave `MONGO_URI` out of `.env`):

```bash
docker compose --profile local up --build
```

At startup the scheduler loads the weather (Open-Meteo, 41 cities) and the holidays (Nager.Date) right away. Books (Open Library) and movies (TMDB) are refreshed once a day; to load them now, run their ETL as an admin (step 5).

4. **Open the app and API docs:**

- **Web App / Map:** `http://localhost:8000`
- **Swagger UI (OpenAPI):** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

5. **Create the first admin:**

There is no admin by default and no endpoint can create the first one, on purpose: `POST /auth/register` always creates a `user`. So the first admin is made by hand in the database:

1. Register normally, from the web ("Crea un compte") or with `POST /auth/register`.
2. Change your role to `admin` in MongoDB:
   - **Local MongoDB** (profile `local`):

     ```bash
     docker compose exec mongo mongosh weathertales --eval 'db.users.updateOne({email: "you@example.com"}, {$set: {role: "admin"}})'
     ```

     It should print `matchedCount: 1, modifiedCount: 1`. A `matchedCount: 0` means the email is wrong.
   - **MongoDB Atlas:** in the Atlas web console open *Data Explorer*, database `weathertales`, collection `users`. Filter with `{ email: "you@example.com" }`, edit the document, change `role` from `"user"` to `"admin"` and save. You can also run the same `updateOne` with `mongosh "<your MONGO_URI>"`.
3. Reload the web. The **Administració** link appears in the menu and opens the admin page (`#admin`). The API reads the role from the database on every request, so your current tokens already work as admin.

From then on there is no need to touch the database: an admin can make other users admins from the role menu of the admin page, or with `PUT /users/{id}/role`. An admin cannot take the admin role from themself (`400`).

To load books and movies without waiting a day, press **Executa ara** next to Open Library and TMDB on the admin page, or call these as the admin (or use Swagger):

```bash
curl -X POST http://localhost:8000/etl/open-library/run -H "Authorization: Bearer <ACCESS_TOKEN>"
curl -X POST http://localhost:8000/etl/tmdb/run -H "Authorization: Bearer <ACCESS_TOKEN>"
```

Each call answers `202` with a `run_id` and the ETL runs in the background; `GET /etl/{source}/results` shows the summary of its last run and what it stored.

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
| **Me** | `POST /me/feedback` | User | Like, dislike, want to read or read an item |
| | `DELETE /me/feedback/{id}` | User | Take a feedback back |
| | `GET /me/library` | User | Want-to-read or read list, with the title and cover of each item from the catalogue |
| | `GET /me/insights` | User | Feedback counts and taste profile, computed with the current genres |
| **Recommendations** | `GET /recommendations` | Public (login optional) | Books and movies for the weather of a point, with the reason for each one; with login, the user's tastes count and what they read is left out |
| **Weather** | `GET /weather` | Public | Current weather and mood of the region of a point (cached) |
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

The repository includes **67 automated tests** (`pytest` + `pytest-asyncio`) using in-memory fakes and mocks—no network access or live MongoDB required. The test tools are not in `requirements.txt`, and the app needs `JWT_SECRET` to import (any value of 32 or more characters):

```bash
pip install -r requirements.txt pytest pytest-asyncio httpx
JWT_SECRET=test-only-secret-for-pytest-runs-only python -m pytest -v
```

Test coverage includes:

- Authentication (Argon2 hashing, JWT roundtrip, invalid/wrong token type rejection)
- Analytics endpoints (UTC normalization, inverted ranges, `incomplete_data`, usage `avg_ms`)
- Recommendation scoring, genre/mood mapping, holiday theming, and precalculation
- User feedback: tastes that follow the genres just chosen, and the list with titles from the catalogue
- Web app: the page and its static files are served
- ETL router security (401/403) and pagination validation (422)
- Resilience (stale cache fallback and 503 on database outage)

## Authors

- **Clara Escuer Roure**
- **Agustí Prat Creus**