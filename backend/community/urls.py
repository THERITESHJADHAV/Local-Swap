"""Community URL Configuration"""
from django.urls import path
from .views import CommunityPostListView, CommunityEventListView, TopContributorsView

urlpatterns = [
    path('posts/', CommunityPostListView.as_view()),
    path('events/', CommunityEventListView.as_view()),
    path('contributors/', TopContributorsView.as_view()),
]
