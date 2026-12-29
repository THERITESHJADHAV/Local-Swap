from django.urls import path
from .views import UserListView, UserDetailView, CurrentUserView, UserBookmarkView

urlpatterns = [
    path('me/', CurrentUserView.as_view(), name='current-user'),
    path('<str:user_id>/bookmark/', UserBookmarkView.as_view(), name='user-bookmark'),
    path('<str:user_id>/', UserDetailView.as_view(), name='user-detail'),
    path('', UserListView.as_view(), name='user-list'),
]
