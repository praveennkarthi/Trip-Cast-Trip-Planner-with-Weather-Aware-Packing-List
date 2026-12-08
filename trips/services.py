"""External API access (Open-Meteo). No Django imports, so it is easy to test."""
import datetime as dt

import requests

GEOCODE_URL = 'https://geocoding-api.open-meteo.com/v1/search'
FORECAST_URL = 'https://api.open-meteo.com/v1/forecast'
TIMEOUT = 8  # seconds
# Open-Meteo forecasts roughly 16 days ahead; stay one day inside that limit.
MAX_FORECAST_DAYS = 15


class ServiceError(Exception):
    """The weather / geocoding service could not be reached or returned bad data."""


class ForecastUnavailable(ServiceError):
    """The requested dates are outside the range a forecast can be given for."""


def _get_json(url, params):
    try:
        response = requests.get(url, params=params, timeout=TIMEOUT)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        raise ServiceError('The weather service is not reachable right now. Please try again later.') from exc
    except ValueError as exc:
        raise ServiceError('The weather service returned an unreadable response.') from exc


def search_places(query, count=5):
    """City name -> list of {name, country, region, latitude, longitude}."""
    query = (query or '').strip()
    if len(query) < 2:
        return []
    data = _get_json(GEOCODE_URL, {'name': query, 'count': count, 'language': 'en', 'format': 'json'})
    places = []
    for item in data.get('results') or []:
        if item.get('latitude') is None or item.get('longitude') is None:
            continue
        places.append({
            'name': item.get('name', ''),
            'country': item.get('country', ''),
            'region': item.get('admin1', ''),
            'latitude': item['latitude'],
            'longitude': item['longitude'],
        })
    return places


def forecast_window(start, end, today=None):
    """Clip the trip dates to the range a forecast exists for, or raise ForecastUnavailable."""
    today = today or dt.date.today()
    last_day = today + dt.timedelta(days=MAX_FORECAST_DAYS)
    window_start = max(start, today)
    window_end = min(end, last_day)
    if window_start > window_end:
        if start > last_day:
            raise ForecastUnavailable(
                f'Forecast is only available up to {MAX_FORECAST_DAYS} days ahead. '
                'Open this trip again closer to the travel date.')
        raise ForecastUnavailable('This trip is in the past, so no forecast is available.')
    return window_start, window_end


def parse_daily(data):
    """Open-Meteo 'daily' block -> list of dicts."""
    daily = data.get('daily') or {}
    times = daily.get('time') or []
    highs = daily.get('temperature_2m_max') or []
    lows = daily.get('temperature_2m_min') or []
    rains = daily.get('precipitation_probability_max') or []
    days = []
    for i, day in enumerate(times):
        high = highs[i] if i < len(highs) else None
        low = lows[i] if i < len(lows) else None
        rain = rains[i] if i < len(rains) else None
        if high is None or low is None:
            continue
        days.append({
            'date': dt.date.fromisoformat(day),
            'temp_max': float(high),
            'temp_min': float(low),
            'rain_percent': int(rain) if rain is not None else 0,
        })
    return days


def fetch_forecast(latitude, longitude, start, end, today=None):
    window_start, window_end = forecast_window(start, end, today)
    data = _get_json(FORECAST_URL, {
        'latitude': latitude,
        'longitude': longitude,
        'daily': 'temperature_2m_max,temperature_2m_min,precipitation_probability_max',
        'start_date': window_start.isoformat(),
        'end_date': window_end.isoformat(),
        'timezone': 'auto',
    })
    days = parse_daily(data)
    if not days:
        raise ServiceError('The weather service returned no forecast for these dates.')
    return days
