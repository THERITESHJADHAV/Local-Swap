from django.urls import path
from .views import SkillLoopListView, LoopStatsView

urlpatterns = [
    path('stats/', LoopStatsView.as_view(), name='loop-stats'),
    path('', SkillLoopListView.as_view(), name='skillloop-list'),
]
