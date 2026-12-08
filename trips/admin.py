from django.contrib import admin

from .models import Expense, ForecastDay, PackingItem, Place, Trip


class PackingItemInline(admin.TabularInline):
    model = PackingItem
    extra = 0


class ForecastDayInline(admin.TabularInline):
    model = ForecastDay
    extra = 0


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ('name', 'destination', 'user', 'start_date', 'end_date')
    list_filter = ('start_date',)
    search_fields = ('name', 'destination')
    inlines = [ForecastDayInline, PackingItemInline]


admin.site.register(Place)
admin.site.register(Expense)
