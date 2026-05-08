import time
from typing import Any

import requests
from django.utils import timezone

from .models import InfrastructureAsset, MonitoringLog


def check_asset(asset: InfrastructureAsset, timeout_seconds: int = 8) -> MonitoringLog:
    start = time.perf_counter()
    response_code = None
    result = False

    try:
        response = requests.get(asset.url, timeout=timeout_seconds)
        response_code = response.status_code
        result = 200 <= response.status_code < 400
    except requests.RequestException:
        result = False

    elapsed_ms = (time.perf_counter() - start) * 1000

    asset.status = InfrastructureAsset.Status.UP if result else InfrastructureAsset.Status.DOWN
    asset.last_checked_at = timezone.now()
    asset.save(update_fields=["status", "last_checked_at"])

    return MonitoringLog.objects.create(
        asset=asset,
        result=result,
        response_code=response_code,
        response_time_ms=round(elapsed_ms, 2),
    )


def collect_asset_metrics(asset: InfrastructureAsset) -> dict[str, Any]:
    logs = asset.logs.all()
    total = logs.count()
    if total == 0:
        return {"uptime_percent": 0.0, "avg_response_time_ms": 0.0, "error_rate_percent": 0.0}

    up_checks = logs.filter(result=True).count()
    avg_response_time = (
        logs.exclude(response_time_ms__isnull=True)
        .values_list("response_time_ms", flat=True)
    )
    response_time_values = list(avg_response_time)
    average = sum(response_time_values) / len(response_time_values) if response_time_values else 0.0

    return {
        "uptime_percent": round((up_checks / total) * 100, 2),
        "avg_response_time_ms": round(average, 2),
        "error_rate_percent": round(((total - up_checks) / total) * 100, 2),
    }
