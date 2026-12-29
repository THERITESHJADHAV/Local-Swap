"""LocalSwap URL Configuration"""
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('api/auth/', include('users.auth_urls')),
    path('api/users/', include('users.urls')),
    path('api/notifications/', include('users.notification_urls')),
    path('api/categories/', include('users.category_urls')),
    path('api/exchanges/', include('exchanges.urls')),
    path('api/conversations/', include('messages_app.urls')),
    path('api/skillloops/', include('skillloops.urls')),
    path('api/community/', include('community.urls')),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
