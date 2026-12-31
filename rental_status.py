from notification_utils import create_notification


def mark_overdue_and_notify(connection, *, send_reminders=True):
    """Mark overdue rentals and notify borrowers once."""
    reminders_created = 0

    overdue_rentals = connection.execute(
        """
        SELECT borrowing_requests.id,
               borrowing_requests.borrower_id,
               equipment.item_name
        FROM borrowing_requests
        JOIN equipment
          ON borrowing_requests.equipment_id = equipment.id
        WHERE borrowing_requests.status IN ('Approved', 'Overdue')
          AND borrowing_requests.awaiting_handover = 0
          AND (
              (
                  borrowing_requests.price_unit = 'hour'
                  AND borrowing_requests.end_time IS NOT NULL
                  AND datetime(
                      borrowing_requests.end_date || ' ' ||
                      borrowing_requests.end_time
                  ) < datetime('now', '+8 hours')
              )
              OR
              (
                  COALESCE(
                      borrowing_requests.price_unit, 'day'
                  ) <> 'hour'
                  AND date(borrowing_requests.end_date)
                      < date('now', '+8 hours')
              )
          )
        """
    ).fetchall()

    for request_id, borrower_id, item_name in overdue_rentals:
        connection.execute(
            """
            UPDATE borrowing_requests
            SET status = 'Overdue'
            WHERE id = ?
              AND status = 'Approved'
              AND awaiting_handover = 0
              AND (
                  (
                      price_unit = 'hour'
                      AND end_time IS NOT NULL
                      AND datetime(end_date || ' ' || end_time)
                          < datetime('now', '+8 hours')
                  )
                  OR
                  (
                      COALESCE(price_unit, 'day') <> 'hour'
                      AND date(end_date)
                         < date('now', '+8 hours')
                  )
              )
            """,
            (request_id,),
        )

        if not send_reminders:
            continue

        reminder = connection.execute(
            """
            INSERT OR IGNORE INTO rental_reminders (
                borrowing_request_id, reminder_type
            )
            VALUES (?, 'rental_overdue')
            """,
            (request_id,),
        )

        if reminder.rowcount:
            reminders_created += 1
            create_notification(
                connection,
                borrower_id,
                f"Your rental of {item_name} is overdue. "
                "Please return it as soon as possible.",
                "/my-rentals",
            )


    return reminders_created
