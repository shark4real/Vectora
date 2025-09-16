"""
URL configuration for the pdfchat app
"""

from django.urls import path
from . import views

app_name = 'pdfchat'

urlpatterns = [
    path('', views.HomeView.as_view(), name='home'),
    path('upload/', views.PDFUploadView.as_view(), name='upload'),
    path('chat/', views.ChatView.as_view(), name='chat'),
    path('summarize/', views.SummarizeView.as_view(), name='summarize'),
    path('export/', views.ExportChatView.as_view(), name='export'),
    path('cleanup/', views.CleanupView.as_view(), name='cleanup'),
]