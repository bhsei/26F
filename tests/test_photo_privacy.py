from tests import test_app


def test_unrelated_student_cannot_view_private_photo():
    test = test_app.RentalWorkflowTests("runTest")
    test.setUp()

    try:
        with test.database_connection() as connection:
            other_id = connection.execute(
                """
                INSERT INTO users
                (name, email, student_id, password, email_verified)
                VALUES ('Other Student', 'other@test.example',
                        'other-photo-test', 'unused', 1)
                """
            ).lastrowid

            request_id = connection.execute(
                """
                INSERT INTO borrowing_requests
                (equipment_id, borrower_id, start_date, end_date, status)
                VALUES (?, ?, '2026-11-01', '2026-11-02', 'Completed')
                """,
                (test.equipment_id, test.borrower_id),
            ).lastrowid

            photo_id = connection.execute(
                """
                INSERT INTO rental_condition_photos
                (borrowing_request_id, uploaded_by, stage, image_path)
                VALUES (?, ?, 'pickup', 'privacy-test.jpg')
                """,
                (request_id, test.borrower_id),
            ).lastrowid

        test.sign_in_as(other_id)

        response = test.client.get(f"/inspection-photos/{photo_id}")

        assert response.status_code == 404

    finally:
        test.tearDown()


def test_pickup_photo_remains_available_after_completion():
    import os
    from unittest.mock import patch

    test = test_app.RentalWorkflowTests("runTest")
    test.setUp()

    try:
        with test.database_connection() as connection:
            request_id = connection.execute(
                """
                INSERT INTO borrowing_requests
                (equipment_id, borrower_id, start_date, end_date, status)
                VALUES (?, ?, '2026-11-01', '2026-11-02', 'Completed')
                """,
                (test.equipment_id, test.borrower_id),
            ).lastrowid

            photo_id = connection.execute(
                """
                INSERT INTO rental_condition_photos
                (borrowing_request_id, uploaded_by, stage, image_path)
                VALUES (?, ?, 'pickup', 'pickup-test.jpg')
                """,
                (request_id, test.borrower_id),
            ).lastrowid

        folder = os.path.join(test.temp_dir.name, "inspection_photos")
        os.makedirs(folder, exist_ok=True)

        with open(os.path.join(folder, "pickup-test.jpg"), "wb") as photo:
            photo.write(b"test photo")

        with patch.object(
            test_app.campusshare.app,
            "instance_path",
            test.temp_dir.name,
        ):
            for user_id in (test.borrower_id, test.owner_id):
                test.sign_in_as(user_id)

                with test.client.get(
                    f"/inspection-photos/{photo_id}"
                ) as response:
                    assert response.status_code == 200

    finally:
        test.tearDown()
