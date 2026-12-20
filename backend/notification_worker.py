"""Development-only scheduler: enqueue Thursday reminders, never send messages."""
import time
from full_main import initialize, database
from delivery_service import enqueue_thursday_reminders


if __name__ == "__main__":
    initialize()
    while True:
        try:
            with database(True) as conn:
                count = enqueue_thursday_reminders(conn)
            if count:
                print(f"Queued {count} local Thursday reminders; external sending disabled", flush=True)
        except Exception:
            print("Development reminder scheduler failed; retrying in 60 seconds", flush=True)
        time.sleep(60)
