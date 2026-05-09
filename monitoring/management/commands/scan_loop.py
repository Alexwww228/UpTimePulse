import os
import time

from django.core.management.base import BaseCommand
from django.utils import timezone

from monitoring.models import InfrastructureAsset
from monitoring.services import check_asset


class Command(BaseCommand):
    help = "Runs monitoring scan forever, honoring per-asset check_interval_seconds."

    def handle(self, *args, **options):
        tick = int(os.getenv("SCAN_INTERVAL_SECONDS", "10"))
        tick = max(5, tick)

        self.stdout.write(self.style.SUCCESS(f"scan_loop started (tick={tick}s)"))
        while True:
            now = timezone.now()
            active = InfrastructureAsset.objects.filter(is_active=True)
            due = [
                asset for asset in active
                if asset.last_checked_at is None
                or (now - asset.last_checked_at).total_seconds() >= asset.check_interval_seconds
            ]

            if due:
                self.stdout.write(self.style.SUCCESS(f"Scanning {len(due)} due assets..."))
                for asset in due:
                    log = check_asset(asset)
                    status = "UP" if log.result else "DOWN"
                    self.stdout.write(
                        f"[{status}] {asset.name} ({asset.url}) "
                        f"code={log.response_code} response_time_ms={log.response_time_ms}"
                    )
                self.stdout.write(self.style.SUCCESS("Monitoring scan tick completed."))

            time.sleep(tick)

