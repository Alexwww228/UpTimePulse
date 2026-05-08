from django.urls import path

from .views import (
    asset_create_view,
    asset_delete_view,
    asset_list_view,
    asset_update_view,
    asset_toggle_monitoring_view,
    dashboard_view,
    dashboard_live_view,
    dashboard_group_delete_view,
    dashboard_group_update_view,
    export_logs_csv_view,
    run_scan_view,
    healthcheck_view,
    profile_view,
    register_view,
)

urlpatterns = [
    path("", dashboard_view, name="dashboard"),
    path("dashboard/live/", dashboard_live_view, name="dashboard_live"),
    path("health/", healthcheck_view, name="healthcheck"),
    path("register/", register_view, name="register"),
    path("scan/", run_scan_view, name="run_scan"),
    path("logs.csv", export_logs_csv_view, name="export_logs_csv"),
    path("profile/", profile_view, name="profile"),
    path("profile/groups/<int:pk>/delete/", dashboard_group_delete_view, name="dashboard_group_delete"),
    path("profile/groups/<int:pk>/edit/", dashboard_group_update_view, name="dashboard_group_edit"),
    path("assets/", asset_list_view, name="asset_list"),
    path("assets/create/", asset_create_view, name="asset_create"),
    path("assets/<int:pk>/edit/", asset_update_view, name="asset_update"),
    path("assets/<int:pk>/delete/", asset_delete_view, name="asset_delete"),
    path("assets/<int:pk>/toggle/", asset_toggle_monitoring_view, name="asset_toggle_monitoring"),
]
