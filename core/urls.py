from django.contrib import admin
from django.urls import path
from . import views

urlpatterns = [
    path('', views.feed, name='feed'),          # ← Feed is now the homepage
    path('ai/', views.index, name='ai'),        # ← AI moved to /ai/
    path('create/', views.create_post, name='create_post'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register_view, name='register'),
    path('profile/', views.profile_view, name='profile'),
    path('answer/', views.answer, name='answer'),
    
    # New routes
    path('like/<int:post_id>/', views.like_post, name='like_post'),
    path('comment/<int:post_id>/', views.add_comment, name='add_comment'),
    path('delete-comment/<int:comment_id>/', views.delete_comment, name='delete_comment'),
]