# TripCast - Weather-Aware Trip Planner

Plan a trip, and TripCast fetches the weather forecast for your destination and dates, then builds a **packing list from the forecast** (rain gear for wet days, a jacket for cold nights, sunscreen for hot days). It also has a map for places you want to visit, a budget tracker, and a read-only link you can share with your travel group.

**Stack:** Python, Django, MySQL, Requests, HTML, CSS, JavaScript (fetch / AJAX), Bootstrap 5, Leaflet.js, Chart.js

## External APIs (free, no API key needed)
| API | Used for |
|---|---|
| [Open-Meteo Geocoding](https://open-meteo.com/en/docs/geocoding-api) | City name to latitude / longitude (destination autocomplete) |
| [Open-Meteo Forecast](https://open-meteo.com/en/docs) | Daily max / min temperature and rain probability |
| OpenStreetMap tiles via Leaflet | Interactive map |

Forecasts are available only for roughly the next two weeks, so the app clips trip dates to that window and shows a clear message when a trip is further away. Check the Open-Meteo docs for current limits and terms of use.

## Features
- Sign up, log in, log out (Django auth); every trip is private to its owner
- Destination search with live suggestions (AJAX, no page reload)
- Daily forecast cards (high / low, rain %), **cached in MySQL for 3 hours** so repeated visits do not call the API again
- **Rule-based packing list** generated from the forecast; add your own items; tick items off with AJAX and a live progress bar
- "Update from forecast" adds new rule-based items while keeping your own and already-packed items
- Map with a pin for the destination; click the map to save places to visit
- Budget tracker with a Chart.js category breakdown
- Read-only share link for friends and family
- Friendly handling of API failures (timeout, no network, city not found, trip too far ahead)

## Database design (MySQL)
| Table | Purpose |
|---|---|
| `auth_user` | Django users |
| `trips_trip` | Destination, coordinates, dates, travellers, share token, forecast cache timestamp |
| `trips_forecastday` | Cached forecast per trip day (unique per trip + date) |
| `trips_packingitem` | Packing items; `auto_added` marks rule-generated items |
| `trips_place` | Places saved on the map |
| `trips_expense` | Budget entries |

## How the packing list works
```
rules = [
  (max rain >= 50%,        Umbrella, Raincoat, Waterproof bag cover),
  (30% <= max rain < 50%,  Compact umbrella),
  (min temp <= 15 C,       Jacket, Thermal wear, Woollen socks),
  (min temp <= 5 C,        Gloves, Woollen cap),
  (max temp >= 32 C,       Sunscreen, Cap or hat, Sunglasses, Water bottle),
  (max - min >= 12 C,      Layered clothing),
]
```
The rules live in `trips/packing.py` (pure Python, easy to test). Regenerating deletes only unpacked auto-added items, then adds missing ones, so nothing the user added or packed is lost.

## Setup

```bash
# 1. Virtual environment
python -m venv venv
venv\Scripts\activate            # Windows   (Linux/Mac: source venv/bin/activate)

# 2. Install
python -m pip install -r requirements.txt

# 3. Create the MySQL database (MySQL Workbench or the mysql shell)
#    CREATE DATABASE tripcast CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

# 4. Configure environment
copy .env.example .env           # Linux/Mac: cp .env.example .env
# edit .env and set DB_PASSWORD and SECRET_KEY

# 5. Create tables and an admin user
python manage.py makemigrations trips
python manage.py migrate
python manage.py createsuperuser

# 6. Run
python manage.py runserver
```
Open http://127.0.0.1:8000/

## Tests
```bash
python manage.py test
```
- `trips/test_logic.py`: packing rules, forecast window, response parsing. External APIs are mocked, no network or database needed.
- `trips/tests.py`: views and flows (login required, ownership, caching, regenerate keeps user items, share page).

The database tests need a MySQL user that can create a test database (root can).

## Project structure
```
tripcast/
  manage.py  requirements.txt  setup.sql  .env.example
  config/            settings, urls
  trips/             models, views, forms, urls, tests
    services.py      Open-Meteo API calls and parsing
    packing.py       packing rule engine
  templates/         base, registration/, trips/
```

## Resume line
**TripCast** | Django, MySQL, Open-Meteo APIs, Leaflet, Chart.js
Trip planner that integrates the Open-Meteo geocoding and forecast REST APIs, caches forecasts in MySQL, generates rule-based weather-aware packing lists, and includes an interactive map, AJAX checklist, expense chart and shareable read-only links.

## Troubleshooting
| Problem | Fix |
|---|---|
| `Access denied for user 'root'` | `DB_PASSWORD` in `.env` does not match your MySQL password |
| `Unknown database 'tripcast'` | Create the database (step 3) |
| `Can't connect to MySQL server` | Start the MySQL80 service in Windows Services |
| Map is blank | Check your internet connection (Leaflet and map tiles load from a CDN) |
| "weather service is not reachable" | No internet or Open-Meteo is down; saved forecasts still show |
