"""Pure-Python tests (no database, no network). External APIs are mocked."""
import datetime as dt
import unittest
from unittest.mock import MagicMock, patch

import requests

from trips import packing, services

TODAY = dt.date(2026, 12, 8)


def names(items):
    return [n for n, _ in items]


class PackingRuleTests(unittest.TestCase):
    def test_base_items_always_present(self):
        items = names(packing.generate_items([]))
        self.assertIn('Phone charger', items)
        self.assertNotIn('Umbrella', items)

    def test_rain_adds_umbrella_and_raincoat(self):
        items = names(packing.generate_items([{'temp_max': 28, 'temp_min': 22, 'rain_percent': 80}]))
        self.assertIn('Umbrella', items)
        self.assertIn('Raincoat', items)
        self.assertNotIn('Compact umbrella', items)

    def test_light_rain_adds_compact_umbrella_only(self):
        items = names(packing.generate_items([{'temp_max': 28, 'temp_min': 22, 'rain_percent': 35}]))
        self.assertIn('Compact umbrella', items)
        self.assertNotIn('Raincoat', items)

    def test_cold_adds_jacket_and_very_cold_adds_gloves(self):
        cold = names(packing.generate_items([{'temp_max': 18, 'temp_min': 12, 'rain_percent': 0}]))
        self.assertIn('Jacket', cold)
        self.assertNotIn('Gloves', cold)
        freezing = names(packing.generate_items([{'temp_max': 8, 'temp_min': 2, 'rain_percent': 0}]))
        self.assertIn('Gloves', freezing)

    def test_hot_adds_sun_protection(self):
        items = names(packing.generate_items([{'temp_max': 36, 'temp_min': 27, 'rain_percent': 5}]))
        self.assertIn('Sunscreen', items)
        self.assertIn('Water bottle', items)

    def test_temperature_swing_adds_layers(self):
        items = names(packing.generate_items([{'temp_max': 30, 'temp_min': 14, 'rain_percent': 0}]))
        self.assertIn('Layered clothing', items)

    def test_no_duplicates(self):
        days = [{'temp_max': 36, 'temp_min': 2, 'rain_percent': 90}]
        lowered = [n.lower() for n in names(packing.generate_items(days))]
        self.assertEqual(len(lowered), len(set(lowered)))


class ForecastWindowTests(unittest.TestCase):
    def test_clips_to_window(self):
        start, end = services.forecast_window(TODAY - dt.timedelta(days=2), TODAY + dt.timedelta(days=30), TODAY)
        self.assertEqual(start, TODAY)
        self.assertEqual(end, TODAY + dt.timedelta(days=services.MAX_FORECAST_DAYS))

    def test_too_far_ahead(self):
        with self.assertRaises(services.ForecastUnavailable):
            services.forecast_window(TODAY + dt.timedelta(days=40), TODAY + dt.timedelta(days=45), TODAY)

    def test_past_trip(self):
        with self.assertRaises(services.ForecastUnavailable):
            services.forecast_window(TODAY - dt.timedelta(days=9), TODAY - dt.timedelta(days=5), TODAY)


class ParseTests(unittest.TestCase):
    def test_parse_daily(self):
        data = {'daily': {'time': ['2026-12-09', '2026-12-10'],
                          'temperature_2m_max': [30.2, 31.0],
                          'temperature_2m_min': [22.0, None],
                          'precipitation_probability_max': [40, None]}}
        days = services.parse_daily(data)
        self.assertEqual(len(days), 1)  # the day with a missing minimum is skipped
        self.assertEqual(days[0]['date'], dt.date(2026, 12, 9))
        self.assertEqual(days[0]['rain_percent'], 40)

    def test_missing_rain_defaults_to_zero(self):
        data = {'daily': {'time': ['2026-12-09'], 'temperature_2m_max': [30], 'temperature_2m_min': [20],
                          'precipitation_probability_max': [None]}}
        self.assertEqual(services.parse_daily(data)[0]['rain_percent'], 0)


def fake_response(payload):
    response = MagicMock()
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


class ServiceCallTests(unittest.TestCase):
    @patch('trips.services.requests.get')
    def test_search_places(self, get):
        get.return_value = fake_response({'results': [
            {'name': 'Goa', 'country': 'India', 'admin1': 'Goa', 'latitude': 15.3, 'longitude': 74.1},
            {'name': 'Broken', 'country': 'X'},  # no coordinates -> skipped
        ]})
        results = services.search_places('Goa')
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['name'], 'Goa')

    @patch('trips.services.requests.get')
    def test_search_places_short_query_makes_no_request(self, get):
        self.assertEqual(services.search_places('g'), [])
        get.assert_not_called()

    @patch('trips.services.requests.get')
    def test_search_places_no_results_key(self, get):
        get.return_value = fake_response({})
        self.assertEqual(services.search_places('zzzzzz'), [])

    @patch('trips.services.requests.get', side_effect=requests.Timeout)
    def test_timeout_becomes_service_error(self, get):
        with self.assertRaises(services.ServiceError):
            services.search_places('Goa')

    @patch('trips.services.requests.get')
    def test_fetch_forecast(self, get):
        get.return_value = fake_response({'daily': {
            'time': ['2026-12-09'], 'temperature_2m_max': [30], 'temperature_2m_min': [21],
            'precipitation_probability_max': [10]}})
        days = services.fetch_forecast(15.3, 74.1, TODAY + dt.timedelta(days=1), TODAY + dt.timedelta(days=1), today=TODAY)
        self.assertEqual(len(days), 1)
        params = get.call_args.kwargs['params']
        self.assertEqual(params['start_date'], '2026-12-09')

    @patch('trips.services.requests.get')
    def test_far_future_does_not_call_api(self, get):
        with self.assertRaises(services.ForecastUnavailable):
            services.fetch_forecast(15.3, 74.1, TODAY + dt.timedelta(days=50), TODAY + dt.timedelta(days=52), today=TODAY)
        get.assert_not_called()


if __name__ == '__main__':
    unittest.main()
