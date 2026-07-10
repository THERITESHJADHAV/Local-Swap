from django.urls import path
from .views import ConversationListView, MessageListView

urlpatterns = [
    path('<str:conversation_id>/messages/', MessageListView.as_view(), name='message-list'),
    path('', ConversationListView.as_view(), name='conversation-list'),
]
