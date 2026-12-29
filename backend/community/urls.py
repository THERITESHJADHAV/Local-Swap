"""Community URL Configuration"""
from django.urls import path
from .views import (
    CommunityPostListView,
    CommunityPostDetailView,
    CommunityPostLikeView,
    CommunityCommentListView,
    CommunityCommentDetailView,
    CommunityEventListView,
    CommunityEventRsvpView,
    TopContributorsView,
    ImageUploadView,
)

urlpatterns = [
    path('posts/', CommunityPostListView.as_view()),
    path('posts/<str:post_id>/', CommunityPostDetailView.as_view()),
    path('posts/<str:post_id>/like/', CommunityPostLikeView.as_view()),
    path('posts/<str:post_id>/comments/', CommunityCommentListView.as_view()),
    path('comments/<str:comment_id>/', CommunityCommentDetailView.as_view()),
    path('events/', CommunityEventListView.as_view()),
    path('events/<str:event_id>/rsvp/', CommunityEventRsvpView.as_view()),
    path('contributors/', TopContributorsView.as_view()),
    path('upload/', ImageUploadView.as_view()),
]
