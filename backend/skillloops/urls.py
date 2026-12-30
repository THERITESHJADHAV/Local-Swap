from django.urls import path
from .views import (
    SkillLoopListView,
    DiscoverTwoPersonLoopsView,
    SkillLoopCandidateDetailView,
    ProposalListView,
    ProposalDetailView,
    ProposalAcceptView,
    ProposalRejectView,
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
    path('discover/', DiscoverTwoPersonLoopsView.as_view(), name='skillloop-discover'),
    path('candidates/<str:loop_id>/', SkillLoopCandidateDetailView.as_view(), name='skillloop-candidate-detail'),
    path('candidates/', SkillLoopListView.as_view(), name='skillloop-candidates'),
    path('proposals/<str:proposal_id>/accept/', ProposalAcceptView.as_view(), name='skillloop-proposal-accept'),
    path('proposals/<str:proposal_id>/reject/', ProposalRejectView.as_view(), name='skillloop-proposal-reject'),
    path('proposals/<str:proposal_id>/', ProposalDetailView.as_view(), name='skillloop-proposal-detail'),
    path('proposals/', ProposalListView.as_view(), name='skillloop-proposals'),
    path('stats/', LoopStatsView.as_view(), name='loop-stats'),
    path('', SkillLoopListView.as_view(), name='skillloop-list'),
]
