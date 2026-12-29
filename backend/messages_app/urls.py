from django.urls import path
from .views import ConversationListView, MessageListView, MessageDetailView

urlpatterns = [
    path('<str:conversation_id>/messages/<str:msg_id>/', MessageDetailView.as_view(), name='message-detail'),
    path('<str:conversation_id>/messages/', MessageListView.as_view(), name='message-list'),
    path('', ConversationListView.as_view(), name='conversation-list'),
]
