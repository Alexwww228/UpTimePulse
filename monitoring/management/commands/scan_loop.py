import os
import time

from django.core.management.base import BaseCommand

from monitoring.models import InfrastructureAsset
from monitoring.services import check_asset


class Command(BaseCommand):
    help = "Runs monitoring scan forever with a sleep interval."

    def handle(self, *args, **options):
        interval = int(os.getenv("SCAN_INTERVAL_SECONDS", "60"))
        interval = max(5, interval)

        self.stdout.write(self.style.SUCCESS(f"scan_loop started (interval={interval}s)"))
        while True:
            assets = InfrastructureAsset.objects.filter(is_active=True)
            if assets.exists():
                self.stdout.write(self.style.SUCCESS(f"Scanning {assets.count()} assets..."))
                for asset in assets:
                    log = check_asset(asset)
                    status = "UP" if log.result else "DOWN"
                    self.stdout.write(
                        f"[{status}] {asset.name} ({asset.url}) "
                        f"code={log.response_code} response_time_ms={log.response_time_ms}"
                    )
                self.stdout.write(self.style.SUCCESS("Monitoring scan completed."))
            else:
                self.stdout.write(self.style.WARNING("No active assets found for monitoring."))

            time.sleep(interval)

