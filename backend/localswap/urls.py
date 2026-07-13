"""LocalSwap URL Configuration"""
from django.urls import path, include

urlpatterns = [
    path('api/users/', include('users.urls')),
    path('api/categories/', include('users.category_urls')),
    path('api/exchanges/', include('exchanges.urls')),
    path('api/conversations/', include('messages_app.urls')),
    path('api/skillloops/', include('skillloops.urls')),
    path('api/community/', include('community.urls')),
]
