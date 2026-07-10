from django.urls import path
from .views import ExchangeListView, ExchangeDetailView

urlpatterns = [
    path('<str:exchange_id>/', ExchangeDetailView.as_view(), name='exchange-detail'),
    path('', ExchangeListView.as_view(), name='exchange-list'),
]
