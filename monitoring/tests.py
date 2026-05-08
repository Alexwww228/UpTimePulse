from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from .models import InfrastructureAsset, MonitoringLog, Profile
from .services import collect_asset_metrics


class MonitoringAccessTests(TestCase):
    def setUp(self):
        self.viewer = User.objects.create_user(username="viewer", password="viewer-pass")
        self.viewer.profile.role = Profile.Role.VIEWER
        self.viewer.profile.save()

        self.devops = User.objects.create_user(username="devops", password="devops-pass")
        self.devops.profile.role = Profile.Role.DEVOPS
        self.devops.profile.save()

        self.client = Client()

    def test_viewer_cannot_create_asset(self):
        self.client.login(username="viewer", password="viewer-pass")
        response = self.client.get(reverse("asset_create"))
        self.assertEqual(response.status_code, 302)

    def test_devops_can_create_asset(self):
        self.client.login(username="devops", password="devops-pass")
        response = self.client.post(
            reverse("asset_create"),
            data={
                "name": "Main Site",
                "url": "https://example.com",
                "is_active": True,
                "check_interval_seconds": 90,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(InfrastructureAsset.objects.count(), 1)


class MetricsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="metrics", password="metrics-pass")
        self.asset = InfrastructureAsset.objects.create(
            name="API",
            url="https://api.example.com",
            owner=self.user,
        )

    def test_collect_asset_metrics(self):
        MonitoringLog.objects.create(asset=self.asset, result=True, response_code=200, response_time_ms=100)
        MonitoringLog.objects.create(asset=self.asset, result=False, response_code=503, response_time_ms=300)

        metrics = collect_asset_metrics(self.asset)
        self.assertEqual(metrics["uptime_percent"], 50.0)
        self.assertEqual(metrics["error_rate_percent"], 50.0)
        self.assertEqual(metrics["avg_response_time_ms"], 200.0)


class HealthcheckTests(TestCase):
    def test_healthcheck(self):
        response = self.client.get(reverse("healthcheck"))
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"status": "ok", "service": "uptimepulse"})
