
import tempfile
import unittest
from pathlib import Path
from datetime import date, timedelta

from retention_cleanup import cleanup_backup_directory


class RetentionCleanupTests(unittest.TestCase):

    def test_backup_rotation_preserves_latest_14_dates(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            for day in range(16):
                timestamp = (
                    date(2026, 12, 1) + timedelta(days=day)
                ).strftime("%Y%m%d")

                (root / f"campusshare-{timestamp}-020000-000000.zip").write_bytes(b"test backup")

            (root / "unrelated.zip").write_bytes(b"keep me")

            self.assertEqual(cleanup_backup_directory(root), 2)
            self.assertEqual(len(list(root.glob("*.zip"))), 17)

            self.assertEqual(
                cleanup_backup_directory(root, apply=True),
                2
            )

            self.assertEqual(len(list(root.glob("campusshare-*.zip"))), 14)
            self.assertTrue((root / "unrelated.zip").exists())

            self.assertEqual(cleanup_backup_directory(root, apply=True), 0)


    def test_security_log_retention_and_private_fields(self):
        import json
        from datetime import datetime, timezone
        from security_logs import write_security_event, cleanup_security_logs

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            old = datetime(2026, 1, 1, tzinfo=timezone.utc)
            recent = datetime(2026, 12, 20, tzinfo=timezone.utc)
            now = datetime(2026, 12, 31, tzinfo=timezone.utc)

            write_security_event(root, "login_failed", 1, now=old)
            write_security_event(root, "deposit_confirmed", 2, 3, now=recent)

            with self.assertRaises(ValueError):
                write_security_event(root, "invalid private text", now=recent)

            recent_file = root / "security-2026-12-20.log"

            record = json.loads(recent_file.read_text(encoding="utf-8"))

            self.assertEqual(set(record), {
                "timestamp", "event", "actor_id", "request_id", "outcome"
            })

            (root / "unrelated.log").write_text("Keep this.")

            self.assertEqual(cleanup_security_logs(root, now=now), 1)
            self.assertTrue((root / "security-2026-01-01.log").exists())

            self.assertEqual(
                cleanup_security_logs(root, apply=True, now=now),
                1
            )

            self.assertFalse((root / "security-2026-01-01.log").exists())
            self.assertTrue(recent_file.exists())
            self.assertTrue((root / "unrelated.log").exists())
