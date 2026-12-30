from django.urls import path
from .views import (
    SkillLoopListView,
    LoopStatsView,
    SkillLoopProfileView,
    TeachSkillsView,
    LearnSkillsView,
    AvailabilityView,
    ProfileStatusView,
)

urlpatterns = [
    path('profile/teach-skills/', TeachSkillsView.as_view(), name='skillloop-teach-skills'),
    path('profile/learn-skills/', LearnSkillsView.as_view(), name='skillloop-learn-skills'),
    path('profile/availability/', AvailabilityView.as_view(), name='skillloop-availability'),
    path('profile/status/', ProfileStatusView.as_view(), name='skillloop-profile-status'),
    path('profile/', SkillLoopProfileView.as_view(), name='skillloop-profile'),
    path('stats/', LoopStatsView.as_view(), name='loop-stats'),
    path('', SkillLoopListView.as_view(), name='skillloop-list'),
]
