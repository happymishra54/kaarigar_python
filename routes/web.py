from django.contrib.auth import views as auth_views
from django.urls import path

from app import views


urlpatterns = [
    path(
        "private/worker-documents/<int:profile_id>/",
        views.private_worker_document,
        name="private_worker_document",
    ),
    path("", views.home, name="home"),
    path("login/", views.login_view, name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("register/", views.register, name="register"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("services/<slug:slug>/", views.service_detail, name="service_detail"),
    path("services/<int:service_id>/book/", views.create_booking, name="create_booking"),
    path("worker/profile/edit/", views.edit_worker_profile, name="edit_worker_profile"),
    path("worker/services/", views.manage_services, name="manage_services"),
    path("worker/services/create/", views.create_service, name="create_service"),
    path("worker/services/<int:service_id>/edit/", views.edit_service, name="edit_service"),
    path("worker/services/<int:service_id>/delete/", views.delete_service, name="delete_service"),
    path("workers/<int:worker_id>/", views.worker_detail, name="worker_detail"),
    path("workers/<int:worker_id>/favorite/", views.toggle_favorite, name="toggle_favorite"),
    path("bookings/<int:booking_id>/cancel/", views.cancel_booking, name="cancel_booking"),
    path("bookings/<int:booking_id>/review/", views.create_review, name="create_review"),
    path(
        "bookings/<int:booking_id>/status/",
        views.update_booking_status,
        name="update_booking_status",
    ),
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(template_name="auth/password_reset.html"),
        name="password_reset",
    ),
]
