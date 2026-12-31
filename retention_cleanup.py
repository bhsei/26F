"""CampusShare database retention maintenance.

Preview by default. Explicit --apply is required to make changes. Run only on a
verified database backup, from a trusted administrative machine. This tool handles database rows and optional photo, backup and security log retention.
"""

import argparse
from security_logs import cleanup_security_logs
import re
import os
import tempfile
from datetime import datetime, timezone
import sqlite3
from pathlib import Path


# Provisional SRS 4.0 retention periods; review with the project team.
POLICY = {
    "rental_records_months": 24,
    "messages_months": 12,
    "notifications_months": 12,
    "attempts_hours": 24,
    "reminders_days_after_end": 30,
}



def cleanup_expired_photos(connection, timestamp, directory, apply, staged):
    root = Path(directory).resolve()

    rows = connection.execute("""
        SELECT p.id, p.image_path
        FROM rental_condition_photos p
        JOIN borrowing_requests br ON br.id = p.borrowing_request_id
        WHERE br.status IN ('Completed', 'Rejected', 'Cancelled', 'Lost')
          AND (br.status != 'Lost' OR br.unreturned_decision = 'Lost')
          AND date(br.end_date) < date(?, '-24 months')
          AND br.damage_dispute_status != 'Pending'
          AND (br.unreturned_review_opened_at IS NULL OR br.unreturned_decision IS NOT NULL)
          AND br.deposit_status NOT IN ('Held', 'Declared', 'Refund Declared', 'Settlement Refund Declared')
          AND br.payment_status NOT IN ('Declared', 'Refund Declared')
          AND NOT (COALESCE(br.late_fee, 0) > 0
                   AND br.late_fee_status IN ('Unpaid', 'Declared'))
    """, (timestamp,)).fetchall()

    filenames = {filename for _, filename in rows}

    for filename in filenames:
        if (
            not filename
            or "/" in filename
            or chr(92) in filename
            or ":" in filename
            or not filename.lower().endswith(".jpg")
        ):
            raise ValueError("Unsafe inspection photo filename.")

        photo = root / filename

        if photo.is_symlink() or photo.resolve().parent != root:
            raise ValueError("Unsafe inspection photo path.")

    connection.executemany(
        "DELETE FROM rental_condition_photos WHERE id=?",
        [(photo_id,) for photo_id, _ in rows]
    )

    files = 0

    for filename in filenames:
        if connection.execute(
            "SELECT 1 FROM rental_condition_photos WHERE image_path=?",
            (filename,)
        ).fetchone():
            continue

        photo = root / filename

        if photo.is_file():
            files += 1

            if apply:
                fd, temporary = tempfile.mkstemp(prefix=".retention-", dir=root)
                os.close(fd)

                try:
                    os.replace(photo, temporary)
                except Exception:
                    Path(temporary).unlink()
                    raise

                staged.append((photo, Path(temporary)))

    return len(rows), files



def cleanup_expired_rentals(connection, timestamp):
    rows = connection.execute("""
        SELECT br.id
        FROM borrowing_requests br
        WHERE br.status IN ('Completed', 'Rejected', 'Cancelled', 'Lost')
          AND (br.status != 'Lost' OR br.unreturned_decision = 'Lost')
          AND date(br.end_date) < date(?, '-24 months')
          AND br.damage_dispute_status != 'Pending'
          AND (br.unreturned_review_opened_at IS NULL OR br.unreturned_decision IS NOT NULL)
          AND br.deposit_status NOT IN ('Held', 'Declared', 'Refund Declared', 'Settlement Refund Declared')
          AND br.payment_status NOT IN ('Declared', 'Refund Declared')
          AND NOT (COALESCE(br.late_fee, 0) > 0
                   AND br.late_fee_status IN ('Unpaid', 'Declared'))
    """, (timestamp,)).fetchall()

    connection.executemany(
        "UPDATE ratings SET borrowing_request_id=NULL WHERE borrowing_request_id=?",
        rows
    )

    connection.executemany(
        "DELETE FROM rental_reminders WHERE borrowing_request_id=?",
        rows
    )

    connection.executemany(
        "DELETE FROM borrowing_requests WHERE id=?",
        rows
    )

    return len(rows)


