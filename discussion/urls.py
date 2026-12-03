from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.microsoft_login, name='microsoft_login'),
    path('auth/callback/', views.microsoft_callback, name='microsoft_callback'),
    path('logout/', views.user_logout, name='logout'),
    path('classes/create/', views.create_class, name='create_class'),
    path('classes/join/', views.join_class, name='join_class'),
    path('classes/<int:classroom_id>/delete/', views.delete_class, name='delete_class'),
    path('classes/<int:classroom_id>/', views.manage_class, name='manage_class'),
    path('discussions/create/', views.create_discussion, name='create_discussion'),
    path('discussions/<int:discussion_id>/delete/', views.delete_draft_discussion, name='delete_draft_discussion'),
    path('discussions/<int:discussion_id>/edit/', views.edit_discussion, name='edit_discussion'),
    path('discussions/<int:discussion_id>/duplicate/', views.duplicate_discussion, name='duplicate_discussion'),
    path('discussions/<int:discussion_id>/status/', views.set_discussion_status, name='set_discussion_status'),
    path('discussions/<int:discussion_id>/edit/', views.edit_discussion, name='edit_discussion'),
    path('discussions/<int:discussion_id>/duplicate/', views.duplicate_discussion, name='duplicate_discussion'),
    path('discussions/<int:discussion_id>/status/', views.set_discussion_status, name='set_discussion_status'),
    path('discussions/assignment/<int:assignment_id>/', views.student_discussion, name='student_discussion'),
    path('discussions/assignment/<int:assignment_id>/posts/<int:post_id>/edit/', views.edit_post, name='edit_post'),
    path('discussions/assignment/<int:assignment_id>/posts/<int:post_id>/history/', views.post_history, name='post_history'),
    path('discussions/assignment/<int:assignment_id>/posts/<int:parent_post_id>/reply/', views.reply_to_post, name='reply_to_post'),
    path('teacher/assignments/<int:assignment_id>/', views.teacher_discussion, name='teacher_discussion'),
    path('teacher/assignments/<int:assignment_id>/posts/<int:post_id>/history/', views.teacher_post_history, name='teacher_post_history'),
    path('teacher/assignments/<int:assignment_id>/posts/<int:post_id>/moderate/', views.moderate_post, name='moderate_post'),
    path('teacher/assignments/<int:assignment_id>/participation.csv', views.participation_csv, name='participation_csv'),
]
