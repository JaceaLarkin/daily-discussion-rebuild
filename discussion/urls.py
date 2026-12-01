from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.microsoft_login, name='microsoft_login'),
    path('auth/callback/', views.microsoft_callback, name='microsoft_callback'),
    path('logout/', views.user_logout, name='logout'),
    path('classes/create/', views.create_class, name='create_class'),
    path('classes/join/', views.join_class, name='join_class'),
    path('classes/<int:classroom_id>/', views.manage_class, name='manage_class'),
    path('discussions/create/', views.create_discussion, name='create_discussion'),
]