def cleanup_database(database_path, *, apply=False, now=None, photo_directory=None, expire_rentals=False):
    """Return per-category affected counts. Roll back unless apply=True."""
    if expire_rentals and photo_directory is None:
        raise ValueError("Expired rental cleanup requires an inspection photo directory.")

    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must include a timezone")
    timestamp = now.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    path = Path(database_path)
    if not path.is_file():
        raise FileNotFoundError(f"Database not found: {path}")

    connection = sqlite3.connect(str(path), timeout=30)
    staged = []
    committed = False
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("BEGIN IMMEDIATE")
        affected = {}

        def change(label, sql, parameters):
            cursor = connection.execute(sql, parameters)
            affected[label] = cursor.rowcount

        change("login_attempts", """
            DELETE FROM login_attempts
            WHERE datetime(attempted_at) < datetime(?, '-24 hours')
        """, (timestamp,))
        change("verification_email_attempts", """
            DELETE FROM verification_email_attempts
            WHERE datetime(attempted_at) < datetime(?, '-24 hours')
        """, (timestamp,))
        change("messages", """
            DELETE FROM messages
            WHERE datetime(created_at) < datetime(?, '-12 months')
        """, (timestamp,))
        change("notifications", """
            DELETE FROM notifications
            WHERE datetime(created_at) < datetime(?, '-12 months')
        """, (timestamp,))
        change("rental_reminders", """
            DELETE FROM rental_reminders
            WHERE borrowing_request_id IN (
                SELECT br.id FROM borrowing_requests br
                WHERE br.status IN ('Completed', 'Rejected', 'Cancelled', 'Lost')
                  AND (br.status != 'Lost' OR br.unreturned_decision = 'Lost')
                  AND date(br.end_date) < date(?, '-30 days')
                  AND br.damage_dispute_status != 'Pending'
                  AND (br.unreturned_review_opened_at IS NULL OR br.unreturned_decision IS NOT NULL)
                  AND br.deposit_status NOT IN ('Held', 'Declared', 'Refund Declared', 'Settlement Refund Declared')
                  AND br.payment_status NOT IN ('Declared', 'Refund Declared')
                  AND NOT (COALESCE(br.late_fee, 0) > 0
                           AND br.late_fee_status IN ('Unpaid', 'Declared'))
            )
        """, (timestamp,))
        # Redact sensitive free-text data, retaining primary keys, financial
        # totals and audit linkage. Never redact an unresolved rental.
        change("old_rental_details_redacted", """
            UPDATE borrowing_requests
            SET damage_report = '', damage_dispute_reason = '',
                damage_dispute_resolution = '',
                inspection_rejection_reason = '', meetup_location = NULL
            WHERE status IN ('Completed', 'Rejected', 'Cancelled')
              AND date(end_date) < date(?, '-24 months')
              AND damage_dispute_status != 'Pending'
              AND (unreturned_review_opened_at IS NULL OR unreturned_decision IS NOT NULL)
              AND deposit_status NOT IN ('Held', 'Declared', 'Refund Declared', 'Settlement Refund Declared')
              AND payment_status NOT IN ('Declared', 'Refund Declared')
              AND NOT (COALESCE(late_fee, 0) > 0
                       AND late_fee_status IN ('Unpaid', 'Declared'))
              AND (
                  COALESCE(damage_report, '') != ''
                  OR COALESCE(damage_dispute_reason, '') != ''
                  OR COALESCE(damage_dispute_resolution, '') != ''
                  OR COALESCE(inspection_rejection_reason, '') != ''
                  OR meetup_location IS NOT NULL
              )
        """, (timestamp,))

        if photo_directory is not None:
            rows, files = cleanup_expired_photos(
                connection, timestamp, photo_directory, apply, staged
            )
            affected["expired_photo_records"] = rows
            affected["expired_photo_files"] = files

        if expire_rentals:
            affected["expired_rentals"] = cleanup_expired_rentals(connection, timestamp)

        change("ratings_for_deleted_accounts", """
            DELETE FROM ratings
            WHERE rated_user_id IN (
                SELECT id FROM users WHERE deleted_at IS NOT NULL
            )
        """, ())

        if apply:
            connection.commit()
            committed = True
            for original, temporary in staged:
                temporary.unlink()
        else:
            connection.rollback()
        return affected
    except Exception:
        if not committed:
            connection.rollback()
            for original, temporary in reversed(staged):
                os.replace(temporary, original)
        raise
    finally:
        connection.close()



def cleanup_backup_directory(directory, *, apply=False):
    """Keep backups from the most recent 14 distinct backup dates."""
    root = Path(directory)
    backups = {}

    for file in root.iterdir():
        if file.is_symlink() or not file.is_file():
            continue

        match = re.fullmatch(
            r"campusshare-(\d{8})-\d{6}-\d{6}\.(db|zip)",
            file.name,
        )

        if not match:
            continue

        try:
            day = datetime.strptime(match.group(1), "%Y%m%d").date()
        except ValueError:
            continue

        backups.setdefault(day, []).append(file)

    expired_days = sorted(backups, reverse=True)[14:]
    expired = [
        file for day in expired_days
        for file in backups[day]
    ]

    if apply:
        for file in expired:
            file.unlink()

    return len(expired)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, help="Existing CampusShare SQLite file")
    parser.add_argument("--apply", action="store_true", help="Commit changes; default is preview")
    parser.add_argument("--backups", help="Backup directory to rotate")
    parser.add_argument("--inspection-photos", help="Private inspection photo directory")
    parser.add_argument("--security-logs", help="Private security log directory")
    parser.add_argument("--expire-rentals", action="store_true", help="Remove expired settled rental records")
    args = parser.parse_args()
    affected = cleanup_database(args.database, apply=args.apply, photo_directory=args.inspection_photos, expire_rentals=args.expire_rentals)
    if args.backups:
        affected["expired_backup_files"] = cleanup_backup_directory(args.backups, apply=args.apply)
    if args.security_logs:
        affected["expired_security_logs"] = cleanup_security_logs(args.security_logs, apply=args.apply)
    print("APPLIED" if args.apply else "PREVIEW ONLY - NO CHANGES SAVED")
    for category, count in affected.items():
        print(f"{category}: {count}")
    if not args.apply:
        print("Run with --apply only after checking a verified database backup.")


if __name__ == "__main__":
    main()
