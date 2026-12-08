import datetime as dt
import uuid

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

FORECAST_TTL = dt.timedelta(hours=3)


class Trip(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='trips')
    name = models.CharField(max_length=120)
    destination = models.CharField(max_length=150)
    country = models.CharField(max_length=80, blank=True)
    latitude = models.FloatField()
    longitude = models.FloatField()
    start_date = models.DateField()
    end_date = models.DateField()
    travellers = models.PositiveIntegerField(default=1)
    share_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    forecast_fetched_at = models.DateTimeField(null=True, blank=True)
    packing_generated = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['start_date']

    def __str__(self):
        return f'{self.name} ({self.destination})'

    @property
    def days(self):
        return (self.end_date - self.start_date).days + 1

    @property
    def forecast_is_stale(self):
        if self.forecast_fetched_at is None:
            return True
        return timezone.now() - self.forecast_fetched_at > FORECAST_TTL


class ForecastDay(models.Model):
    """Cached forecast (one row per trip day)."""
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='forecast_days')
    date = models.DateField()
    temp_max = models.FloatField()
    temp_min = models.FloatField()
    rain_percent = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['date']
        unique_together = ('trip', 'date')

    @property
    def rain_class(self):
        if self.rain_percent >= 50:
            return 'primary'
        if self.rain_percent >= 30:
            return 'info'
        return 'secondary'


class PackingItem(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='packing_items')
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=40, default='Other')
    is_packed = models.BooleanField(default=False)
    auto_added = models.BooleanField(default=False)  # True = generated from rules

    class Meta:
        ordering = ['category', 'name']

    def __str__(self):
        return self.name


class Place(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='places')
    name = models.CharField(max_length=120)
    latitude = models.FloatField()
    longitude = models.FloatField()
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['position', 'id']

    def __str__(self):
        return self.name


class Expense(models.Model):
    CATEGORIES = [(c, c) for c in ('Travel', 'Stay', 'Food', 'Activities', 'Shopping', 'Other')]

    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='expenses')
    category = models.CharField(max_length=20, choices=CATEGORIES, default='Other')
    description = models.CharField(max_length=120, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.category}: {self.amount}'
