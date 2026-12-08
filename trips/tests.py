import datetime as dt
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import ForecastDay, PackingItem, Trip

TODAY = dt.date.today()
FAKE_FORECAST = [
    {'date': TODAY + dt.timedelta(days=1), 'temp_max': 28.0, 'temp_min': 22.0, 'rain_percent': 80},
    {'date': TODAY + dt.timedelta(days=2), 'temp_max': 29.0, 'temp_min': 23.0, 'rain_percent': 60},
]


class TripFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('praveen', password='pass12345!')
        self.other = User.objects.create_user('someone', password='pass12345!')
        self.client.login(username='praveen', password='pass12345!')

    def make_trip(self, user=None):
        return Trip.objects.create(
            user=user or self.user, name='Goa', destination='Goa', country='India',
            latitude=15.3, longitude=74.1,
            start_date=TODAY + dt.timedelta(days=1), end_date=TODAY + dt.timedelta(days=2))

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('trip_list')).status_code, 302)

    def test_create_trip(self):
        response = self.client.post(reverse('trip_create'), {
            'name': 'Goa', 'destination': 'Goa', 'country': 'India', 'latitude': '15.3', 'longitude': '74.1',
            'start_date': (TODAY + dt.timedelta(days=1)).isoformat(),
            'end_date': (TODAY + dt.timedelta(days=2)).isoformat(), 'travellers': '2'})
        trip = Trip.objects.get()
        self.assertRedirects(response, reverse('trip_detail', args=[trip.pk]))
        self.assertEqual(trip.user, self.user)

    def test_end_before_start_is_rejected(self):
        response = self.client.post(reverse('trip_create'), {
            'name': 'Bad', 'destination': 'Goa', 'latitude': '15.3', 'longitude': '74.1',
            'start_date': (TODAY + dt.timedelta(days=5)).isoformat(),
            'end_date': (TODAY + dt.timedelta(days=2)).isoformat(), 'travellers': '1'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Trip.objects.count(), 0)

    @patch('trips.views.fetch_forecast', return_value=FAKE_FORECAST)
    def test_detail_builds_forecast_and_packing_list(self, mock_fetch):
        trip = self.make_trip()
        response = self.client.get(reverse('trip_detail', args=[trip.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ForecastDay.objects.filter(trip=trip).count(), 2)
        self.assertTrue(PackingItem.objects.filter(trip=trip, name='Umbrella').exists())

    @patch('trips.views.fetch_forecast', return_value=FAKE_FORECAST)
    def test_forecast_is_cached(self, mock_fetch):
        trip = self.make_trip()
        self.client.get(reverse('trip_detail', args=[trip.pk]))
        self.client.get(reverse('trip_detail', args=[trip.pk]))
        self.assertEqual(mock_fetch.call_count, 1)  # second view uses the MySQL cache

    @patch('trips.views.fetch_forecast', return_value=FAKE_FORECAST)
    def test_stale_forecast_is_refreshed(self, mock_fetch):
        trip = self.make_trip()
        self.client.get(reverse('trip_detail', args=[trip.pk]))
        Trip.objects.filter(pk=trip.pk).update(forecast_fetched_at=timezone.now() - dt.timedelta(hours=4))
        self.client.get(reverse('trip_detail', args=[trip.pk]))
        self.assertEqual(mock_fetch.call_count, 2)

    @patch('trips.views.fetch_forecast', return_value=FAKE_FORECAST)
    def test_regenerate_keeps_user_items(self, mock_fetch):
        trip = self.make_trip()
        self.client.get(reverse('trip_detail', args=[trip.pk]))
        PackingItem.objects.create(trip=trip, name='Camera', category='Electronics')
        self.client.post(reverse('packing_generate', args=[trip.pk]))
        self.assertTrue(trip.packing_items.filter(name='Camera').exists())
        names = [n.lower() for n in trip.packing_items.values_list('name', flat=True)]
        self.assertEqual(len(names), len(set(names)))

    @patch('trips.views.fetch_forecast', return_value=FAKE_FORECAST)
    def test_toggle_item_returns_progress(self, mock_fetch):
        trip = self.make_trip()
        self.client.get(reverse('trip_detail', args=[trip.pk]))
        item = trip.packing_items.first()
        response = self.client.post(reverse('packing_toggle', args=[trip.pk, item.pk]))
        data = response.json()
        self.assertTrue(data['packed'])
        self.assertEqual(data['done'], 1)

    def test_cannot_open_someone_elses_trip(self):
        trip = self.make_trip(user=self.other)
        self.assertEqual(self.client.get(reverse('trip_detail', args=[trip.pk])).status_code, 404)

    def test_share_page_is_public(self):
        trip = self.make_trip()
        self.client.logout()
        response = self.client.get(reverse('trip_share', args=[trip.share_token]))
        self.assertEqual(response.status_code, 200)

    def test_expense_validation(self):
        trip = self.make_trip()
        self.client.post(reverse('expense_add', args=[trip.pk]), {'category': 'Food', 'amount': '-5'})
        self.assertEqual(trip.expenses.count(), 0)
        self.client.post(reverse('expense_add', args=[trip.pk]), {'category': 'Food', 'amount': '250.50'})
        self.assertEqual(trip.expenses.count(), 1)
