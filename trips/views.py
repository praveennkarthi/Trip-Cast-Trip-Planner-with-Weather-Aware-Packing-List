from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from django.db.models import Count, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .forms import ExpenseForm, PackingItemForm, PlaceForm, TripForm
from .models import ForecastDay, PackingItem, Place, Trip
from .packing import generate_items
from .services import ForecastUnavailable, ServiceError, fetch_forecast, search_places


# ---------- helpers ----------

def _own_trip(request, pk):
    return get_object_or_404(Trip, pk=pk, user=request.user)


def ensure_forecast(request, trip, force=False):
    """Refresh the cached forecast when it is older than 3 hours (or forced)."""
    if not force and not trip.forecast_is_stale and trip.forecast_days.exists():
        return
    try:
        days = fetch_forecast(trip.latitude, trip.longitude, trip.start_date, trip.end_date)
    except ForecastUnavailable as exc:
        messages.info(request, str(exc))
        return
    except ServiceError as exc:
        messages.warning(request, str(exc) + (' Showing the last saved forecast.' if trip.forecast_days.exists() else ''))
        return
    with transaction.atomic():
        trip.forecast_days.all().delete()
        ForecastDay.objects.bulk_create([ForecastDay(trip=trip, **d) for d in days])
        trip.forecast_fetched_at = timezone.now()
        trip.save(update_fields=['forecast_fetched_at'])


def build_packing(trip):
    """Add rule-based items. User-added and already-packed items are never touched."""
    days = list(trip.forecast_days.values('temp_max', 'temp_min', 'rain_percent'))
    wanted = generate_items(days)
    with transaction.atomic():
        trip.packing_items.filter(auto_added=True, is_packed=False).delete()
        existing = {n.lower() for n in trip.packing_items.values_list('name', flat=True)}
        PackingItem.objects.bulk_create([
            PackingItem(trip=trip, name=name, category=category, auto_added=True)
            for name, category in wanted if name.lower() not in existing
        ])
        if not trip.packing_generated:
            trip.packing_generated = True
            trip.save(update_fields=['packing_generated'])


def _packing_groups(trip):
    groups = {}
    for item in trip.packing_items.all():
        groups.setdefault(item.category, []).append(item)
    return list(groups.items())


def _packing_progress(trip):
    total = trip.packing_items.count()
    done = trip.packing_items.filter(is_packed=True).count()
    return done, total


def _expense_summary(trip):
    rows = trip.expenses.values('category').annotate(total=Sum('amount')).order_by('-total')
    labels = [r['category'] for r in rows]
    data = [float(r['total']) for r in rows]
    return labels, data, sum(data)


# ---------- auth ----------

def signup(request):
    if request.user.is_authenticated:
        return redirect('trip_list')
    form = UserCreationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Account created. Plan your first trip!')
        return redirect('trip_create')
    return render(request, 'registration/signup.html', {'form': form})


# ---------- trips ----------

@login_required
def trip_list(request):
    trips = Trip.objects.filter(user=request.user).annotate(item_count=Count('packing_items'))
    return render(request, 'trips/list.html', {'trips': trips})


@login_required
def trip_create(request):
    form = TripForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        trip = form.save(commit=False)
        trip.user = request.user
        trip.save()
        messages.success(request, 'Trip created.')
        return redirect('trip_detail', pk=trip.pk)
    return render(request, 'trips/create.html', {'form': form})


@login_required
def trip_detail(request, pk):
    trip = _own_trip(request, pk)
    ensure_forecast(request, trip)
    if not trip.packing_generated:
        build_packing(trip)
    done, total = _packing_progress(trip)
    labels, data, expense_total = _expense_summary(trip)
    return render(request, 'trips/detail.html', {
        'trip': trip,
        'forecast': trip.forecast_days.all(),
        'packing_groups': _packing_groups(trip),
        'packed': done,
        'total_items': total,
        'percent': round(done / total * 100) if total else 0,
        'places': trip.places.all(),
        'expenses': trip.expenses.all()[:20],
        'expense_form': ExpenseForm(),
        'expense_labels': labels,
        'expense_data': data,
        'expense_total': expense_total,
        'map_places': [{'name': p.name, 'lat': p.latitude, 'lon': p.longitude} for p in trip.places.all()],
    })


