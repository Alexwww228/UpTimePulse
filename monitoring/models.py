from django.contrib.auth.models import User
from django.db import models


class Profile(models.Model):
    class Role(models.TextChoices):
        ADMIN = "Admin", "Admin"
        DEVOPS = "DevOps", "DevOps"
        VIEWER = "Viewer", "Viewer"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    avatar = models.ImageField(upload_to="avatars/", blank=True, null=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.VIEWER)
    display_name = models.CharField(max_length=120, blank=True, default="")
    default_period = models.CharField(max_length=10, default="24h")

    def __str__(self) -> str:
        return f"{self.user.username} ({self.role})"


class InfrastructureAsset(models.Model):
    class Status(models.TextChoices):
        UP = "UP", "UP"
        DOWN = "DOWN", "DOWN"
        UNKNOWN = "UNKNOWN", "UNKNOWN"

    name = models.CharField(max_length=255)
    url = models.URLField(unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UNKNOWN)
    is_active = models.BooleanField(default=True)
    check_interval_seconds = models.PositiveIntegerField(default=60)
    last_checked_at = models.DateTimeField(blank=True, null=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="assets")

    def __str__(self) -> str:
        return f"{self.name} ({self.status})"


class MonitoringLog(models.Model):
    asset = models.ForeignKey(InfrastructureAsset, on_delete=models.CASCADE, related_name="logs")
    result = models.BooleanField(default=False)
    response_code = models.PositiveIntegerField(blank=True, null=True)
    response_time_ms = models.FloatField(blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self) -> str:
        return f"{self.asset.name} - {'UP' if self.result else 'DOWN'} - {self.timestamp.isoformat()}"


class DashboardGroup(models.Model):
    name = models.CharField(max_length=120)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="owned_dashboard_groups")
    members = models.ManyToManyField(User, related_name="dashboard_groups", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("owner", "name")
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.owner.username})"
