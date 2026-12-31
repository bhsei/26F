from datetime import datetime, timedelta, timezone
import os

from database import connect_database
from notification_utils import create_notification
from rental_status import mark_overdue_and_notify


DATABASE = os.path.join(os.path.dirname(__file__), "campusshare.db")
CAMPUS_TIMEZONE = timezone(timedelta(hours=8))


def create_due_return_reminders(database_path, today=None):
    now = datetime.now(CAMPUS_TIMEZONE)
    today = today or now.date()
    return_date = (today + timedelta(days=1)).isoformat()
    connection = connect_database(database_path)
    reminders_created = 0

    try:
        rentals = connection.execute(
            """
            SELECT
                borrowing_requests.id,
                borrowing_requests.borrower_id,
                borrowing_requests.end_date,
                equipment.item_name,
                CASE WHEN borrowing_requests.price_unit = 'hour'
                     THEN borrowing_requests.end_time END
            FROM borrowing_requests
            JOIN equipment
                ON borrowing_requests.equipment_id = equipment.id
            WHERE borrowing_requests.status = 'Approved'
                AND borrowing_requests.awaiting_handover = 0
                AND (
                    ((COALESCE(borrowing_requests.price_unit, 'day') <> 'hour'
                      OR borrowing_requests.end_time IS NULL)
                     AND date(borrowing_requests.end_date) = ?)
                    OR (borrowing_requests.price_unit = 'hour'
                        AND datetime(borrowing_requests.end_date || ' ' || borrowing_requests.end_time)
                            > datetime(?)
                        AND datetime(borrowing_requests.end_date || ' ' || borrowing_requests.end_time)
                            <= datetime(?))
                )
            """,
            (
                return_date,
                now.isoformat(timespec="seconds")[:19],
                (now + timedelta(hours=24)).isoformat(timespec="seconds")[:19],
            ),
        ).fetchall()

        for request_id, borrower_id, end_date, item_name, end_time in rentals:
            reminder = connection.execute(
                """
                INSERT OR IGNORE INTO rental_reminders (
                    borrowing_request_id, reminder_type
                )
                VALUES (?, 'return_due_tomorrow')
                """,
                (request_id,),
            )
            if reminder.rowcount:
                deadline = (
                    f"on {end_date} at {end_time} (Beijing time)"
                    if end_time else f"tomorrow ({end_date})"
                )
                create_notification(
                    connection,
                    borrower_id,
                    f"Your rental of {item_name} is due for return {deadline}.",
                    "/my-rentals",
                )
                reminders_created += 1

        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    return reminders_created


def expire_unpaid_requests(database_path, now=None):
    """Expire unpaid requests whose local rental window has begun."""
    now = now or datetime.now(CAMPUS_TIMEZONE)
    connection = connect_database(database_path)
    try:
        expired = connection.execute(
            """
            UPDATE borrowing_requests
            SET status = 'Cancelled'
            WHERE status = 'Pending' AND payment_status = 'Unpaid'
              AND deposit_status = 'Pending'
              AND (
                  (price_unit = 'hour' AND start_time IS NOT NULL
                   AND datetime(start_date || ' ' || start_time) <= datetime(?))
                  OR ((COALESCE(price_unit, 'day') <> 'hour' OR start_time IS NULL)
                      AND date(start_date) <= date(?))
              )
            RETURNING borrower_id, equipment_id
            """,
            (now.isoformat(timespec="minutes")[:16], now.date().isoformat()),
        ).fetchall()
        for borrower_id, equipment_id in expired:
            owner_id, item_name = connection.execute(
                "SELECT owner_id, item_name FROM equipment WHERE id = ?", (equipment_id,)
            ).fetchone()
            message = f"The unpaid request for {item_name} expired when the rental window began."
            create_notification(connection, borrower_id, message, "/my-rentals")
            create_notification(connection, owner_id, message, "/requests")
        connection.commit()
        return len(expired)
    finally:
        connection.close()



def create_overdue_reminders(database_path):
    connection = connect_database(database_path, timeout=30)
    try:
        connection.execute("BEGIN IMMEDIATE")
        count = mark_overdue_and_notify(connection)
        connection.commit()
        return count
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    expired_count = expire_unpaid_requests(DATABASE)
    print(f"Expired {expired_count} unpaid request(s).")
    count = create_due_return_reminders(DATABASE)
    print(f"Created {count} return reminder(s).")

    overdue_count = create_overdue_reminders(DATABASE)
    print(f"Created {overdue_count} overdue reminder(s).")
