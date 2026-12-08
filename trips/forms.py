from django import forms

from .models import Expense, Trip
from .services import ServiceError, search_places


class TripForm(forms.ModelForm):
    class Meta:
        model = Trip
        fields = ['name', 'destination', 'country', 'latitude', 'longitude',
                  'start_date', 'end_date', 'travellers']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Goa weekend'}),
            'destination': forms.TextInput(attrs={'class': 'form-control', 'id': 'id_destination',
                                                  'placeholder': 'Start typing a city...', 'autocomplete': 'off'}),
            'country': forms.HiddenInput(attrs={'id': 'id_country'}),
            'latitude': forms.HiddenInput(attrs={'id': 'id_latitude'}),
            'longitude': forms.HiddenInput(attrs={'id': 'id_longitude'}),
            'start_date': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'travellers': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 50}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Filled by the autocomplete; if the user typed a city without picking one, we look it up in clean().
        for field in ('latitude', 'longitude', 'country'):
            self.fields[field].required = False

    def clean_travellers(self):
        value = self.cleaned_data['travellers']
        if value < 1 or value > 50:
            raise forms.ValidationError('Travellers must be between 1 and 50.')
        return value

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get('start_date'), cleaned.get('end_date')
        if start and end:
            if end < start:
                self.add_error('end_date', 'End date cannot be before the start date.')
            elif (end - start).days > 60:
                self.add_error('end_date', 'Trips longer than 60 days are not supported.')

        destination = cleaned.get('destination')
        if destination and (cleaned.get('latitude') is None or cleaned.get('longitude') is None):
            try:
                results = search_places(destination, count=1)
            except ServiceError as exc:
                raise forms.ValidationError(str(exc))
            if not results:
                self.add_error('destination', 'City not found. Try another spelling.')
            else:
                cleaned['latitude'] = results[0]['latitude']
                cleaned['longitude'] = results[0]['longitude']
                cleaned['country'] = results[0]['country']
        return cleaned


class PlaceForm(forms.Form):
    name = forms.CharField(max_length=120)
    latitude = forms.FloatField(min_value=-90, max_value=90)
    longitude = forms.FloatField(min_value=-180, max_value=180)


class PackingItemForm(forms.Form):
    name = forms.CharField(max_length=100)
    category = forms.CharField(max_length=40, required=False)


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ['category', 'description', 'amount']
        widgets = {'category': forms.Select(attrs={'class': 'form-select form-select-sm'})}

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount <= 0:
            raise forms.ValidationError('Amount must be greater than zero.')
        return amount
