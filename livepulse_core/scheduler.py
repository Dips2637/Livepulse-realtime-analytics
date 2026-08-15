"""
Standalone background data-collection loop.

Run this alongside the Streamlit app so data keeps refreshing
even if nobody has the dashboard open:

    python -m livepulse_core.scheduler

It writes to the same SQLite database (WAL mode) that app.py
reads from, so the two processes can run at the same time.
"""

import time
from datetime import datetime

from .collector import collect_all
from .config import settings
from .db import init_db


def run_scheduler():
    """
    Continuously collect LivePulse data
    at the configured refresh interval.
    """

    print("=" * 60)
    print("LivePulse Automatic Data Pipeline")
    print("=" * 60)
    print(f"Refresh interval: {settings.refresh_seconds} seconds")
    print(f"Location: {settings.aqi_city}")
    print("Pipeline started. Press CTRL+C to stop.")
    print("=" * 60)

    init_db()

    while True:

        try:
            start_time = datetime.now()

            print(f"\n[{start_time:%Y-%m-%d %H:%M:%S}] Collecting data...")

            results = collect_all()

            for source, result in results.items():
                if result["ok"]:
                    print(f"  {source:8s}: OK  ({result['count']} records)")
                else:
                    print(f"  {source:8s}: FAILED - {result['error']}")

            print(f"Next collection in {settings.refresh_seconds} seconds.")

            time.sleep(settings.refresh_seconds)

        except KeyboardInterrupt:
            print("\nLivePulse pipeline stopped.")
            break

        except Exception as error:
            print(f"\nUnexpected scheduler error: {error}")
            print("Retrying after the refresh interval...")
            time.sleep(settings.refresh_seconds)


if __name__ == "__main__":
    run_scheduler()
