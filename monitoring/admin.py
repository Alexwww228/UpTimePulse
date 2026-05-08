from django.contrib import admin

from .models import InfrastructureAsset, MonitoringLog, Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)


@admin.register(InfrastructureAsset)
class InfrastructureAssetAdmin(admin.ModelAdmin):
    list_display = ("name", "url", "status", "is_active", "check_interval_seconds", "owner", "last_checked_at")
    list_filter = ("status", "is_active")
    search_fields = ("name", "url", "owner__username")


@admin.register(MonitoringLog)
class MonitoringLogAdmin(admin.ModelAdmin):
    list_display = ("asset", "result", "response_code", "response_time_ms", "timestamp")
    list_filter = ("result", "timestamp")
    search_fields = ("asset__name", "asset__url")