@login_required
@require_POST
def trip_delete(request, pk):
    _own_trip(request, pk).delete()
    messages.info(request, 'Trip deleted.')
    return redirect('trip_list')


@login_required
@require_POST
def forecast_refresh(request, pk):
    trip = _own_trip(request, pk)
    ensure_forecast(request, trip, force=True)
    return redirect('trip_detail', pk=pk)


def trip_share(request, token):
    """Public read-only page (no login)."""
    trip = get_object_or_404(Trip, share_token=token)
    done, total = _packing_progress(trip)
    return render(request, 'trips/share.html', {
        'trip': trip,
        'forecast': trip.forecast_days.all(),
        'packing_groups': _packing_groups(trip),
        'places': trip.places.all(),
        'packed': done,
        'total_items': total,
        'map_places': [{'name': p.name, 'lat': p.latitude, 'lon': p.longitude} for p in trip.places.all()],
    })


# ---------- packing list ----------

@login_required
@require_POST
def packing_generate(request, pk):
    trip = _own_trip(request, pk)
    build_packing(trip)
    messages.success(request, 'Packing list updated from the latest forecast. Your own items were kept.')
    return redirect('trip_detail', pk=pk)


@login_required
@require_POST
def packing_add(request, pk):
    trip = _own_trip(request, pk)
    form = PackingItemForm(request.POST)
    if form.is_valid():
        name = form.cleaned_data['name'].strip()
        if trip.packing_items.filter(name__iexact=name).exists():
            messages.info(request, f'"{name}" is already on your list.')
        else:
            PackingItem.objects.create(trip=trip, name=name,
                                       category=form.cleaned_data['category'].strip() or 'Other')
    else:
        messages.error(request, 'Enter an item name.')
    return redirect('trip_detail', pk=pk)


@login_required
@require_POST
def packing_toggle(request, pk, item_pk):
    trip = _own_trip(request, pk)
    item = get_object_or_404(PackingItem, pk=item_pk, trip=trip)
    item.is_packed = not item.is_packed
    item.save(update_fields=['is_packed'])
    done, total = _packing_progress(trip)
    return JsonResponse({'packed': item.is_packed, 'done': done, 'total': total,
                         'percent': round(done / total * 100) if total else 0})


@login_required
@require_POST
def packing_delete(request, pk, item_pk):
    trip = _own_trip(request, pk)
    get_object_or_404(PackingItem, pk=item_pk, trip=trip).delete()
    return redirect('trip_detail', pk=pk)


# ---------- places ----------

@login_required
@require_POST
def place_add(request, pk):
    trip = _own_trip(request, pk)
    form = PlaceForm(request.POST)
    if form.is_valid():
        position = trip.places.count()
        Place.objects.create(trip=trip, position=position, **form.cleaned_data)
        messages.success(request, 'Place added to the map.')
    else:
        messages.error(request, 'Click the map to pick a spot and enter a name.')
    return redirect('trip_detail', pk=pk)


@login_required
@require_POST
def place_delete(request, pk, place_pk):
    trip = _own_trip(request, pk)
    get_object_or_404(Place, pk=place_pk, trip=trip).delete()
    return redirect('trip_detail', pk=pk)


# ---------- expenses ----------

@login_required
@require_POST
def expense_add(request, pk):
    trip = _own_trip(request, pk)
    form = ExpenseForm(request.POST)
    if form.is_valid():
        expense = form.save(commit=False)
        expense.trip = trip
        expense.save()
    else:
        messages.error(request, 'Enter a valid amount greater than zero.')
    return redirect('trip_detail', pk=pk)


@login_required
@require_POST
def expense_delete(request, pk, expense_pk):
    trip = _own_trip(request, pk)
    get_object_or_404(trip.expenses, pk=expense_pk).delete()
    return redirect('trip_detail', pk=pk)


# ---------- API for the destination autocomplete ----------

@login_required
@require_GET
def geocode(request):
    try:
        results = search_places(request.GET.get('q', ''))
    except ServiceError as exc:
        return JsonResponse({'error': str(exc), 'results': []}, status=502)
    return JsonResponse({'results': results})
