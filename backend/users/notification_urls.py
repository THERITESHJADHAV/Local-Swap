from django.urls import path
from .notifications import NotificationListView, NotificationReadView, NotificationReadAllView

urlpatterns = [
    path('read-all/', NotificationReadAllView.as_view(), name='notifications-read-all'),
    path('<str:notification_id>/read/', NotificationReadView.as_view(), name='notification-read'),
    path('', NotificationListView.as_view(), name='notification-list'),
]
