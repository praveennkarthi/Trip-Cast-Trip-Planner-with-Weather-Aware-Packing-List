from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path('', views.trip_list, name='trip_list'),
    path('trips/new/', views.trip_create, name='trip_create'),
    path('trips/<int:pk>/', views.trip_detail, name='trip_detail'),
    path('trips/<int:pk>/delete/', views.trip_delete, name='trip_delete'),
    path('trips/<int:pk>/refresh/', views.forecast_refresh, name='forecast_refresh'),

    path('trips/<int:pk>/packing/generate/', views.packing_generate, name='packing_generate'),
    path('trips/<int:pk>/packing/add/', views.packing_add, name='packing_add'),
    path('trips/<int:pk>/packing/<int:item_pk>/toggle/', views.packing_toggle, name='packing_toggle'),
    path('trips/<int:pk>/packing/<int:item_pk>/delete/', views.packing_delete, name='packing_delete'),

    path('trips/<int:pk>/places/add/', views.place_add, name='place_add'),
    path('trips/<int:pk>/places/<int:place_pk>/delete/', views.place_delete, name='place_delete'),

    path('trips/<int:pk>/expenses/add/', views.expense_add, name='expense_add'),
    path('trips/<int:pk>/expenses/<int:expense_pk>/delete/', views.expense_delete, name='expense_delete'),

    path('share/<uuid:token>/', views.trip_share, name='trip_share'),
    path('api/geocode/', views.geocode, name='geocode'),

    path('signup/', views.signup, name='signup'),
    path('login/', auth_views.LoginView.as_view(redirect_authenticated_user=True), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
]
