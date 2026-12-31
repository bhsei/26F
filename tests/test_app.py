import io
import logging
import os
import re
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

os.environ.setdefault("FLASK_SECRET_KEY", "test-only-campusshare-secret-key")

import app as campusshare
from database import connect_database
from rental_reminders import create_due_return_reminders, expire_unpaid_requests
from werkzeug.security import check_password_hash, generate_password_hash


class RentalWorkflowTests(unittest.TestCase):
    @contextmanager
    def database_connection(self):
        connection = sqlite3.connect(campusshare.DATABASE)
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database = campusshare.DATABASE
        self.original_csrf_enabled = campusshare.app.config.get(
            "WTF_CSRF_ENABLED", True
        )
        self.original_upload_folder = campusshare.app.config["UPLOAD_FOLDER"]
        campusshare.DATABASE = os.path.join(self.temp_dir.name, "test.db")
        campusshare.app.config["UPLOAD_FOLDER"] = os.path.join(
            self.temp_dir.name,
            "uploads",
        )
        campusshare.app.config["TESTING"] = True
        campusshare.app.config["WTF_CSRF_ENABLED"] = False
        campusshare.init_db()

        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO users (
                    name, email, student_id, password, email_verified
                )
                VALUES (?, ?, ?, ?, 1)
                """,
                (
                    "Owner",
                    "owner@test.example",
                    "owner-1",
                    generate_password_hash("test-password-long"),
                ),
            )
            connection.execute(
                """
                INSERT INTO users (
                    name, email, student_id, password, email_verified
                )
                VALUES (?, ?, ?, ?, 1)
                """,
                (
                    "Borrower",
                    "borrower@test.example",
                    "borrower-1",
                    generate_password_hash("test-password-long"),
                ),
            )
            self.owner_id = connection.execute(
                "SELECT id FROM users WHERE student_id = 'owner-1'"
            ).fetchone()[0]
            self.borrower_id = connection.execute(
                "SELECT id FROM users WHERE student_id = 'borrower-1'"
            ).fetchone()[0]
            connection.execute(
                """
                INSERT INTO equipment (
                    owner_id, item_name, category, description, condition,
                    sharing_type, price, deposit, available_from,
                    available_until, location
                )
                VALUES (?, 'Camera', 'Electronics', 'Test camera', 'Good',
                        'Paid', 12, 20, '2026-01-01', '2027-12-31', 'Campus')
                """,
                (self.owner_id,),
            )
            self.equipment_id = connection.execute(
                "SELECT id FROM equipment"
            ).fetchone()[0]

        self.client = campusshare.app.test_client()

    def tearDown(self):
        campusshare.DATABASE = self.original_database
        campusshare.app.config["UPLOAD_FOLDER"] = self.original_upload_folder
        campusshare.app.config["WTF_CSRF_ENABLED"] = self.original_csrf_enabled
        self.temp_dir.cleanup()

    def sign_in_as(self, user_id):
        with self.client.session_transaction() as user_session:
            user_session["user_id"] = user_id
            user_session["user_name"] = "Test Student"

    def get_request(self, request_id):
        with self.database_connection() as connection:
            return connection.execute(
                """
                SELECT status, payment_status, total_price, late_fee_status
                FROM borrowing_requests
                WHERE id = ?
                """,
                (request_id,),
            ).fetchone()

    def test_additional_rental_actions_enforce_user_roles(self):
        from flask import url_for
        from campusshare_routes import china_now

        today = china_now().date()
        meetup = (china_now() - timedelta(minutes=10)).isoformat(timespec="minutes")

        with self.database_connection() as connection:
            outsider_id = connection.execute(
                """
                INSERT INTO users
                (name, email, student_id, password, email_verified)
                VALUES ('Other Student', 'security-outsider@test.example',
                        'security-outsider-1', 'unused', 1)
                """
            ).lastrowid

        scenarios = (
            ("complete_request", "Approved", self.owner_id,
             self.borrower_id, {}, {}),

            ("verify_equipment_inspection", "Pending", self.borrower_id,
             None, {"meetup_status": "Confirmed", "meetup_at": meetup}, {}),

            ("reject_equipment_inspection", "Pending", self.borrower_id,
             None, {"meetup_status": "Confirmed", "meetup_at": meetup, "payment_status": "Unpaid", "deposit_status": "Pending"},
             {"inspection_rejection_reason": "Equipment condition is unacceptable."}),

            ("rate_owner", "Completed", self.borrower_id,
             None, {}, {"rating": "5", "comment": "Good experience"}),

            ("submit_unreturned_evidence", "Completed", self.borrower_id,
             None, {
                 "unreturned_review_deadline":
                     (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
             }, {"evidence": "Equipment was physically returned."}),

            ("report_loss_refund", "Lost", self.owner_id,
             self.borrower_id, {
                 "unreturned_decision": "Lost",
                 "unreturned_refund_amount": 10
             }, {}),

            ("refund_deposit", "Completed", self.owner_id,
             self.borrower_id, {"damage_status": "Good Condition"}, {}),
        )

        for endpoint, status, allowed, wrong, extra, data in scenarios:
            with self.subTest(endpoint=endpoint):
                values = {
                    "equipment_id": self.equipment_id,
                    "borrower_id": self.borrower_id,
                    "start_date": (today - timedelta(days=1)).isoformat(),
                    "end_date": (today + timedelta(days=1)).isoformat(),
                    "status": status,
                    "payment_status": "Paid",
                    "deposit_status": "Held",
                    "awaiting_handover": 0,
                }

                values.update(extra)

                with self.database_connection() as connection:
                    columns = ", ".join(values)
                    marks = ", ".join("?" for _ in values)

                    request_id = connection.execute(
                        f"INSERT INTO borrowing_requests ({columns}) VALUES ({marks})",
                        tuple(values.values())
                    ).lastrowid

                    before = connection.execute(
                        "SELECT * FROM borrowing_requests WHERE id=?",
                        (request_id,)
                    ).fetchone()

                with campusshare.app.test_request_context():
                    url = url_for(endpoint, request_id=request_id)

                denied_users = [outsider_id]
                if wrong is not None:
                    denied_users.append(wrong)

                for user_id in denied_users:
                    self.sign_in_as(user_id)
                    response = self.client.post(url, data=data)

                    self.assertIn(response.status_code, (403, 404, 409))

                    with self.database_connection() as connection:
                        after = connection.execute(
                            "SELECT * FROM borrowing_requests WHERE id=?",
                            (request_id,)
                        ).fetchone()

                    self.assertEqual(before, after)

                self.sign_in_as(allowed)
                response = self.client.post(url, data=data)
                self.assertEqual(response.status_code, 302)

    def test_financial_actions_enforce_user_roles(self):
        from flask import url_for

        with self.database_connection() as connection:
            outsider_id = connection.execute(
                """
                INSERT INTO users (
                    name, email, student_id, password, email_verified
                ) VALUES (?, ?, ?, ?, 1)
                """,
                (
                    "Other Student",
                    "finance-outsider@test.example",
                    "finance-outsider-1",
                    generate_password_hash("test-password-long"),
                ),
            ).lastrowid

        scenarios = (
            ("confirm_rental_payment_receipt",
             "Pending", "Declared", "Pending", "Unpaid",
             self.owner_id, self.borrower_id),

            ("confirm_deposit",
             "Pending", "Paid", "Declared", "Unpaid",
             self.owner_id, self.borrower_id),

            ("confirm_refund_receipt",
             "Completed", "Paid", "Refund Declared", "Unpaid",
             self.borrower_id, self.owner_id),

            ("pay_late_fee",
             "Completed", "Paid", "Held", "Unpaid",
             self.borrower_id, self.owner_id),

            ("confirm_late_fee_receipt",
             "Completed", "Paid", "Held", "Declared",
             self.owner_id, self.borrower_id),
        )

        for (
            endpoint, status, payment, deposit,
            late_status, allowed_user, wrong_user
        ) in scenarios:

            with self.subTest(endpoint=endpoint):
                with self.database_connection() as connection:
                    request_id = connection.execute(
                        """
                        INSERT INTO borrowing_requests (
                            equipment_id, borrower_id,
                            start_date, end_date, status,
                            payment_status, deposit_status,
                            late_fee, late_fee_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, 24, ?)
                        """,
                        (
                            self.equipment_id,
                            self.borrower_id,
                            "2026-11-01",
                            "2026-11-02",
                            status,
                            payment,
                            deposit,
                            late_status,
                        ),
                    ).lastrowid

                    before = connection.execute(
                        "SELECT * FROM borrowing_requests WHERE id=?",
                        (request_id,),
                    ).fetchone()

                with campusshare.app.test_request_context():
                    url = url_for(endpoint, request_id=request_id)

                for user_id in (outsider_id, wrong_user):
                    self.sign_in_as(user_id)
                    response = self.client.post(url)

                    self.assertIn(
                        response.status_code,
                        (403, 404, 409),
                    )

                    with self.database_connection() as connection:
                        after = connection.execute(
                            "SELECT * FROM borrowing_requests WHERE id=?",
                            (request_id,),
                        ).fetchone()

                    self.assertEqual(before, after)

                self.sign_in_as(allowed_user)
                response = self.client.post(url)
                self.assertEqual(response.status_code, 302)

    def test_server_rejects_invalid_input(self):
        registration = {
            "name": "New Student",
            "student_id": "new-student-1",
            "email": "newstudent@buaa.edu.cn",
            "password": "A-test-password-42!",
            "confirm_password": "A-test-password-42!",
        }

        for field, value in (
            ("name", "A" * 101),
            ("student_id", "A" * 51),
            ("email", "a" * 245 + "@buaa.edu.cn"),
        ):
            with self.subTest(registration_field=field):
                data = dict(registration)
                data[field] = value

                with patch(
                    "campusshare_routes.generate_password_hash",
                    side_effect=AssertionError("Invalid registration accepted"),
                ):
                    response = self.client.post("/register", data=data)

                self.assertEqual(response.status_code, 400)
                self.assertIn(b"error-container", response.data)

        for email, password in (
            ("", "test-password-long"),
            ("owner@test.example", ""),
            ("a" * 255, "test-password-long"),
            ("owner@test.example", "A" * 129),
        ):
            with self.subTest(login_email_length=len(email),
                              password_length=len(password)):
                response = self.client.post(
                    "/login",
                    data={"email": email, "password": password},
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn(b"error-container", response.data)

        self.sign_in_as(self.borrower_id)

        for query in (
            {"page": "abc"},
            {"page": "-1"},
            {"page": "0"},
            {"page": "9" * 30},
            {"q": "A" * 201},
            {"category": "A" * 101},
            {"status": "A" * 31},
        ):
            with self.subTest(query=query):
                response = self.client.get("/browse", query_string=query)
                self.assertEqual(response.status_code, 400)
                self.assertIn(b"error-container", response.data)

        self.assertEqual(
            self.client.get("/browse?page=1").status_code,
            200,
        )

    def test_invalid_notification_preference_is_rejected(self):
        from flask import url_for

        self.sign_in_as(self.borrower_id)

        with self.database_connection() as connection:
            connection.execute(
                "UPDATE users SET notification_emails_enabled=1 WHERE id=?",
                (self.borrower_id,),
            )

        with campusshare.app.test_request_context():
            url = url_for("update_notification_email_preference")

        response = self.client.post(
            url,
            data={"notification_emails_enabled": "invalid"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"error-container", response.data)

        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT notification_emails_enabled FROM users WHERE id=?",
                    (self.borrower_id,),
                ).fetchone()[0],
                1,
            )

        # An unchecked checkbox must still disable email notifications.
        self.assertEqual(self.client.post(url, data={}).status_code, 302)

        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT notification_emails_enabled FROM users WHERE id=?",
                    (self.borrower_id,),
                ).fetchone()[0],
                0,
            )

    def test_listing_text_length_limits(self):
        from flask import url_for
        from campusshare_routes import listing_text_error

        self.sign_in_as(self.owner_id)

        with campusshare.app.test_request_context():
            urls = (
                url_for("list_item"),
                url_for("edit_listing", equipment_id=self.equipment_id),
            )

        limits = {
            "item_name": 100,
            "category": 100,
            "description": 2000,
            "condition": 50,
            "location": 200,
        }

        with self.database_connection() as connection:
            before = connection.execute(
                "SELECT * FROM equipment ORDER BY id"
            ).fetchall()

        for field, maximum in limits.items():
            values = {name: "Valid" for name in limits}
            values[field] = "A" * maximum

            self.assertIsNone(listing_text_error(**values))

            for url in urls:
                with self.subTest(field=field, url=url):
                    data = self.listing_form_data(
                        **{field: "A" * (maximum + 1)}
                    )

                    response = self.client.post(url, data=data)

                    self.assertEqual(response.status_code, 400)
                    self.assertIn(b"error-container", response.data)

                    with self.database_connection() as connection:
                        after = connection.execute(
                            "SELECT * FROM equipment ORDER BY id"
                        ).fetchall()

                    self.assertEqual(before, after)

    def test_final_validation_boundaries(self):
        from campusshare_routes import parse_amount
        from flask import url_for

        with campusshare.app.test_request_context():
            delete_url = url_for("delete_account")

        for value in (
            "-1", "nan", "inf", "abc",
            "1000000.01", "1e308"
        ):
            with self.subTest(amount=value):
                amount, error = parse_amount(value, "Price")
                self.assertIsNone(amount)
                self.assertIsNotNone(error)

        self.assertEqual(parse_amount("0", "Price"), (0.0, None))
        self.assertEqual(
            parse_amount("1000000", "Price"),
            (1000000.0, None),
        )

        for email in (
            "",
            "invalid-email",
            "invalid email@buaa.edu.cn",
            "a" * 245 + "@buaa.edu.cn",
        ):
            with self.subTest(email_length=len(email)):
                response = self.client.post(
                    "/resend-verification",
                    data={"email": email},
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn(b"error-container", response.data)

        self.sign_in_as(self.borrower_id)

        for password in ("", "A" * 129):
            with self.subTest(password_length=len(password)):
                response = self.client.post(
                    delete_url,
                    data={
                        "confirmation": "DELETE",
                        "password": password,
                    },
                )
                self.assertEqual(response.status_code, 403)
                self.assertIn(b"error-container", response.data)

        with self.database_connection() as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT deleted_at FROM users WHERE id=?",
                    (self.borrower_id,),
                ).fetchone()[0]
            )

    def test_unrelated_user_cannot_manage_pending_rental(self):
        from campusshare_routes import china_now

        today = china_now().date()

        with self.database_connection() as connection:
            outsider_id = connection.execute(
                """
                INSERT INTO users (
                    name, email, student_id, password, email_verified
                ) VALUES (?, ?, ?, ?, 1)
                """,
                (
                    "Other Student",
                    "outsider@test.example",
                    "outsider-1",
                    generate_password_hash("test-password-long"),
                ),
            ).lastrowid

            request_id = connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status
                ) VALUES (?, ?, ?, ?, 'Pending')
                """,
                (
                    self.equipment_id,
                    self.borrower_id,
                    (today + timedelta(days=1)).isoformat(),
                    (today + timedelta(days=2)).isoformat(),
                ),
            ).lastrowid

        meetup_data = {
            "meetup_at": (
                china_now() + timedelta(hours=1)
            ).strftime("%Y-%m-%dT%H:%M"),
            "meetup_location": "Campus library",
        }

        schedule_url = f"/requests/{request_id}/schedule-meetup"
        confirm_url = f"/requests/{request_id}/confirm-meetup"

        self.sign_in_as(outsider_id)

        for url, data in (
            (schedule_url, meetup_data),
            (f"/requests/{request_id}/reject", {}),
            (f"/rentals/{request_id}/cancel", {}),
        ):
            with self.subTest(url=url):
                response = self.client.post(url, data=data)
                self.assertIn(response.status_code, (403, 404, 409))

        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT status, meetup_status FROM borrowing_requests WHERE id=?",
                    (request_id,),
                ).fetchone(),
                ("Pending", "Not Scheduled"),
            )

        # The legitimate owner proposes a meetup.
        self.sign_in_as(self.owner_id)
        self.assertEqual(
            self.client.post(schedule_url, data=meetup_data).status_code,
            302,
        )

        # An unrelated student cannot confirm or reschedule it.
        self.sign_in_as(outsider_id)

        self.assertIn(
            self.client.post(confirm_url).status_code,
            (403, 404, 409),
        )
        self.assertIn(
            self.client.post(schedule_url, data=meetup_data).status_code,
            (403, 404, 409),
        )

        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT status, meetup_status FROM borrowing_requests WHERE id=?",
                    (request_id,),
                ).fetchone(),
                ("Pending", "Proposed"),
            )

        # The legitimate borrower can still confirm.
        self.sign_in_as(self.borrower_id)
        self.assertEqual(
            self.client.post(confirm_url).status_code,
            302,
        )

    def listing_form_data(self, **overrides):
        today = date.today()
        data = {
            "item_name": "Tripod",
            "category": "Tripod",
            "description": "A sturdy camera tripod.",
            "condition": "Good",
            "sharing_type": "Paid",
            "price_unit": "day",
            "price": "10",
            "deposit": "20",
            "available_from": today.isoformat(),
            "available_until": (today + timedelta(days=30)).isoformat(),
            "location": "Campus",
            "pickup_time_start": "09:00",
            "return_time_end": "18:00",
        }
        data.update(overrides)
        return data

    def test_only_one_simultaneous_overlapping_request_is_saved(self):
        from campusshare_routes import china_now

        start = (china_now().date() + timedelta(days=1)).isoformat()
        barrier = Barrier(2)

        def submit_request():
            with campusshare.app.test_client() as client:
                with client.session_transaction() as user_session:
                    user_session["user_id"] = self.borrower_id
                    user_session["user_name"] = "Borrower"
                barrier.wait(timeout=5)
                return client.post(
                    f"/request-equipment/{self.equipment_id}",
                    data={"start_date": start, "end_date": start},
                ).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            requests = [executor.submit(submit_request) for _ in range(2)]
            self.assertCountEqual([result.result() for result in requests], [302, 409])

        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM borrowing_requests WHERE equipment_id = ?",
                    (self.equipment_id,),
                ).fetchone()[0],
                1,
            )

    def test_borrower_request_approval_and_demo_payment(self):
        from campusshare_routes import china_now

        today = china_now().date()
        self.sign_in_as(self.borrower_id)
        response = self.client.post(
            f"/request-equipment/{self.equipment_id}",
                        data={
                "start_date": (today + timedelta(days=1)).isoformat(),
                "end_date": (today + timedelta(days=2)).isoformat(),
            },
        )
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT user_id, message FROM notifications"
                ).fetchone(),
                (self.owner_id, "New borrowing request for Camera."),
            )

        with self.database_connection() as connection:
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests"
            ).fetchone()[0]
        self.assertEqual(self.get_request(request_id)[:3], ("Pending", "Unpaid", 24.0))
        self.assertIn(
            b"Waiting for the owner to schedule a meetup",
            self.client.get("/my-rentals").data,
        )
        from PIL import Image
        from itsdangerous import TimestampSigner

               # Prepare valid meetup details
        meetup_time = (
            china_now() + timedelta(hours=1)
        ).strftime("%Y-%m-%dT%H:%M")

        schedule_url = f"/requests/{request_id}/schedule-meetup"
        confirm_url = f"/requests/{request_id}/confirm-meetup"

        meetup_data = {
            "meetup_at": meetup_time,
            "meetup_location": "Campus library entrance",
        }

        # Borrower cannot schedule or confirm an unproposed meetup
        self.sign_in_as(self.borrower_id)
        self.assertEqual(
            self.client.post(schedule_url, data=meetup_data).status_code,
            409,
        )
        self.assertEqual(
            self.client.post(confirm_url).status_code,
            409,
        )

        # Owner schedules the meetup
        self.sign_in_as(self.owner_id)
        owner_page = self.client.get("/requests").data
        self.assertIn(schedule_url.encode(), owner_page)
        self.assertIn(f"/requests/{request_id}/reject".encode(), owner_page)

        response = self.client.post(schedule_url, data=meetup_data)
        self.assertEqual(response.status_code, 302)

        # Owner cannot confirm on behalf of the borrower
        self.assertEqual(
            self.client.post(confirm_url).status_code,
            409,
        )

        # Borrower confirms the meetup
        self.sign_in_as(self.borrower_id)
        response = self.client.post(confirm_url)
        self.assertEqual(response.status_code, 302)

        # Repeated confirmation is rejected
        self.assertEqual(
            self.client.post(confirm_url).status_code,
            409,
        )

        # Owner cannot reschedule a confirmed meetup
        self.sign_in_as(self.owner_id)
        self.assertEqual(
            self.client.post(schedule_url, data=meetup_data).status_code,
            409,
        )

        self.sign_in_as(self.borrower_id)

        # Simulate the meetup taking place in the test database
        with self.database_connection() as connection:
            connection.execute(
                """
                UPDATE borrowing_requests
                SET meetup_at = ?
                WHERE id = ?
                """,
                (
                    (
                        china_now() - timedelta(minutes=10)
                    ).isoformat(timespec="minutes"),
                    request_id,
                ),
            )

        self.assertEqual(self.client.get(f"/qr-payment/{request_id}").status_code, 400)
        early_photo = io.BytesIO()
        Image.new("RGB", (20, 20)).save(early_photo, format="PNG")
        early_photo.seek(0)
        self.assertEqual(self.client.post(
            f"/rentals/{request_id}/inspection-photo",
            data={"inspection_photo": (early_photo, "early.png")},
        ).status_code, 403)

        # Borrower verifies the inspection
        response = self.client.post(
            f"/rentals/{request_id}/verify-inspection"
        )
        self.assertEqual(response.status_code, 302)

        self.assertIn(f"/qr-payment/{request_id}".encode(), self.client.get("/my-rentals").data)
        response = self.client.get(f"/qr-payment/{request_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"no real money is processed", response.data.lower())
        self.assertIn(b"Rental Fee:", response.data)
        self.assertIn(b"Refundable Security Deposit:", response.data)
        self.assertIn(b"The security deposit is not included", response.data)

        payment_claim = {"request_id": request_id, "borrower_id": self.borrower_id}
        expired_at = int(datetime.now(timezone.utc).timestamp()) - 601
        with patch.object(TimestampSigner, "get_timestamp", return_value=expired_at):
            expired_token = campusshare.serializer.dumps(payment_claim, salt="qr-payment-salt")
        expired_response = self.client.post(f"/qr-payment/confirm/{expired_token}")
        self.assertEqual(expired_response.status_code, 400)
        self.assertIn(b"expired", expired_response.data)
        self.assertEqual(self.get_request(request_id)[1], "Unpaid")

        token = campusshare.serializer.dumps(
            payment_claim,
            salt="qr-payment-salt",
        )
        payment_url = f"/qr-payment/confirm/{token}"
        self.assertEqual(campusshare.app.test_client().get(payment_url).status_code, 302)
        self.sign_in_as(self.owner_id)
        self.assertEqual(self.client.post(payment_url).status_code, 403)

        with self.database_connection() as connection:
            outsider_id = connection.execute(
                """
                INSERT INTO users
                (name, email, student_id, password, email_verified)
                VALUES ('Other Student', 'qr-outsider@test.example',
                        'qr-outsider-1', 'unused', 1)
                """
            ).lastrowid

        self.sign_in_as(outsider_id)
        self.assertEqual(self.client.post(payment_url).status_code, 403)
        self.assertEqual(self.get_request(request_id)[1], "Unpaid")
        self.sign_in_as(self.borrower_id)
        self.assertEqual(self.client.get(payment_url).status_code, 200)
        self.assertEqual(self.get_request(request_id)[1], "Unpaid")
        response = self.client.post(payment_url)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Demo payment reported", response.data)
        self.assertEqual(self.get_request(request_id)[1], "Declared")
        self.assertEqual(self.client.post(payment_url).status_code, 200)
        message = "Borrower reported a simulated rental payment for Camera. Confirm receipt in Requests."
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT user_id FROM notifications WHERE message = ?",
                    (message,),
                ).fetchall(),
                [(self.owner_id,)],
            )
        owner_confirmation = f"/requests/{request_id}/confirm-rental-payment"
        self.assertEqual(self.client.post(owner_confirmation).status_code, 409)
        self.assertEqual(self.get_request(request_id)[1], "Declared")
        self.sign_in_as(self.owner_id)
        self.assertIn(owner_confirmation.encode(), self.client.get("/requests").data)
        self.assertEqual(self.client.post(owner_confirmation).status_code, 302)
        self.assertEqual(self.get_request(request_id)[1], "Paid")
        self.assertEqual(self.client.post(owner_confirmation).status_code, 409)

        # Approval is not allowed until a required deposit is held.
        response = self.client.post(f"/requests/{request_id}/approve")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.get_request(request_id)[0], "Pending")

        self.sign_in_as(self.borrower_id)
        self.assertEqual(self.client.post(f"/rentals/{request_id}/report-deposit").status_code, 409)
        # Borrower uploads a real test image
        image_file = io.BytesIO()
        Image.new(
            "RGB", (20, 20), (100, 150, 200)
        ).save(image_file, format="PNG")
        image_file.seek(0)

        response = self.client.post(
            f"/rentals/{request_id}/inspection-photo",
            data={
                "inspection_photo": (
                    image_file,
                    "pickup_test.png",
                )
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 302)


        for user_id in (self.owner_id, outsider_id):
            self.sign_in_as(user_id)
            self.assertIn(
                self.client.post(f"/rentals/{request_id}/report-deposit").status_code,
                (403, 404, 409)
            )

        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT deposit_status FROM borrowing_requests WHERE id=?",
                (request_id,)
            ).fetchone()[0], "Pending")

        self.sign_in_as(self.borrower_id)
        self.assertEqual(self.client.post(f"/rentals/{request_id}/report-deposit").status_code, 302)
        self.sign_in_as(self.owner_id)
        response = self.client.post(f"/confirm-deposit/{request_id}")
        self.assertEqual(response.status_code, 302)

        with self.database_connection() as connection:
            connection.execute(
                "UPDATE rental_condition_photos SET stage = 'return' "
                "WHERE borrowing_request_id = ?",
                (request_id,),
            )
        self.assertEqual(self.client.post(f"/requests/{request_id}/approve").status_code, 409)
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE rental_condition_photos SET stage = 'pickup' "
                "WHERE borrowing_request_id = ?",
                (request_id,),
            )

        response = self.client.post(f"/requests/{request_id}/approve")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.get_request(request_id)[0], "Approved")
        with self.database_connection() as connection:
            self.assertIn(
                (self.borrower_id, "Your borrowing request for Camera was approved. "
                 "Confirm that you are ready for handover."),
                connection.execute("SELECT user_id, message FROM notifications").fetchall(),
            )
        # Approval alone does not permit returns or handover.
        self.assertNotIn(b"Mark as Returned", self.client.get("/requests").data)
        response = self.client.post(f"/requests/{request_id}/complete")
        self.assertEqual(response.status_code, 409)
        response = self.client.post(f"/requests/{request_id}/confirm-handover")
        self.assertEqual(response.status_code, 409)
        self.sign_in_as(self.borrower_id)
        self.assertNotIn(b"Return due", self.client.get("/my-rentals").data)
        response = self.client.post(f"/rentals/{request_id}/ready-for-handover")
        self.assertEqual(response.status_code, 302)
        self.sign_in_as(self.owner_id)
        response = self.client.post(f"/requests/{request_id}/confirm-handover")
        self.assertEqual(response.status_code, 302)
        self.assertIn(b"Mark as Returned", self.client.get("/requests").data)
        self.sign_in_as(self.borrower_id)
        self.assertIn(b"Return due", self.client.get("/my-rentals").data)
        self.sign_in_as(self.owner_id)
        response = self.client.post(f"/requests/{request_id}/complete")
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            status, late_fee, deposit_status = connection.execute(
                """
                SELECT status, late_fee, deposit_status
                FROM borrowing_requests WHERE id = ?
                """,
                (request_id,),
            ).fetchone()
        self.assertEqual(status, "Completed")
        self.assertEqual(late_fee, 0)
        self.assertEqual(deposit_status, "Held")
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT user_id, message
                    FROM notifications
                    WHERE message = 'Your rental of Camera has been marked returned.'
                    """
                ).fetchone(),
                (
                    self.borrower_id,
                    "Your rental of Camera has been marked returned.",
                ),
            )

    def test_rejecting_inspection_notifies_both_students_once(self):
        with self.database_connection() as connection:
            request_id = connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date,
                    status, payment_status, deposit_status, meetup_status, meetup_at
                )
                VALUES (?, ?, '2026-11-08', '2026-11-09', 'Pending',
                        'Unpaid', 'Pending', 'Confirmed', '2026-11-08T09:00')
                """,
                (self.equipment_id, self.borrower_id),
            ).lastrowid

        self.sign_in_as(self.borrower_id)
        url = f"/rentals/{request_id}/reject-inspection"
        data = {"inspection_rejection_reason": "The equipment condition was unsuitable."}
        self.assertEqual(self.client.post(url, data=data).status_code, 302)
        self.assertEqual(self.client.post(url, data=data).status_code, 409)

        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT status, payment_status, deposit_status "
                    "FROM borrowing_requests WHERE id = ?",
                    (request_id,),
                ).fetchone(),
                ("Rejected", "Unpaid", "Pending"),
            )
            notifications = connection.execute(
                "SELECT user_id, link FROM notifications"
            ).fetchall()
        self.assertCountEqual(
            notifications,
            [(self.borrower_id, "/my-rentals"), (self.owner_id, "/requests")],
        )

        message = b"The equipment inspection was rejected. The rental request is closed."
        for student_id in (self.borrower_id, self.owner_id):
            self.sign_in_as(student_id)
            page = self.client.get("/notifications")
            self.assertEqual(page.status_code, 200)
            self.assertEqual(page.data.count(message), 1)

    def test_deposit_requires_paid_pending_request_and_can_only_be_held_once(self):
        with self.database_connection() as connection:
            connection.execute(
                """INSERT INTO borrowing_requests
                   (equipment_id, borrower_id, start_date, end_date,
                    payment_status, deposit_status, status)
                   VALUES (?, ?, '2026-11-08', '2026-11-09',
                           'Unpaid', 'Pending', 'Pending')""",
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)
        self.assertEqual(
            self.client.post(f"/confirm-deposit/{request_id}").status_code, 400
        )
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE borrowing_requests SET payment_status = 'Paid' WHERE id = ?",
                (request_id,),
            )
        self.assertEqual(self.client.post(f"/confirm-deposit/{request_id}").status_code, 409)
        self.sign_in_as(self.borrower_id)
        with self.database_connection() as connection:
            connection.execute(
                "INSERT INTO rental_condition_photos "
                "(borrowing_request_id, uploaded_by, stage, image_path) "
                "VALUES (?, ?, 'pickup', 'fixture.png')",
                (request_id, self.borrower_id),
            )
        self.assertEqual(self.client.post(f"/rentals/{request_id}/report-deposit").status_code, 302)
        self.assertEqual(self.client.post(f"/confirm-deposit/{request_id}").status_code, 403)
        self.sign_in_as(self.owner_id)
        self.assertEqual(
            self.client.post(f"/confirm-deposit/{request_id}").status_code, 302
        )
        self.assertEqual(
            self.client.post(f"/confirm-deposit/{request_id}").status_code, 409
        )
        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT status, deposit_status FROM borrowing_requests WHERE id = ?",
                (request_id,),
            ).fetchone(), ("Pending", "Held"))

    def test_handover_roles_and_replay_are_enforced(self):
        with self.database_connection() as connection:
            connection.execute(
                """INSERT INTO borrowing_requests (
                   equipment_id, borrower_id, start_date, end_date, status,
                   payment_status, deposit_status, awaiting_handover)
                   VALUES (?, ?, '2026-11-07', '2026-11-08',
                           'Approved', 'Paid', 'Held', 1)""",
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute("SELECT last_insert_rowid()").fetchone()[0]
        self.sign_in_as(self.owner_id)
        self.assertEqual(self.client.post(
            f"/rentals/{request_id}/ready-for-handover").status_code, 403)
        self.assertEqual(self.client.post(
            f"/requests/{request_id}/confirm-handover").status_code, 409)
        self.sign_in_as(self.borrower_id)
        self.assertEqual(self.client.post(
            f"/rentals/{request_id}/ready-for-handover").status_code, 302)
        self.assertEqual(self.client.post(
            f"/rentals/{request_id}/ready-for-handover").status_code, 409)
        self.assertEqual(self.client.post(
            f"/requests/{request_id}/confirm-handover").status_code, 403)
        self.sign_in_as(self.owner_id)
        self.assertEqual(self.client.post(
            f"/requests/{request_id}/confirm-handover").status_code, 302)
        self.assertEqual(self.client.post(
            f"/requests/{request_id}/confirm-handover").status_code, 409)
        with self.database_connection() as connection:
            waiting, ready, handed = connection.execute(
                """SELECT awaiting_handover, borrower_ready_at, handed_over_at
                   FROM borrowing_requests WHERE id = ?""", (request_id,)
            ).fetchone()
        self.assertEqual(waiting, 0)
        self.assertIsNotNone(ready)
        self.assertIsNotNone(handed)

    def test_hourly_request_rounds_up_and_requires_one_hour_minimum(self):
        self.sign_in_as(self.borrower_id)
        rental_date = (date.today() + timedelta(days=1)).isoformat()
        with self.database_connection() as connection:
            connection.execute(
                """
                UPDATE equipment
                SET price_unit = 'hour', price = 5,
                    pickup_time_start = '09:00', return_time_end = '18:00'
                WHERE id = ?
                """,
                (self.equipment_id,),
            )

        for end_time, expected_price in (("09:05", 5.0), ("10:01", 10.0)):
            response = self.client.post(
                f"/request-equipment/{self.equipment_id}",
                data={
                    "start_date": rental_date,
                    "end_date": rental_date,
                    "start_time": "09:00",
                    "end_time": end_time,
                },
            )
            self.assertEqual(response.status_code, 302)
            with self.database_connection() as connection:
                self.assertEqual(
                    connection.execute(
                        """
                        SELECT total_price, price_unit, unit_price
                        FROM borrowing_requests
                        ORDER BY id DESC
                        LIMIT 1
                        """
                    ).fetchone(),
                    (expected_price, "hour", 5.0),
                )
                connection.execute("DELETE FROM borrowing_requests")

    def test_hourly_listing_accepts_multiple_non_overlapping_bookings(self):
        self.sign_in_as(self.borrower_id)
        rental_date = (date.today() + timedelta(days=1)).isoformat()
        with self.database_connection() as connection:
            connection.execute(
                """
                UPDATE equipment
                SET price_unit = 'hour', price = 5,
                    pickup_time_start = '09:00', return_time_end = '18:00'
                WHERE id = ?
                """,
                (self.equipment_id,),
            )

        def request_time(start_time, end_time):
            return self.client.post(
                f"/request-equipment/{self.equipment_id}",
                data={
                    "start_date": rental_date,
                    "end_date": rental_date,
                    "start_time": start_time,
                    "end_time": end_time,
                },
            )

        first_response = request_time("09:00", "10:00")
        self.assertEqual(first_response.status_code, 302)

        overlap_response = request_time("09:30", "10:30")
        self.assertEqual(overlap_response.status_code, 409)

        adjacent_response = request_time("10:00", "11:00")
        self.assertEqual(adjacent_response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT COUNT(*) FROM borrowing_requests
                    WHERE equipment_id = ? AND status = 'Pending'
                    """,
                    (self.equipment_id,),
                ).fetchone()[0],
                2,
            )

    def test_daily_listing_accepts_multiple_non_overlapping_bookings(self):
        self.sign_in_as(self.borrower_id)
        first_date = date.today() + timedelta(days=2)
        second_date = first_date + timedelta(days=2)

        first_response = self.client.post(
            f"/request-equipment/{self.equipment_id}",
            data={
                "start_date": first_date.isoformat(),
                "end_date": first_date.isoformat(),
            },
        )
        self.assertEqual(first_response.status_code, 302)

        overlapping_response = self.client.post(
            f"/request-equipment/{self.equipment_id}",
            data={
                "start_date": first_date.isoformat(),
                "end_date": (first_date + timedelta(days=1)).isoformat(),
            },
        )
        self.assertEqual(overlapping_response.status_code, 409)

        non_overlapping_response = self.client.post(
            f"/request-equipment/{self.equipment_id}",
            data={
                "start_date": second_date.isoformat(),
                "end_date": second_date.isoformat(),
            },
        )
        self.assertEqual(non_overlapping_response.status_code, 302)

    def test_borrower_can_request_non_overlapping_time_while_listing_is_booked(self):
        rental_date = (date.today() + timedelta(days=1)).isoformat()
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status
                )
                VALUES (?, ?, ?, ?, 'Approved')
                """,
                (
                    self.equipment_id,
                    self.borrower_id,
                    rental_date,
                    rental_date,
                ),
            )

        self.sign_in_as(self.borrower_id)
        response = self.client.get(f"/equipment/{self.equipment_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="rental-request-form"', response.data)
        self.assertIn(b"does not", response.data)

    def test_listing_pricing_unit_persists_and_displays(self):
        self.sign_in_as(self.owner_id)
        response = self.client.post(
            "/list-item",
            data=self.listing_form_data(price_unit="hour"),
        )
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            listing_id, price_unit = connection.execute(
                """
                SELECT id, price_unit
                FROM equipment
                WHERE item_name = 'Tripod'
                """
            ).fetchone()
        self.assertEqual(price_unit, "hour")
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT pickup_time_start, return_time_end
                    FROM equipment WHERE id = ?
                    """,
                    (listing_id,),
                ).fetchone(),
                ("09:00", "18:00"),
            )

        self.sign_in_as(self.borrower_id)
        response = self.client.get(f"/equipment/{listing_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"per hour", response.data)
        self.assertIn(b"09:00 to 18:00", response.data)
        self.assertIn(b'id="rental-cost-estimate"', response.data)
        self.assertIn(b'data-price-unit="hour"', response.data)
        self.assertIn(b'data-price="10.0"', response.data)
        self.assertIn(b"The security deposit is not included", response.data)
        self.assertIn(b"Listed by Owner", response.data)

        self.sign_in_as(self.owner_id)
        response = self.client.post(
            f"/edit-listing/{listing_id}",
            data=self.listing_form_data(price_unit="day"),
        )
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT price_unit, pickup_time_start, return_time_end
                    FROM equipment WHERE id = ?
                    """,
                    (listing_id,),
                ).fetchone(),
                ("day", None, None),
            )

    def test_hourly_listing_rejects_invalid_or_reversed_time_window(self):
        self.sign_in_as(self.owner_id)
        for pickup_time, return_time in (("", "18:00"), ("18:00", "09:00")):
            with self.subTest(pickup_time=pickup_time, return_time=return_time):
                response = self.client.post(
                    "/list-item",
                    data=self.listing_form_data(
                        price_unit="hour",
                        pickup_time_start=pickup_time,
                        return_time_end=return_time,
                    ),
                )
                self.assertEqual(response.status_code, 400)
                with self.database_connection() as connection:
                    self.assertIsNone(
                        connection.execute(
                            "SELECT id FROM equipment WHERE item_name = 'Tripod'"
                        ).fetchone()
                    )

    def test_hourly_request_must_fit_owner_time_window(self):
        self.sign_in_as(self.borrower_id)
        rental_date = (date.today() + timedelta(days=1)).isoformat()
        with self.database_connection() as connection:
            connection.execute(
                """
                UPDATE equipment
                SET price_unit = 'hour', pickup_time_start = '09:00',
                    return_time_end = '17:00'
                WHERE id = ?
                """,
                (self.equipment_id,),
            )

        for start_time, end_time in (("08:00", "10:00"), ("16:00", "17:05")):
            response = self.client.post(
                f"/request-equipment/{self.equipment_id}",
                data={
                    "start_date": rental_date,
                    "end_date": rental_date,
                    "start_time": start_time,
                    "end_time": end_time,
                },
            )
            self.assertEqual(response.status_code, 400)
            self.assertIn(b"pickup and return window", response.data)

        response = self.client.post(
            f"/request-equipment/{self.equipment_id}",
            data={
                "start_date": rental_date,
                "end_date": rental_date,
                "start_time": "09:00",
                "end_time": "17:00",
            },
        )
        self.assertEqual(response.status_code, 302)

    def test_new_listing_rejects_past_availability_start_date(self):
        self.sign_in_as(self.owner_id)
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        response = self.client.post(
            "/list-item",
            data=self.listing_form_data(
                available_from=yesterday,
                available_until=(date.today() + timedelta(days=30)).isoformat(),
            ),
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Choose today or a future date.", response.data)
        self.assertIn(b'id="available_from_error"', response.data)
        self.assertIn(
            f'value="{yesterday}"'.encode(),
            response.data,
        )
        with self.database_connection() as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT id FROM equipment WHERE item_name = 'Tripod'"
                ).fetchone()
            )

    def test_listing_cannot_be_edited_during_active_rental(self):
        for status in ("Pending", "Approved", "Overdue"):
            with self.subTest(status=status):
                with self.database_connection() as connection:
                    connection.execute(
                        """
                        INSERT INTO borrowing_requests (
                            equipment_id, borrower_id, start_date, end_date, status
                        ) VALUES (?, ?, '2026-11-10', '2026-11-11', ?)
                        """,
                        (self.equipment_id, self.borrower_id, status),
                    )
                    request_id = connection.execute(
                        "SELECT last_insert_rowid()"
                    ).fetchone()[0]
                self.sign_in_as(self.owner_id)
                self.assertEqual(
                    self.client.get(f"/edit-listing/{self.equipment_id}").status_code,
                    409,
                )
                response = self.client.post(
                    f"/edit-listing/{self.equipment_id}",
                    data=self.listing_form_data(item_name="Changed camera"),
                )
                self.assertEqual(response.status_code, 409)
                with self.database_connection() as connection:
                    name = connection.execute(
                        "SELECT item_name FROM equipment WHERE id = ?",
                        (self.equipment_id,),
                    ).fetchone()[0]
                    connection.execute(
                        "DELETE FROM borrowing_requests WHERE id = ?", (request_id,)
                    )
                self.assertEqual(name, "Camera")

    def test_listing_can_be_edited_after_rental_completes(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status
                ) VALUES (?, ?, '2026-11-10', '2026-11-11', 'Completed')
                """,
                (self.equipment_id, self.borrower_id),
            )
        self.sign_in_as(self.owner_id)
        response = self.client.post(
            f"/edit-listing/{self.equipment_id}",
            data=self.listing_form_data(item_name="Updated camera"),
        )
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            name = connection.execute(
                "SELECT item_name FROM equipment WHERE id = ?",
                (self.equipment_id,),
            ).fetchone()[0]
        self.assertEqual(name, "Updated camera")

    def test_edit_listing_rejects_past_availability_start_date(self):
        self.sign_in_as(self.owner_id)
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        response = self.client.post(
            f"/edit-listing/{self.equipment_id}",
            data=self.listing_form_data(
                item_name="Updated camera",
                available_from=yesterday,
                available_until=(date.today() + timedelta(days=30)).isoformat(),
            ),
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Choose today or a future date.", response.data)
        self.assertIn(b'id="available_from_error"', response.data)
        self.assertIn(
            f'value="{yesterday}"'.encode(),
            response.data,
        )
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT item_name FROM equipment WHERE id = ?",
                    (self.equipment_id,),
                ).fetchone()[0],
                "Camera",
            )

    def test_date_pickers_block_past_dates_and_follow_availability(self):
        self.sign_in_as(self.owner_id)
        today = date.today().isoformat()
        available_until = (date.today() + timedelta(days=30)).isoformat()
        with self.database_connection() as connection:
            connection.execute(
                """
                UPDATE equipment
                SET available_from = ?, available_until = ?
                WHERE id = ?
                """,
                (
                    (date.today() - timedelta(days=1)).isoformat(),
                    available_until,
                    self.equipment_id,
                ),
            )

        listing_response = self.client.get("/list-item")
        edit_response = self.client.get(f"/edit-listing/{self.equipment_id}")
        self.sign_in_as(self.borrower_id)
        rental_response = self.client.get(f"/equipment/{self.equipment_id}")

        self.assertRegex(
            listing_response.get_data(as_text=True),
            rf'name="available_from"\s+value=""\s+min="{today}"',
        )
        self.assertRegex(
            edit_response.get_data(as_text=True),
            rf'name="available_from"\s+value="{(date.today() - timedelta(days=1)).isoformat()}"\s+min="{today}"',
        )
        self.assertRegex(
            edit_response.get_data(as_text=True),
            rf'name="available_until"\s+value="{available_until}"\s+min="{today}"',
        )
        self.assertIn(f'min="{today}"'.encode(), rental_response.data)
        self.assertIn(
            f'max="{available_until}"'.encode(),
            rental_response.data,
        )

    def test_hourly_request_rejects_cross_day_and_past_start(self):
        self.sign_in_as(self.borrower_id)
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE equipment SET price_unit = 'hour' WHERE id = ?",
                (self.equipment_id,),
            )

        tomorrow = date.today() + timedelta(days=1)
        response = self.client.post(
            f"/request-equipment/{self.equipment_id}",
            data={
                "start_date": tomorrow.isoformat(),
                "end_date": (tomorrow + timedelta(days=1)).isoformat(),
                "start_time": "23:00",
                "end_time": "01:00",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b'id="end_date_error"', response.data)
        self.assertIn(
            b'aria-invalid="true"',
            response.data,
        )
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM borrowing_requests"
                ).fetchone()[0],
                0,
            )

        yesterday = (date.today() - timedelta(days=1)).isoformat()
        response = self.client.post(
            f"/request-equipment/{self.equipment_id}",
            data={
                "start_date": yesterday,
                "end_date": yesterday,
                "start_time": "09:00",
                "end_time": "10:00",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b'id="start_time_error"', response.data)
        self.assertIn(b'value="09:00"', response.data)

    def test_daily_late_fee_is_daily_rate_times_days_overdue(self):
        from campusshare_routes import china_now

        overdue_days = 2
        return_date = china_now().date() - timedelta(days=overdue_days)
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    payment_status, unit_price
                )
                VALUES (?, ?, ?, ?, 'Approved', 'Paid', 12)
                """,
                (
                    self.equipment_id,
                    self.borrower_id,
                    return_date.isoformat(),
                    return_date.isoformat(),
                ),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)
        response = self.client.post(f"/requests/{request_id}/complete")
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT status, late_fee FROM borrowing_requests WHERE id = ?",
                    (request_id,),
                ).fetchone(),
                ("Completed", 12 * overdue_days),
            )

    def test_unreturned_review_opens_once_after_seven_calendar_days(self):
        with self.database_connection() as connection:
            rental_ids = []
            for days in (6, 7):
                rental_ids.append(connection.execute(
                    """
                    INSERT INTO borrowing_requests (
                        equipment_id, borrower_id, start_date, end_date,
                        status, payment_status, deposit_status
                    )
                    VALUES (?, ?, date('now', '+8 hours', '-14 days'),
                            date('now', '+8 hours', ?), 'Overdue', 'Paid', 'Held')
                    """,
                    (self.equipment_id, self.borrower_id, f"-{days} days"),
                ).lastrowid)

        for _ in range(2):
            self.assertEqual(self.client.get("/").status_code, 200)

        with self.database_connection() as connection:
            rows = connection.execute(
                """
                SELECT unreturned_review_opened_at,
                       unreturned_review_deadline = datetime(unreturned_review_opened_at, '+48 hours'),
                       deposit_status
                FROM borrowing_requests WHERE id IN (?, ?) ORDER BY id
                """,
                rental_ids,
            ).fetchall()
            self.assertEqual(rows[0], (None, None, "Held"))
            self.assertIsNotNone(rows[1][0])
            self.assertEqual(rows[1][1:], (1, "Held"))
            recipients = connection.execute(
                """SELECT user_id FROM notifications
                   WHERE message LIKE 'An administrator review opened%'
                   ORDER BY user_id"""
            ).fetchall()
            self.assertEqual(recipients, sorted([(self.owner_id,), (self.borrower_id,)]))

    def test_unreturned_review_evidence_and_loss_refund(self):
        with self.database_connection() as connection:
            admin_id = connection.execute(
                """INSERT INTO users (name, email, student_id, password, role)
                   VALUES ('Reviewer', 'reviewer@test.example', 'reviewer-loss',
                           'unused', 'admin')"""
            ).lastrowid
            connection.execute("UPDATE users SET role = 'admin' WHERE id = ?", (self.owner_id,))
            rental_id = connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date,
                    status, payment_status, deposit_status
                ) VALUES (?, ?, date('now', '-14 days'), date('now', '-8 days'),
                          'Overdue', 'Paid', 'Held')
                """,
                (self.equipment_id, self.borrower_id),
            ).lastrowid

        evidence_url = f"/rentals/{rental_id}/unreturned-evidence"
        decision_url = f"/admin/rentals/{rental_id}/unreturned-decision"
        refund_url = f"/requests/{rental_id}/report-loss-refund"
        confirm_url = f"/rentals/{rental_id}/confirm-refund"

        self.sign_in_as(self.borrower_id)
        self.assertIn(evidence_url.encode(), self.client.get("/my-rentals").data)
        self.assertEqual(self.client.post(evidence_url, data={"evidence": "Borrower statement"}).status_code, 302)
        self.sign_in_as(self.owner_id)
        owner_page = self.client.get("/requests").data
        self.assertIn(evidence_url.encode(), owner_page)
        self.assertNotIn(b"Borrower statement", owner_page)
        self.assertEqual(self.client.post(evidence_url, data={"evidence": "Owner statement"}).status_code, 302)

        decision = {"decision": "Lost", "reason": "Reviewed both statements", "loss_charge": "12"}
        self.sign_in_as(admin_id)
        self.assertEqual(self.client.post(evidence_url, data={"evidence": "Not a party"}).status_code, 404)
        self.assertEqual(self.client.post(decision_url, data=decision).status_code, 409)
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE borrowing_requests SET unreturned_review_deadline = datetime('now', '-1 minute') WHERE id = ?",
                (rental_id,),
            )

        self.sign_in_as(self.owner_id)
        self.assertEqual(self.client.post(evidence_url, data={"evidence": "Too late"}).status_code, 409)
        self.assertEqual(self.client.post(decision_url, data=decision).status_code, 403)
        self.sign_in_as(admin_id)
        dashboard = self.client.get("/admin").data
        self.assertIn(b"Owner statement", dashboard)
        self.assertIn(b"Borrower statement", dashboard)
        self.assertIn(decision_url.encode(), dashboard)
        self.assertEqual(self.client.post(decision_url, data={**decision, "loss_charge": "21"}).status_code, 400)
        self.assertEqual(self.client.post(decision_url, data=decision).status_code, 302)
        self.assertEqual(self.client.post(decision_url, data=decision).status_code, 409)

        self.sign_in_as(self.owner_id)
        self.assertIn(refund_url.encode(), self.client.get("/requests").data)
        self.assertEqual(self.client.post(refund_url).status_code, 302)
        self.assertEqual(self.client.post(confirm_url).status_code, 409)
        self.sign_in_as(self.borrower_id)
        self.assertIn(confirm_url.encode(), self.client.get("/my-rentals").data)
        self.assertEqual(self.client.post(confirm_url).status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                """
                SELECT status, deposit_status, unreturned_loss_charge,
                       unreturned_refund_amount, unreturned_decided_by
                FROM borrowing_requests WHERE id = ?
                """,
                (rental_id,),
            ).fetchone(), ("Lost", "Settled", 12.0, 8.0, admin_id))

    def test_unreturned_review_can_extend_or_close_a_recorded_return(self):
        with self.database_connection() as connection:
            admin_id = connection.execute(
                """INSERT INTO users (name, email, student_id, password, role)
                   VALUES ('Reviewer', 'reviewer@test.example', 'reviewer-return',
                           'unused', 'admin')"""
            ).lastrowid
            connection.execute(
                "UPDATE equipment SET available_until = date('now', '+30 days') WHERE id = ?",
                (self.equipment_id,),
            )
            rental_id = connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    payment_status, deposit_status, unreturned_review_opened_at,
                    unreturned_review_deadline
                ) VALUES (?, ?, date('now', '-14 days'), date('now', '-8 days'),
                          'Overdue', 'Paid', 'Held', datetime('now', '-3 days'),
                          datetime('now', '-1 day'))
                """,
                (self.equipment_id, self.borrower_id),
            ).lastrowid
            new_end = connection.execute("SELECT date('now', '+5 days')").fetchone()[0]

        url = f"/admin/rentals/{rental_id}/unreturned-decision"
        self.sign_in_as(admin_id)
        self.assertEqual(self.client.post(url, data={"decision": "Returned", "reason": "Returned"}).status_code, 409)
        extension = {
            "decision": "Extended", "reason": "More time agreed", "end_date": new_end,
        }
        with self.database_connection() as connection:
            pending_id = connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status
                ) VALUES (?, ?, ?, ?, 'Pending')
                """,
                (self.equipment_id, self.borrower_id, new_end, new_end),
            ).lastrowid
        self.assertEqual(self.client.post(url, data=extension).status_code, 409)
        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT status, unreturned_decision FROM borrowing_requests WHERE id = ?",
                (rental_id,),
            ).fetchone(), ("Overdue", None))
            connection.execute(
                "UPDATE borrowing_requests SET status = 'Cancelled' WHERE id = ?",
                (pending_id,),
            )
        self.assertEqual(self.client.post(url, data=extension).status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT status, end_date, deposit_status FROM borrowing_requests WHERE id = ?",
                (rental_id,),
            ).fetchone(), ("Approved", new_end, "Held"))
            connection.execute(
                """UPDATE borrowing_requests SET status = 'Overdue',
                   end_date = date('now', '-8 days')
                   WHERE id = ?""", (rental_id,),
            )

        self.sign_in_as(self.owner_id)
        self.assertEqual(self.client.post(f"/requests/{rental_id}/complete").status_code, 302)
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE borrowing_requests SET unreturned_review_deadline = datetime('now', '-1 day') WHERE id = ?",
                (rental_id,),
            )
        self.sign_in_as(admin_id)
        self.assertEqual(self.client.post(url, data={
            "decision": "Returned", "reason": "The owner recorded receipt",
        }).status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT status, unreturned_decision, deposit_status FROM borrowing_requests WHERE id = ?",
                (rental_id,),
            ).fetchone(), ("Completed", "Returned", "Held"))

    def test_unreturned_rental_is_marked_overdue_and_can_be_completed(self):
        from campusshare_routes import china_now

        yesterday = china_now().date() - timedelta(days=1)
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    payment_status, deposit_status, unit_price
                )
                VALUES (?, ?, ?, ?, 'Approved', 'Paid', 'Held', 12)
                """,
                (
                    self.equipment_id,
                    self.borrower_id,
                    yesterday.isoformat(),
                    yesterday.isoformat(),
                ),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]

        self.sign_in_as(self.borrower_id)
        borrower_response = self.client.get("/my-rentals")
        self.assertEqual(borrower_response.status_code, 200)
        self.assertIn(b"Status:</strong>\n                Overdue", borrower_response.data)
        self.assertIn(b"Rental overdue. The agreed return date has passed.", borrower_response.data)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT status FROM borrowing_requests WHERE id = ?",
                    (request_id,),
                ).fetchone()[0],
                "Overdue",
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND message LIKE '%is overdue%'",
                    (self.borrower_id,),
                ).fetchone()[0],
                0,
            )

        from rental_reminders import create_overdue_reminders
        self.assertEqual(create_overdue_reminders(campusshare.DATABASE), 1)

        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT user_id, message
                    FROM notifications
                    WHERE user_id = ?
                      AND message LIKE '%is overdue%'
                    """,
                    (self.borrower_id,),
                ).fetchone(),
                (
                    self.borrower_id,
                    "Your rental of Camera is overdue. Please return it "
                    "as soon as possible.",
                ),
            )

        self.sign_in_as(self.owner_id)
        owner_response = self.client.get("/requests")
        self.assertEqual(owner_response.status_code, 200)
        self.assertIn(b"This rental is overdue.", owner_response.data)
        self.assertIn(
            f"/requests/{request_id}/complete".encode(),
            owner_response.data,
        )

        response = self.client.post(f"/requests/{request_id}/complete")
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT status, late_fee FROM borrowing_requests WHERE id = ?",
                    (request_id,),
                ).fetchone(),
                ("Completed", 12.0),
            )
            self.assertEqual(
                connection.execute(
                    """
                    SELECT COUNT(*) FROM notifications
                    WHERE user_id = ? AND message LIKE '%is overdue%'
                    """,
                    (self.borrower_id,),
                ).fetchone()[0],
                1,
            )

    def test_hourly_late_fee_uses_hourly_rate_once_per_late_day(self):
        yesterday = date(2026, 1, 1)
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE equipment SET price_unit = 'hour' WHERE id = ?",
                (self.equipment_id,),
            )
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date,
                    start_time, end_time, price_unit, unit_price, status,
                    payment_status, total_price
                )
                VALUES (?, ?, ?, ?, '09:00', '23:59', 'hour', 12,
                        'Approved', 'Paid', 12)
                """,
                (
                    self.equipment_id,
                    self.borrower_id,
                    yesterday.isoformat(),
                    yesterday.isoformat(),
                ),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)
        with patch("campusshare_routes.china_now", return_value=datetime(2026, 1, 2, 0, 29)):
            response = self.client.post(f"/requests/{request_id}/complete")
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT status, late_fee FROM borrowing_requests WHERE id = ?",
                    (request_id,),
                ).fetchone(),
                ("Completed", 12.0),
            )

    def test_scheduled_expiry_leaves_paid_and_future_rentals_pending(self):
        with self.database_connection() as connection:
            for start_time, payment_status in (
                ("10:00", "Unpaid"), ("10:00", "Paid"), ("12:00", "Unpaid"),
            ):
                connection.execute(
                    """
                    INSERT INTO borrowing_requests (
                        equipment_id, borrower_id, start_date, end_date,
                        start_time, price_unit, payment_status
                    ) VALUES (?, ?, '2026-11-01', '2026-11-01', ?, 'hour', ?)
                    """,
                    (self.equipment_id, self.borrower_id, start_time, payment_status),
                )
        now = datetime(2026, 11, 1, 11)
        self.assertEqual(expire_unpaid_requests(campusshare.DATABASE, now), 1)
        self.assertEqual(expire_unpaid_requests(campusshare.DATABASE, now), 0)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT status FROM borrowing_requests ORDER BY id"
                ).fetchall(),
                [("Cancelled",), ("Pending",), ("Pending",)],
            )

    def test_only_borrower_can_cancel_an_unpaid_pending_rental(self):
        with self.database_connection() as connection:
            request_id = connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date
                ) VALUES (?, ?, '2026-11-01', '2026-11-02')
                """,
                (self.equipment_id, self.borrower_id),
            ).lastrowid

        url = f"/rentals/{request_id}/cancel"
        self.sign_in_as(self.owner_id)
        self.assertEqual(self.client.post(url).status_code, 409)
        self.sign_in_as(self.borrower_id)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(self.client.post(url).status_code, 409)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT status FROM borrowing_requests WHERE id = ?", (request_id,)
                ).fetchone()[0],
                "Cancelled",
            )

    def test_owner_can_reject_pending_request(self):
        from datetime import timedelta
        self.sign_in_as(self.borrower_id)
        response = self.client.post(
            f"/request-equipment/{self.equipment_id}",
                        data={
                "start_date": (date.today() + timedelta(days=1)).isoformat(),
                "end_date": (date.today() + timedelta(days=2)).isoformat(),
            },
        )
        self.assertEqual(response.status_code, 302)

        with self.database_connection() as connection:
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)
        response = self.client.post(f"/requests/{request_id}/reject")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.get_request(request_id)[0], "Rejected")
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT user_id, message FROM notifications ORDER BY id DESC"
                ).fetchone(),
                (self.borrower_id, "Your request for Camera was rejected."),
            )

    def test_paid_pending_rejection_refunds_payment_and_held_deposit(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date,
                    status, payment_status, deposit_status
                ) VALUES (?, ?, '2026-12-01', '2026-12-02',
                          'Pending', 'Paid', 'Held')
                """,
                (self.equipment_id, self.borrower_id),
            )
            rental_id = connection.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)
        response = self.client.post(f"/requests/{rental_id}/reject")
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT status, payment_status, deposit_status "
                    "FROM borrowing_requests WHERE id = ?", (rental_id,)
                ).fetchone(),
                ("Rejected", "Refund Declared", "Refund Declared"),
            )
            notice = connection.execute(
                "SELECT message FROM notifications WHERE user_id = ? "
                "ORDER BY id DESC LIMIT 1", (self.borrower_id,)
            ).fetchone()[0]
            self.assertIn("reported refunded", notice)

        # Repeated rejection must not issue another refund or notification.
        repeated = self.client.post(f"/requests/{rental_id}/reject")
        self.assertEqual(repeated.status_code, 404)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM notifications WHERE user_id = ?",
                    (self.borrower_id,),
                ).fetchone()[0],
                1,
            )
        confirm_url = f"/rentals/{rental_id}/confirm-refund"
        self.assertEqual(self.client.post(confirm_url).status_code, 409)
        self.sign_in_as(self.borrower_id)
        self.assertIn(confirm_url.encode(), self.client.get("/my-rentals").data)
        self.assertEqual(self.client.post(confirm_url).status_code, 302)
        self.assertEqual(self.client.post(confirm_url).status_code, 409)
        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT payment_status, deposit_status FROM borrowing_requests WHERE id = ?",
                (rental_id,),
            ).fetchone(), ("Refunded", "Refunded"))


    def test_non_owner_cannot_reject_paid_pending_request(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date,
                    status, payment_status, deposit_status
                ) VALUES (?, ?, '2026-12-01', '2026-12-02',
                          'Pending', 'Paid', 'Held')
                """, (self.equipment_id, self.borrower_id),
            )
            rental_id = connection.execute("SELECT last_insert_rowid()").fetchone()[0]
        self.sign_in_as(self.borrower_id)
        response = self.client.post(f"/requests/{rental_id}/reject")
        self.assertEqual(response.status_code, 404)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT status, payment_status, deposit_status "
                    "FROM borrowing_requests WHERE id = ?", (rental_id,)
                ).fetchone(),
                ("Pending", "Paid", "Held"),
            )

    def test_rental_status_routes_reject_disallowed_transitions(self):
        self.sign_in_as(self.owner_id)
        invalid_transitions = {
            "Pending": ("complete",),
            "Approved": ("approve", "reject"),
            "Rejected": ("approve", "reject", "complete"),
            "Completed": ("approve", "reject", "complete"),
            "Overdue": ("approve", "reject"),
        }

        for initial_status, actions in invalid_transitions.items():
            with self.subTest(status=initial_status):
                with self.database_connection() as connection:
                    connection.execute(
                        """
                        INSERT INTO borrowing_requests (
                            equipment_id, borrower_id, start_date, end_date,
                            status, payment_status
                        )
                        VALUES (?, ?, '2026-11-01', '2026-11-02', ?, 'Paid')
                        """,
                        (self.equipment_id, self.borrower_id, initial_status),
                    )
                    request_id = connection.execute(
                        "SELECT last_insert_rowid()"
                    ).fetchone()[0]
                    if initial_status == "Approved":
                        connection.execute(
                            "UPDATE borrowing_requests SET start_date = ?, end_date = ? WHERE id = ?",
                            (
                                (date.today() + timedelta(days=1)).isoformat(),
                                (date.today() + timedelta(days=2)).isoformat(),
                                request_id,
                            ),
                        )
                for action in actions:
                    with self.subTest(action=action):
                        response = self.client.post(
                            f"/requests/{request_id}/{action}"
                        )

                        expected_status = 409 if action == "approve" else 404
                        self.assertEqual(response.status_code, expected_status)

                        self.assertEqual(self.get_request(request_id)[0], initial_status)

                with self.database_connection() as connection:
                    connection.execute(
                        "DELETE FROM borrowing_requests WHERE id = ?",
                        (request_id,),
                    )

    def test_only_borrower_can_pay_completed_late_fee(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date,
                    status, late_fee, late_fee_status
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02',
                        'Completed', 24, 'Unpaid')
                """,
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)
        response = self.client.post(f"/pay-late-fee/{request_id}")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.get_request(request_id)[3], "Unpaid")

        self.sign_in_as(self.borrower_id)
        response = self.client.post(f"/pay-late-fee/{request_id}")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.get_request(request_id)[3], "Declared")

        confirm_url = f"/requests/{request_id}/confirm-late-fee"
        self.assertEqual(self.client.post(confirm_url).status_code, 409)
        self.sign_in_as(self.owner_id)
        self.assertIn(confirm_url.encode(), self.client.get("/requests").data)
        self.assertEqual(self.client.post(confirm_url).status_code, 302)
        self.assertEqual(self.client.post(confirm_url).status_code, 409)
        self.assertEqual(self.get_request(request_id)[3], "Paid")

    def test_forgot_password_rejects_missing_blank_and_oversized_email(self):
        with patch("campusshare_routes.send_password_reset_email") as send:
            for data in ({}, {"email": "   "}, {"email": "a" * 255}):
                with self.subTest(data=data):
                    response = self.client.post("/forgot-password", data=data)
                    self.assertEqual(response.status_code, 400)
                    self.assertIn(b"Enter a valid email address", response.data)
                    self.assertIn(b"error-container", response.data)
            send.assert_not_called()

    def test_registration_and_chat_reject_missing_fields_with_styled_errors(self):
        response = self.client.post("/register", data={})
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Complete all registration fields", response.data)
        self.assertIn(b"error-container", response.data)

        self.sign_in_as(self.borrower_id)
        for data in ({}, {"message": " "}, {"message": "x" * 1001}):
            with self.subTest(data=data):
                response = self.client.post(f"/chat/{self.owner_id}", data=data)
                self.assertEqual(response.status_code, 400)
                self.assertIn(b"error-container", response.data)
        with self.database_connection() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 0)

    def test_forgot_password_handles_unknown_and_registered_emails(self):
        with patch("campusshare_routes.send_password_reset_email") as send_email:
            response = self.client.post(
                "/forgot-password",
                data={"email": "unknown@test.example"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"For privacy", response.data)
            send_email.assert_not_called()

            response = self.client.post(
                "/forgot-password",
                data={"email": "borrower@test.example"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"For privacy", response.data)
        send_email.assert_called_once()
        recipient, reset_url = send_email.call_args.args
        self.assertEqual(recipient, "borrower@test.example")
        self.assertIn("/reset-password/", reset_url)

    def test_password_reset_link_can_only_be_used_once(self):
        with self.database_connection() as connection:
            original_hash = connection.execute(
                "SELECT password FROM users WHERE email = ?",
                ("borrower@test.example",),
            ).fetchone()[0]

        with patch("campusshare_routes.send_password_reset_email") as send_email:
            response = self.client.post(
                "/forgot-password",
                data={"email": "borrower@test.example"},
            )

        self.assertEqual(response.status_code, 200)
        send_email.assert_called_once()

        reset_url = send_email.call_args.args[1]
        token = reset_url.rsplit("/", 1)[-1]
        reset_path = f"/reset-password/{token}"

        # The unused link must work.
        response = self.client.get(reset_path)
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            reset_path,
            data={
                "password": "CampusReset2026!Secure",
                "confirm_password": "CampusReset2026!Secure",
            },
        )
        self.assertEqual(response.status_code, 302)

        with self.database_connection() as connection:
            updated_hash = connection.execute(
                "SELECT password FROM users WHERE email = ?",
                ("borrower@test.example",),
            ).fetchone()[0]

        self.assertNotEqual(original_hash, updated_hash)

        # A used link must be rejected.
        response = self.client.get(reset_path)
        self.assertEqual(response.status_code, 400)

        response = self.client.post(
            reset_path,
            data={
                "password": "AnotherCampusReset2026!",
                "confirm_password": "AnotherCampusReset2026!",
            },
        )
        self.assertEqual(response.status_code, 400)

        # Reusing the link must not change the password.
        with self.database_connection() as connection:
            final_hash = connection.execute(
                "SELECT password FROM users WHERE email = ?",
                ("borrower@test.example",),
            ).fetchone()[0]

        self.assertEqual(final_hash, updated_hash)
    def test_invalid_password_reset_link_is_rejected(self):
        response = self.client.get(
            "/reset-password/not-a-valid-token"
        )
        self.assertEqual(response.status_code, 400)

        response = self.client.post(
            "/reset-password/not-a-valid-token",
            data={
                "password": "NewSecurePassword123!",
                "confirm_password": "NewSecurePassword123!",
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_expired_password_reset_link_is_rejected(self):
        from campusshare_routes import serializer

        # Create a reset link with an old timestamp.
        with patch("itsdangerous.timed.time.time", return_value=1600000000):
            token = serializer.dumps(
                {
                    "email": "borrower@test.example",
                    "password_fingerprint": "expired-test",
                },
                salt="password-reset-salt",
            )

        response = self.client.get(f"/reset-password/{token}")
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"expired", response.data.lower())

        response = self.client.post(
            f"/reset-password/{token}",
            data={
                "password": "NewSecurePassword123!",
                "confirm_password": "NewSecurePassword123!",
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_password_reset_rejects_competing_password_change(self):
        with patch("campusshare_routes.send_password_reset_email") as send_email:
            response = self.client.post(
                "/forgot-password",
                data={"email": "borrower@test.example"},
            )

        self.assertEqual(response.status_code, 200)
        send_email.assert_called_once()

        token = send_email.call_args.args[1].rsplit("/", 1)[-1]
        reset_path = f"/reset-password/{token}"

        competing_hash = generate_password_hash("OtherSecurePassword2026!")
        requested_hash = generate_password_hash("CampusReset2026!Secure")

        def change_password_before_save(password):
            with self.database_connection() as connection:
                connection.execute(
                    "UPDATE users SET password = ? WHERE email = ?",
                    (competing_hash, "borrower@test.example"),
                )
            return requested_hash

        with patch(
            "campusshare_routes.generate_password_hash",
            side_effect=change_password_before_save,
        ):
            response = self.client.post(
                reset_path,
                data={
                    "password": "CampusReset2026!Secure",
                    "confirm_password": "CampusReset2026!Secure",
                },
            )

        self.assertEqual(response.status_code, 400)

        with self.database_connection() as connection:
            final_hash = connection.execute(
                "SELECT password FROM users WHERE email = ?",
                ("borrower@test.example",),
            ).fetchone()[0]

        self.assertEqual(final_hash, competing_hash)
        self.assertNotEqual(final_hash, requested_hash)
        self.assertEqual(self.client.get(reset_path).status_code, 400)

    def test_registration_email_failure_preserves_unverified_account(self):
        with patch("campusshare_routes.send_verification_email", side_effect=OSError("mail unavailable")) as send:
            response = self.client.post(
                "/register",
                data={
                    "name": "Mail Test",
                    "email": "mail-test@buaa.edu.cn",
                    "student_id": "mail-outage-test",
                    "password": "A-secure-password-123",
                    "confirm_password": "A-secure-password-123",
                },
                follow_redirects=True,
            )
        send.assert_called_once()
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Your account was created, but the verification email could not be sent.", response.data)
        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT email_verified FROM users WHERE email = ?",
                ("mail-test@buaa.edu.cn",),
            ).fetchone(), (0,))

    def test_registration_requires_verification_before_login(self):
        with patch("campusshare_routes.send_verification_email") as send_email:
            response = self.client.post(
                "/register",
                data={
                    "name": "New Student",
                    "email": "new@buaa.edu.cn",
                    "student_id": "new-student",
                    "password": "A-secure-password-123",
                    "confirm_password": "A-secure-password-123",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("verification=sent", response.headers["Location"])
        send_email.assert_called_once()
        recipient, verification_url = send_email.call_args.args
        self.assertEqual(recipient, "new@buaa.edu.cn")
        token = verification_url.rsplit("/", 1)[-1]

        with self.database_connection() as connection:
            user_id, is_verified = connection.execute(
                """
                SELECT id, email_verified
                FROM users WHERE email = 'new@buaa.edu.cn'
                """
            ).fetchone()
        self.assertEqual(is_verified, 0)

        response = self.client.post(
            "/login",
            data={
                "email": "new@buaa.edu.cn",
                "password": "A-secure-password-123",
            },
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn(b"Verify your email", response.data)

        response = self.client.get(f"/verify-email/{token}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Confirm email", response.data)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT email_verified FROM users WHERE id = ?",
                    (user_id,),
                ).fetchone()[0],
                0,
            )

        csrf_token = re.search(
            rb'name="csrf_token" value="([^"]+)"',
            response.data,
        ).group(1).decode()
        campusshare.app.config["WTF_CSRF_ENABLED"] = True
        response = self.client.post(f"/verify-email/{token}")
        self.assertEqual(response.status_code, 400)
        response = self.client.post(
            f"/verify-email/{token}",
            data={"csrf_token": csrf_token},
        )
        campusshare.app.config["WTF_CSRF_ENABLED"] = False
        self.assertEqual(response.status_code, 302)
        self.assertIn("verified=1", response.headers["Location"])
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT email_verified FROM users WHERE id = ?",
                    (user_id,),
                ).fetchone()[0],
                1,
            )

        response = self.client.post(
            "/login",
            data={
                "email": "new@buaa.edu.cn",
                "password": "A-secure-password-123",
            },
        )
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as user_session:
            self.assertEqual(user_session["user_id"], user_id)

    def test_registration_reports_when_verification_email_cannot_be_sent(self):
        verification_link = (
            "https://campusshare.test/verify-email/verification-secret-value"
        )
        with patch(
            "campusshare_routes.send_verification_email",
            side_effect=RuntimeError(
                f"Could not deliver {verification_link}: SMTP settings are missing"
            ),
        ), self.assertLogs("app", level="ERROR") as captured_logs:
            response = self.client.post(
                "/register",
                data={
                    "name": "New Student",
                    "email": "new@buaa.edu.cn",
                    "student_id": "new-student",
                    "password": "A-secure-password-123",
                    "confirm_password": "A-secure-password-123",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("verification=failed", response.headers["Location"])
        self.assertTrue(
            any(
                "Could not send an email verification message" in line
                for line in captured_logs.output
            )
        )
        joined_logs = "\n".join(captured_logs.output)
        self.assertNotIn("verification-secret-value", joined_logs)
        self.assertNotIn(verification_link, joined_logs)

    def test_listing_photo_upload_rejects_files_over_five_megabytes(self):
        self.sign_in_as(self.owner_id)

        response = self.client.post(
            "/list-item",
            data=self.listing_form_data(
                image=(
                    io.BytesIO(
                        b"\x89PNG\r\n\x1a\n" + b"x" * (5 * 1024 * 1024)
                    ),
                    "large.png",
                )
            ),
            content_type="multipart/form-data",
            headers={"Referer": "https://example.invalid/"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(
            b"Image must be 5 MB or smaller.",
            response.data,
        )
        self.assertIn(b'href="/"', response.data)
        self.assertNotIn(b"example.invalid", response.data)

    def test_resend_verification_response_does_not_disclose_account_status(self):
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE users SET email_verified = 0 WHERE id = ?",
                (self.borrower_id,),
            )

        with patch("campusshare_routes.send_verification_email") as send_email:
            unverified_response = self.client.post(
                "/resend-verification",
                data={"email": "borrower@test.example"},
            )
            verified_response = self.client.post(
                "/resend-verification",
                data={"email": "owner@test.example"},
            )

        self.assertEqual(unverified_response.status_code, 200)
        self.assertEqual(unverified_response.data, verified_response.data)
        send_email.assert_called_once()

    def test_verification_resends_are_limited_per_email_and_ip(self):
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE users SET email_verified = 0 WHERE id = ?",
                (self.borrower_id,),
            )

        with patch("campusshare_routes.send_verification_email") as send_email:
            responses = [
                self.client.post(
                    "/resend-verification",
                    data={"email": "borrower@test.example"},
                )
                for _ in range(4)
            ]

        self.assertTrue(all(response.status_code == 200 for response in responses))
        self.assertTrue(
            all(response.data == responses[0].data for response in responses)
        )
        self.assertEqual(send_email.call_count, 3)

    def test_verification_resends_limited_across_different_ips(self):
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE users SET email_verified = 0 WHERE id = ?",
                (self.borrower_id,),
            )

        with patch("campusshare_routes.send_verification_email") as send_email:
            for number in range(4):
                response = self.client.post(
                    "/resend-verification",
                    data={"email": "borrower@test.example"},
                    environ_overrides={
                        "REMOTE_ADDR": f"192.0.2.{number + 1}"
                    },
                )
                self.assertEqual(response.status_code, 200)

        self.assertEqual(send_email.call_count, 3)


    def test_verification_resends_limited_across_different_emails(self):
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE users SET email_verified = 0 WHERE id = ?",
                (self.borrower_id,),
            )

        with patch("campusshare_routes.send_verification_email") as send_email:
            for email in (
                "first@test.example",
                "second@test.example",
                "third@test.example",
                "borrower@test.example",
            ):
                response = self.client.post(
                    "/resend-verification",
                    data={"email": email},
                    environ_overrides={"REMOTE_ADDR": "192.0.2.10"},
                )
                self.assertEqual(response.status_code, 200)

            send_email.assert_not_called()

    def test_verification_resend_limit_expires_after_one_hour(self):
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE users SET email_verified = 0 WHERE id = ?",
                (self.borrower_id,),
            )

        with patch("campusshare_routes.send_verification_email") as send_email:
            for _ in range(4):
                self.client.post(
                    "/resend-verification",
                    data={"email": "borrower@test.example"},
                )

            self.assertEqual(send_email.call_count, 3)

            with self.database_connection() as connection:
                connection.execute(
                    """
                    UPDATE verification_email_attempts
                    SET attempted_at = datetime('now', '-59 minutes')
                    """
                )

            self.client.post(
                "/resend-verification",
                data={"email": "borrower@test.example"},
            )
            self.assertEqual(send_email.call_count, 3)

            with self.database_connection() as connection:
                connection.execute(
                    """
                    UPDATE verification_email_attempts
                    SET attempted_at = datetime('now', '-61 minutes')
                    """
                )

            response = self.client.post(
                "/resend-verification",
                data={"email": "borrower@test.example"},
            )

            self.assertEqual(response.status_code, 200)
            self.assertEqual(send_email.call_count, 4)

    def test_verification_email_and_ip_limits_are_independent(self):
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE users SET email_verified = 0 WHERE id = ?",
                (self.borrower_id,),
            )

        with patch("campusshare_routes.send_verification_email") as send_email:
            for ip in ("192.0.2.1", "192.0.2.2"):
                self.client.post(
                    "/resend-verification",
                    data={"email": "borrower@test.example"},
                    environ_overrides={"REMOTE_ADDR": ip},
                )

            self.client.post(
                "/resend-verification",
                data={"email": "another@test.example"},
                environ_overrides={"REMOTE_ADDR": "192.0.2.3"},
            )

            response = self.client.post(
                "/resend-verification",
                data={"email": "borrower@test.example"},
                environ_overrides={"REMOTE_ADDR": "192.0.2.3"},
            )

            self.assertEqual(response.status_code, 200)
            self.assertEqual(send_email.call_count, 3)

    def test_login_throttles_repeated_failures_and_clears_after_success(self):

        login_data = {
            "email": "borrower@test.example",
            "password": "incorrect-password",
        }
        for index in range(5):
            response = self.client.post(
                "/login",
                data=login_data,
                environ_overrides={"REMOTE_ADDR": f"192.0.2.{index + 1}"},
            )
            self.assertEqual(response.status_code, 401)

        response = self.client.post("/login", data=login_data)
        self.assertEqual(response.status_code, 429)

        with self.database_connection() as connection:
            connection.execute(
                "UPDATE login_attempts SET attempted_at = datetime('now', '-14 minutes')"
            )

        response = self.client.post("/login", data=login_data)
        self.assertEqual(response.status_code, 429)

        with self.database_connection() as connection:
            connection.execute(
                "UPDATE login_attempts SET attempted_at = datetime('now', '-16 minutes')"
            )

        response = self.client.post(
            "/login",
            data={
                "email": "borrower@test.example",
                "password": "test-password-long",
            },
        )
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM login_attempts"
                ).fetchone()[0],
                0,
            )

    def test_security_relevant_actions_are_logged_without_credentials(self):
        with self.assertLogs("app", level="INFO") as captured_logs:
            failed_login = self.client.post(
                "/login",
                data={
                    "email": "borrower@test.example",
                    "password": "wrong-secret-password",
                },
            )
            self.assertEqual(failed_login.status_code, 401)

            self.sign_in_as(self.borrower_id)
            request_response = self.client.post(
                f"/request-equipment/{self.equipment_id}",
                                data={
                    "start_date": (date.today() + timedelta(days=1)).isoformat(),
                    "end_date": (date.today() + timedelta(days=2)).isoformat(),
                },
            )
            self.assertEqual(request_response.status_code, 302)
            with self.database_connection() as connection:
                request_id = connection.execute(
                    "SELECT id FROM borrowing_requests ORDER BY id DESC LIMIT 1"
                ).fetchone()[0]

            self.sign_in_as(self.owner_id)

            # Prepare the rental for handover in the test database
            with self.database_connection() as connection:
                connection.execute(
                    """
                    UPDATE borrowing_requests
                    SET payment_status = 'Paid',
                        meetup_status = 'Confirmed',
                        meetup_owner_verified_at = CURRENT_TIMESTAMP,
                        meetup_borrower_verified_at = CURRENT_TIMESTAMP,
                        inspection_rejected_at = NULL
                    WHERE id = ?
                    """,
                    (request_id,),
                )

            with self.database_connection() as connection:
                connection.execute(
                    "INSERT INTO rental_condition_photos "
                    "(borrowing_request_id, uploaded_by, stage, image_path) "
                    "VALUES (?, ?, 'pickup', 'fixture.png')",
                    (request_id, self.borrower_id),
                )
            self.sign_in_as(self.borrower_id)
            self.assertEqual(self.client.post(f"/rentals/{request_id}/report-deposit").status_code, 302)
            self.sign_in_as(self.owner_id)
            deposit_response = self.client.post(
                f"/confirm-deposit/{request_id}"
            )
            self.assertEqual(deposit_response.status_code, 302)

            approval_response = self.client.post(
                f"/requests/{request_id}/approve"
            )
            self.assertEqual(approval_response.status_code, 302)
            self.sign_in_as(self.borrower_id)
            self.assertEqual(self.client.post(
                f"/rentals/{request_id}/ready-for-handover").status_code, 302)
            self.sign_in_as(self.owner_id)
            self.assertEqual(self.client.post(
                f"/requests/{request_id}/confirm-handover").status_code, 302)
            with self.database_connection() as connection:
                connection.execute(
                    """
                    UPDATE borrowing_requests
                    SET status = 'Completed'
                    WHERE id = ?
                    """,
                    (request_id,),
                )

            damage_response = self.client.post(
                f"/damage-status/{request_id}/damaged",
                data={
                    "damage_report": "A cracked panel",
                    "damage_charge": "10",
                },
            )
            self.assertEqual(damage_response.status_code, 302)
            self.sign_in_as(self.borrower_id)
            dispute_response = self.client.post(
                f"/damage-dispute/{request_id}",
                data={"dispute_reason": "The damage was pre-existing."},
            )
            self.assertEqual(dispute_response.status_code, 302)
            with self.database_connection() as connection:
                admin_id = connection.execute(
                    """
                    INSERT INTO users (name, email, student_id, password, role)
                    VALUES ('Security Reviewer', 'security-reviewer@test.example',
                            'security-reviewer-1', 'unused', 'admin')
                    """
                ).lastrowid

            self.sign_in_as(admin_id)
            resolution_response = self.client.post(
                f"/damage-dispute/{request_id}/resolve",
                data={"resolution": "revise", "damage_charge": "5"},
            )
            self.assertEqual(resolution_response.status_code, 302)

            self.sign_in_as(self.owner_id)
            with self.database_connection() as connection:
                connection.execute(
                    """
                    UPDATE borrowing_requests
                    SET damage_reported_at = datetime('now', '-49 hours')
                    WHERE id = ?
                    """,
                    (request_id,),
                )
                connection.execute(
                    """
                    INSERT INTO borrowing_requests (
                        equipment_id, borrower_id, start_date, end_date, status,
                        payment_status, deposit_status, damage_status
                    )
                    VALUES (?, ?, '2026-11-03', '2026-11-04', 'Completed',
                            'Paid', 'Held', 'Good Condition')
                    """,
                    (self.equipment_id, self.borrower_id),
                )
                refund_request_id = connection.execute(
                    "SELECT id FROM borrowing_requests ORDER BY id DESC LIMIT 1"
                ).fetchone()[0]

            settlement_response = self.client.post(
                f"/settle-damage/{request_id}"
            )
            self.assertEqual(settlement_response.status_code, 302)
            refund_response = self.client.post(
                f"/refund-deposit/{refund_request_id}"
            )
            self.assertEqual(refund_response.status_code, 302)

        logs = "\n".join(captured_logs.output)
        for event in (
            "login_failed",
            "rental_handover_confirmed",
            "deposit_held",
            "damage_assessed",
            "damage_dispute_opened",
            "damage_dispute_resolved",
            "deposit_settled_for_damage",
            "deposit_refunded",
        ):
            self.assertIn(f"event={event}", logs)
        self.assertIn(f"actor_id={self.owner_id}", logs)
        self.assertIn(f"request_id={request_id}", logs)
        self.assertNotIn("borrower@test.example", logs)
        self.assertNotIn("wrong-secret-password", logs)
        self.assertNotIn("A cracked panel", logs)
        self.assertNotIn("The damage was pre-existing", logs)

    def test_login_session_timeout_and_cookie_security_attributes(self):
        response = self.client.post(
            "/login",
            data={
                "email": "borrower@test.example",
                "password": "test-password-long",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            campusshare.app.config["PERMANENT_SESSION_LIFETIME"],
            timedelta(minutes=30),
        )
        with self.client.session_transaction() as user_session:
            self.assertTrue(user_session.permanent)

        cookie = response.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        self.assertNotIn("Secure", cookie)
        self.assertIn("Expires=", cookie)

        secure_client = campusshare.app.test_client()
        secure_response = secure_client.post(
            "/login",
            base_url="https://localhost",
            data={
                "email": "borrower@test.example",
                "password": "test-password-long",
            },
        )
        self.assertEqual(secure_response.status_code, 302)
        self.assertIn("Secure", secure_response.headers["Set-Cookie"])

    def test_production_redirects_http_to_https_and_adds_hsts(self):
        with patch.dict(
            campusshare.app.config,
            {"CAMPUSSHARE_ENV": "production"},
        ):
            response = self.client.get(
                "/",
                base_url="http://campusshare.example",
            )
            self.assertEqual(response.status_code, 308)
            self.assertEqual(
                response.headers["Location"],
                "https://campusshare.example/",
            )

            secure_response = self.client.get(
                "/",
                base_url="https://campusshare.example",
            )
            self.assertEqual(secure_response.status_code, 200)
            self.assertEqual(
                secure_response.headers["Strict-Transport-Security"],
                "max-age=31536000",
            )

    def test_logout_requires_csrf_and_does_not_mutate_on_get(self):
        campusshare.app.config["WTF_CSRF_ENABLED"] = True
        self.addCleanup(
            campusshare.app.config.__setitem__,
            "WTF_CSRF_ENABLED",
            False,
        )

        method_response = self.client.get("/logout")
        self.assertEqual(method_response.status_code, 405)
        self.assertIn(b"error-container", method_response.data)
        self.assertIn(b"Method not allowed", method_response.data)
        response = self.client.post("/logout")
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"error-container", response.data)

    def test_passwords_reject_common_values_and_accept_eight_characters(self):
        registration = {
            "name": "New Student",
            "email": "new@buaa.edu.cn",
            "student_id": "new-student",
            "password": "Password123!",
            "confirm_password": "Password123!",
        }
        response = self.client.post("/register", data=registration)
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"not commonly used", response.data)

        registration["password"] = "Campus8!"
        registration["confirm_password"] = "Campus8!"
        with patch("campusshare_routes.send_verification_email"):
            response = self.client.post("/register", data=registration)

        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            stored_password, stored_role = connection.execute(
                "SELECT password, role FROM users WHERE email = ?",
                ("new@buaa.edu.cn",),
            ).fetchone()
        self.assertNotEqual(stored_password, "Campus8!")
        self.assertTrue(check_password_hash(stored_password, "Campus8!"))
        self.assertEqual(stored_role, "user")

    def test_configured_admin_email_promotes_existing_account(self):
        with patch.dict(
            campusshare.app.config,
            {"ADMIN_EMAILS": frozenset({"owner@test.example"})},
        ):
            campusshare.init_db()
            with self.database_connection() as connection:
                role = connection.execute(
                    "SELECT role FROM users WHERE id = ?",
                    (self.owner_id,),
                ).fetchone()[0]
            self.assertEqual(role, "admin")

            self.sign_in_as(self.owner_id)
            response = self.client.get("/admin")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Administrator tools", response.data)

    def test_removing_allowlist_entry_does_not_revoke_stored_admin_role(self):
        with patch.dict(
            campusshare.app.config,
            {"ADMIN_EMAILS": frozenset({"owner@test.example"})},
        ):
            campusshare.init_db()

        with patch.dict(campusshare.app.config, {"ADMIN_EMAILS": frozenset()}):
            campusshare.init_db()
            self.sign_in_as(self.owner_id)
            self.assertEqual(self.client.get("/admin").status_code, 200)
            self.sign_in_as(self.borrower_id)
            self.assertEqual(self.client.get("/admin").status_code, 403)

    def test_administrator_cannot_suspend_another_admin_or_themselves(self):
        with self.database_connection() as connection:
            connection.execute("UPDATE users SET role = 'admin'")

        self.sign_in_as(self.owner_id)
        for user_id in (self.owner_id, self.borrower_id):
            with self.subTest(user_id=user_id):
                response = self.client.post(
                    f"/admin/users/{user_id}/suspension",
                    data={"action": "suspend"},
                )
                self.assertEqual(response.status_code, 403)

        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM users WHERE suspended = 1"
                ).fetchone()[0],
                0,
            )

    def test_other_users_public_pages_show_names_not_emails_or_student_ids(self):
        owner_email = "private-owner-contact@buaa.edu.cn"
        owner_student_id = "private-owner-student-id"
        borrower_email = "private-borrower-contact@buaa.edu.cn"
        borrower_student_id = "private-borrower-student-id"
        with self.database_connection() as connection:
            connection.execute(
                """
                UPDATE users SET email = ?, student_id = ?, role = 'admin'
                WHERE id = ?
                """,
                (owner_email, owner_student_id, self.owner_id),
            )
            connection.execute(
                "UPDATE users SET email = ?, student_id = ? WHERE id = ?",
                (borrower_email, borrower_student_id, self.borrower_id),
            )

        self.sign_in_as(self.owner_id)
        responses = [
            self.client.get("/students"),
            self.client.get("/browse"),
            self.client.get(f"/equipment/{self.equipment_id}"),
            self.client.get(f"/chat/{self.borrower_id}"),
            self.client.get("/admin"),
        ]

        self.assertTrue(all(response.status_code == 200 for response in responses))
        rendered_pages = b"\n".join(response.data for response in responses)
        self.assertIn(b"Owner", rendered_pages)
        self.assertIn(b"Borrower", rendered_pages)
        for private_value in (
            owner_email,
            owner_student_id,
            borrower_email,
            borrower_student_id,
        ):
            self.assertNotIn(private_value.encode(), rendered_pages)

    def test_allowlisted_registration_receives_admin_role(self):
        with patch.dict(
            campusshare.app.config,
            {"ADMIN_EMAILS": frozenset({"trusted@buaa.edu.cn"})},
        ), patch("campusshare_routes.send_verification_email"):
            response = self.client.post(
                "/register",
                data={
                    "name": "Trusted Administrator",
                    "email": "trusted@buaa.edu.cn",
                    "student_id": "trusted-admin",
                    "password": "TrustedCampus8!",
                    "confirm_password": "TrustedCampus8!",
                    "role": "user",
                },
            )

        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT role, email_verified FROM users WHERE email = ?",
                    ("trusted@buaa.edu.cn",),
                ).fetchone(),
                ("admin", 0),
            )

    def test_admin_can_remove_listing_without_deleting_rental_history(self):
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE users SET role = 'admin' WHERE id = ?",
                (self.owner_id,),
            )
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    payment_status, total_price
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02',
                        'Completed', 'Paid', 24)
                """,
                (self.equipment_id, self.borrower_id),
            )

        self.sign_in_as(self.borrower_id)
        response = self.client.post(
            f"/admin/listings/{self.equipment_id}/remove"
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            self.client.get("/admin").status_code,
            403,
        )

        self.sign_in_as(self.owner_id)

        response = self.client.post(
            f"/admin/listings/{self.equipment_id}/remove"
        )
        self.assertEqual(response.status_code, 400)

        response = self.client.post(
            f"/admin/listings/{self.equipment_id}/remove",
            data={"removal_reason": "Equipment is unsafe for students"},
        )
        self.assertEqual(response.status_code, 302)

        with self.database_connection() as connection:
            activity = connection.execute(
                """
                SELECT admin_id, action, target_type, target_id, details
                FROM admin_activity_logs
                WHERE action = 'remove_listing' AND target_id = ?
                """,
                (self.equipment_id,),
            ).fetchone()

            self.assertEqual(
                activity,
                (
                    self.owner_id,
                    "remove_listing",
                    "equipment",
                    self.equipment_id,
                    "Equipment is unsafe for students",
                ),
            )

            self.assertEqual(
                connection.execute(
                    "SELECT is_removed FROM equipment WHERE id = ?",
                    (self.equipment_id,),
                ).fetchone()[0],
                1,
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM borrowing_requests WHERE equipment_id = ?",
                    (self.equipment_id,),
                ).fetchone()[0],
                1,
            )
        admin_dashboard_response = self.client.get("/admin")
        self.assertEqual(admin_dashboard_response.status_code, 200)
        self.assertIn(
            b"Recent Administrator Activities",
            admin_dashboard_response.data,
        )
        self.assertIn(
            b"remove_listing",
            admin_dashboard_response.data,
        )
        self.assertIn(
            b"Equipment is unsafe for students",
            admin_dashboard_response.data,
        )
        self.assertEqual(
            self.client.get(f"/equipment/{self.equipment_id}").status_code,
            404,
        )
        self.sign_in_as(self.borrower_id)
        response = self.client.post(
            f"/request-equipment/{self.equipment_id}",
                        data={
                "start_date": (date.today() + timedelta(days=1)).isoformat(),
                "end_date": (date.today() + timedelta(days=2)).isoformat(),
            },
        )
        self.assertEqual(response.status_code, 404)

    def test_admin_suspension_ends_existing_sessions_and_blocks_login(self):
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE users SET role = 'admin' WHERE id = ?",
                (self.owner_id,),
            )

        user_client = campusshare.app.test_client()
        with user_client.session_transaction() as user_session:
            user_session["user_id"] = self.borrower_id
            user_session["user_name"] = "Borrower"

        self.sign_in_as(self.owner_id)
        response = self.client.post(
            f"/admin/users/{self.borrower_id}/suspension",
            data={"action": "suspend"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(user_client.get("/dashboard").status_code, 302)
        response = user_client.post(
            "/login",
            data={
                "email": "borrower@test.example",
                "password": "test-password-long",
            },
        )
        self.assertEqual(response.status_code, 403)

        response = self.client.post(
            f"/admin/users/{self.borrower_id}/suspension",
            data={"action": "restore"},
        )
        self.assertEqual(response.status_code, 302)
        response = user_client.post(
            "/login",
            data={
                "email": "borrower@test.example",
                "password": "test-password-long",
            },
        )
        self.assertEqual(response.status_code, 302)

        response = self.client.post(
            f"/admin/users/{self.owner_id}/suspension",
            data={"action": "suspend"},
        )
        self.assertEqual(response.status_code, 403)
    def test_rental_inspection_photo_formats_and_size_limit(self):
        from PIL import Image

        with self.database_connection() as connection:
            request_id = connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date,
                    end_date, status, meetup_status,
                    meetup_at, payment_status, deposit_status
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02',
                        'Pending', 'Confirmed',
                        '2026-11-01T10:00', 'Paid', 'Pending')
                """,
                (self.equipment_id, self.borrower_id),
            ).lastrowid

        self.sign_in_as(self.borrower_id)
        url = f"/rentals/{request_id}/inspection-photo"

        with patch.object(
            campusshare.app, "instance_path", self.temp_dir.name
        ):
            for image_format, extension in [
                ("JPEG", "jpg"),
                ("PNG", "png"),
                ("WEBP", "webp"),
            ]:
                with self.subTest(image_format=image_format):
                    image = io.BytesIO()
                    Image.new("RGB", (20, 20)).save(
                        image, format=image_format
                    )
                    image.seek(0)

                    response = self.client.post(
                        url,
                        data={
                            "inspection_photo": (
                                image, f"test.{extension}"
                            )
                        },
                        content_type="multipart/form-data",
                    )

                    self.assertEqual(response.status_code, 302)

            oversized = io.BytesIO(
                b"x" * (5 * 1024 * 1024 + 1)
            )

            response = self.client.post(
                url,
                data={
                    "inspection_photo": (
                        oversized, "oversized.jpg"
                    )
                },
                content_type="multipart/form-data",
            )

            self.assertIn(response.status_code, (400, 413))

            if response.status_code == 400:
                self.assertIn(
                    b"Photo must be 5 MB or smaller",
                    response.data,
                )

        with self.database_connection() as connection:
            count = connection.execute(
                """
                SELECT COUNT(*)
                FROM rental_condition_photos
                WHERE borrowing_request_id = ?
                  AND stage = 'pickup'
                """,
                (request_id,),
            ).fetchone()[0]

        self.assertEqual(count, 3)


    def test_only_owner_can_upload_private_return_photo_before_condition_report(self):
        from PIL import Image
        with self.database_connection() as connection:
            request_id = connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status
                ) VALUES (?, ?, '2026-11-01', '2026-11-02', 'Completed')
                """,
                (self.equipment_id, self.borrower_id),
            ).lastrowid
        url = f"/rentals/{request_id}/return-photo"

        def upload_photo():
            image = io.BytesIO()
            Image.new("RGB", (8, 8)).save(image, format="PNG")
            image.seek(0)
            return self.client.post(url, data={"inspection_photo": (image, "return.png")})

        with patch.object(campusshare.app, "instance_path", self.temp_dir.name):
            self.sign_in_as(self.borrower_id)
            self.assertEqual(upload_photo().status_code, 403)
            self.sign_in_as(self.owner_id)
            self.assertIn(url.encode(), self.client.get("/requests").data)
            self.assertEqual(upload_photo().status_code, 302)
            with self.database_connection() as connection:
                photo_id, stage = connection.execute(
                    "SELECT id, stage FROM rental_condition_photos WHERE borrowing_request_id = ?",
                    (request_id,),
                ).fetchone()
                connection.execute(
                    "UPDATE borrowing_requests SET damage_status = 'Good Condition' WHERE id = ?",
                    (request_id,),
                )
            self.assertEqual(stage, "return")
            self.assertEqual(upload_photo().status_code, 403)
            self.sign_in_as(self.borrower_id)
            with self.client.get(f"/inspection-photos/{photo_id}") as response:
                self.assertEqual(response.status_code, 200)
                self.assertIn("no-store", response.headers["Cache-Control"])

    def test_expired_dispute_cancels_charge_and_allows_deposit_refund(self):
        with self.database_connection() as connection:
            request_id = connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    deposit_status, damage_status, damage_charge,
                    damage_dispute_status, damage_disputed_at
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02', 'Completed',
                        'Held', 'Damaged', 10, 'Pending',
                        datetime('now', '-49 hours'))
                """,
                (self.equipment_id, self.borrower_id),
            ).lastrowid

        self.sign_in_as(self.owner_id)
        self.assertEqual(self.client.get("/").status_code, 200)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """SELECT damage_dispute_status, damage_charge
                       FROM borrowing_requests WHERE id = ?""",
                    (request_id,),
                ).fetchone(),
                ("Cancelled", 0.0),
            )
        response = self.client.post(f"/refund-deposit/{request_id}")
        self.assertEqual(response.status_code, 302)

    def test_clickable_administrator_case_review_pages(self):
        with self.database_connection() as connection:
            admin_id = connection.execute(
                """
                INSERT INTO users (name, email, student_id, password, role)
                VALUES ('Case Reviewer', 'case-reviewer@test.example',
                        'case-reviewer-1', 'unused', 'admin')
                """
            ).lastrowid

            overdue_id = connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date,
                    status, payment_status, deposit_status,
                    unreturned_review_opened_at,
                    unreturned_review_deadline,
                    unreturned_owner_evidence,
                    unreturned_borrower_evidence
                )
                VALUES (?, ?, date('now', '-15 days'),
                        date('now', '-10 days'),
                        'Overdue', 'Paid', 'Held',
                        datetime('now', '-3 days'),
                        datetime('now', '-1 day'),
                        'Equipment not returned',
                        'Borrower statement')
                """,
                (self.equipment_id, self.borrower_id),
            ).lastrowid

            dispute_id = connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date,
                    status, payment_status, deposit_status,
                    damage_status, damage_report, damage_charge,
                    damage_reported_at, damage_dispute_status,
                    damage_disputed_at, damage_dispute_reason
                )
                VALUES (?, ?, date('now', '-20 days'),
                        date('now', '-19 days'),
                        'Completed', 'Paid', 'Held',
                        'Damaged', 'Broken handle', 10,
                        CURRENT_TIMESTAMP, 'Pending',
                        CURRENT_TIMESTAMP, 'Damage already existed')
                """,
                (self.equipment_id, self.borrower_id),
            ).lastrowid

        overdue_url = f"/admin/cases/overdue/{overdue_id}"
        dispute_url = f"/admin/cases/damage/{dispute_id}"

        self.sign_in_as(self.borrower_id)
        self.assertEqual(self.client.get(overdue_url).status_code, 403)
        self.assertEqual(self.client.get(dispute_url).status_code, 403)

        self.sign_in_as(admin_id)

        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 200)
        self.assertIn(overdue_url.encode(), response.data)
        self.assertIn(dispute_url.encode(), response.data)

        response = self.client.get(overdue_url)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Record decision", response.data)
        self.assertIn(b"Equipment not returned", response.data)

        response = self.client.get(dispute_url)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Resolve dispute", response.data)
        self.assertIn(b"Damage already existed", response.data)

        response = self.client.post(
            f"/admin/rentals/{overdue_id}/unreturned-decision",
            data={
                "decision": "Lost",
                "loss_charge": "0",
                "reason": "Evidence reviewed by administrator",
            },
        )
        self.assertEqual(response.status_code, 302)

        response = self.client.post(
            f"/damage-dispute/{dispute_id}/resolve",
            data={"resolution": "cancel"},
        )
        self.assertEqual(response.status_code, 302)

        with self.database_connection() as connection:
            activities = connection.execute(
                """
                SELECT action, target_id FROM admin_activity_logs
                WHERE admin_id = ?
                """,
                (admin_id,),
            ).fetchall()

            self.assertIn(
                ("overdue_rental_decision", overdue_id), activities
            )
            self.assertIn(
                ("damage_dispute_resolved", dispute_id), activities
            )

    def test_administrator_can_resolve_open_damage_dispute(self):
        with self.database_connection() as connection:
            admin_id = connection.execute(
                """INSERT INTO users (name, email, student_id, password, role)
                   VALUES ('Reviewer', 'reviewer@test.example', 'reviewer-1',
                           'unused', 'admin')"""
            ).lastrowid
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    payment_status, deposit_status, damage_status,
                    damage_report, damage_charge, damage_reported_at,
                    damage_dispute_status, damage_dispute_reason
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02', 'Completed',
                        'Paid', 'Held', 'Damaged', 'Broken handle', 10,
                        datetime('now'), 'Pending', 'Damage was pre-existing')
                """,
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]

            photo_id = connection.execute(
                """INSERT INTO rental_condition_photos
                   (borrowing_request_id, uploaded_by, stage, image_path)
                   VALUES (?, ?, 'pickup', 'evidence.jpg')""",
                (request_id, self.owner_id),
            ).lastrowid

        photo_folder = os.path.join(self.temp_dir.name, "inspection_photos")
        os.makedirs(photo_folder)
        with open(os.path.join(photo_folder, "evidence.jpg"), "wb") as file:
            file.write(b"test photo")

        photo_url = f"/inspection-photos/{photo_id}"
        self.sign_in_as(admin_id)
        with patch.object(campusshare.app, "instance_path", self.temp_dir.name):
            with self.client.get(photo_url) as photo_response:
                self.assertEqual(photo_response.status_code, 200)
                self.assertIn("no-store", photo_response.headers["Cache-Control"])
        with patch.object(campusshare.app, "instance_path", self.temp_dir.name):
            response = self.client.get("/admin")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"System Overview", response.data)

        self.assertRegex(
            response.data,
            rb"<h3>Total Users</h3>\s*<p>3</p>",
        )
        self.assertRegex(
            response.data,
            rb"<h3>Active Equipment</h3>\s*<p>1</p>",
        )
        self.assertRegex(
            response.data,
            rb"<h3>Total Rentals</h3>\s*<p>1</p>",
        )
        self.assertRegex(
            response.data,
            rb"<h3>Open Damage Disputes</h3>\s*<p>1</p>",
        )
        self.assertIn(b"Damage was pre-existing", response.data)
        self.assertIn(photo_url.encode(), response.data)

        case_url = f"/admin/cases/damage/{request_id}"

        with patch.object(campusshare.app, "instance_path", self.temp_dir.name):
            response = self.client.get(case_url)
            self.assertEqual(response.status_code, 200)
            self.assertIn(photo_url.encode(), response.data)

            # Simulate a missing file while preserving its database record.
            os.remove(os.path.join(photo_folder, "evidence.jpg"))

            for user_id, page in (
                (admin_id, "/admin"),
                (admin_id, case_url),
                (self.borrower_id, "/my-rentals"),
                (self.owner_id, "/requests"),
            ):
                with self.subTest(page=page):
                    self.sign_in_as(user_id)
                    page_response = self.client.get(page)

                    self.assertEqual(page_response.status_code, 200)
                    self.assertIn(
                        b"Inspection photo unavailable.",
                        page_response.data,
                    )
                    self.assertNotIn(
                        photo_url.encode(),
                        page_response.data,
                    )

            self.sign_in_as(self.borrower_id)
            self.assertEqual(self.client.get(photo_url).status_code, 404)

        self.sign_in_as(admin_id)

        response = self.client.post(
            f"/damage-dispute/{request_id}/resolve",
            data={"resolution": "uphold"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin", response.headers["Location"])

        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT damage_dispute_status, damage_charge
                    FROM borrowing_requests WHERE id = ?
                    """,
                    (request_id,),
                ).fetchone(),
                ("Upheld", 10.0),
            )

        with patch.object(campusshare.app, "instance_path", self.temp_dir.name):
            self.assertEqual(self.client.get(photo_url).status_code, 404)

    def test_existing_accounts_are_verified_during_schema_migration(self):
        legacy_database = os.path.join(self.temp_dir.name, "legacy.db")
        connection = sqlite3.connect(legacy_database)
        connection.execute(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                student_id TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE equipment (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                condition TEXT NOT NULL,
                sharing_type TEXT NOT NULL,
                price REAL DEFAULT 0,
                deposit REAL DEFAULT 0,
                available_from TEXT NOT NULL,
                available_until TEXT NOT NULL,
                location TEXT NOT NULL,
                FOREIGN KEY (owner_id) REFERENCES users(id)
            )
            """
        )
        connection.execute(
            """
            INSERT INTO users (name, email, student_id, password)
            VALUES ('Existing Student', 'existing@test.example', 'old-1', 'hash')
            """
        )
        connection.commit()
        connection.close()

        current_database = campusshare.DATABASE
        campusshare.DATABASE = legacy_database
        try:
            campusshare.init_db()
            migrated = connect_database(legacy_database)
            try:
                self.assertEqual(
                    migrated.execute(
                        "SELECT email_verified FROM users WHERE id = 1"
                    ).fetchone()[0],
                    1,
                )
                self.assertEqual(
                    migrated.execute(
                        "SELECT notification_emails_enabled FROM users WHERE id = 1"
                    ).fetchone()[0],
                    0,
                )
                self.assertIn(
                    "image_path",
                    {
                        row[1]
                        for row in migrated.execute(
                            "PRAGMA table_info(equipment)"
                        ).fetchall()
                    },
                )
                migrated_equipment_columns = {
                    row[1]
                    for row in migrated.execute(
                        "PRAGMA table_info(equipment)"
                    ).fetchall()
                }
                self.assertIn("pickup_time_start", migrated_equipment_columns)
                self.assertIn("return_time_end", migrated_equipment_columns)
            finally:
                migrated.close()
        finally:
            campusshare.DATABASE = current_database

    def test_password_reset_email_failure_is_logged_without_account_disclosure(self):
        reset_link = "https://campusshare.test/reset-password/reset-secret-value"
        with patch(
            "campusshare_routes.send_password_reset_email",
            side_effect=RuntimeError(
                f"Could not deliver {reset_link}: SMTP settings are missing"
            ),
        ), self.assertLogs("app", level="ERROR") as captured_logs:
            registered_response = self.client.post(
                "/forgot-password",
                data={"email": "borrower@test.example"},
            )

        unknown_response = self.client.post(
            "/forgot-password",
            data={"email": "unknown@test.example"},
        )
        self.assertEqual(registered_response.status_code, 200)
        self.assertEqual(unknown_response.status_code, 200)
        csrf_field = re.compile(
            rb'name="csrf_token" value="[^"]+"'
        )
        self.assertEqual(
            csrf_field.sub(b'name="csrf_token" value="<token>"',
                           registered_response.data),
            csrf_field.sub(b'name="csrf_token" value="<token>"',
                           unknown_response.data),
        )
        self.assertTrue(
            any("Could not send a password reset email" in line
                for line in captured_logs.output)
        )
        self.assertNotIn("reset-secret-value", "\n".join(captured_logs.output))
        self.assertNotIn(reset_link, "\n".join(captured_logs.output))

    def test_exception_and_access_logs_do_not_expose_tokens(self):
        sensitive_message = (
            "Sensitive token: reset-secret-value "
            "https://campusshare.test/reset-password/reset-secret-value"
        )
        with self.assertLogs("app", level="ERROR") as captured_logs:
            try:
                raise RuntimeError(sensitive_message)
            except RuntimeError:
                campusshare.app.log_exception(sys.exc_info())

        joined_logs = "\n".join(captured_logs.output)
        self.assertIn("Unhandled application exception (RuntimeError)", joined_logs)
        self.assertNotIn("reset-secret-value", joined_logs)
        self.assertNotIn(sensitive_message, joined_logs)

        with campusshare.app.test_request_context("/"), self.assertLogs(
            "app", level="ERROR"
        ) as captured_logs:
            campusshare.internal_server_error(RuntimeError(sensitive_message))
        self.assertNotIn("reset-secret-value", "\n".join(captured_logs.output))

        record = logging.LogRecord(
            "werkzeug",
            logging.INFO,
            __file__,
            1,
            'GET %s HTTP/1.1',
            ("/verify-email/verification-secret-token",),
            None,
        )
        redaction_filter = campusshare.SensitiveUrlRedactionFilter()
        self.assertTrue(redaction_filter.filter(record))
        self.assertIn("/verify-email/[REDACTED]", record.getMessage())
        self.assertNotIn("verification-secret-token", record.getMessage())

    def test_short_password_and_missing_csrf_token_are_rejected(self):
        response = self.client.get("/register")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'name="csrf_token"', response.data)

        response = self.client.post(
            "/register",
            data={
                "name": "New Student",
                "email": "new@buaa.edu.cn",
                "student_id": "new-student",
                "password": "short",
                "confirm_password": "short",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"8 characters", response.data)

        campusshare.app.config["WTF_CSRF_ENABLED"] = True
        response = self.client.post(
            "/request-equipment/1",
            data={"start_date": "2026-11-01", "end_date": "2026-11-02"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Form expired", response.data)

    def test_paid_rental_cannot_be_completed_before_payment(self):
        self.sign_in_as(self.borrower_id)
        self.client.post(
            f"/request-equipment/{self.equipment_id}",
                        data={
                "start_date": (date.today() + timedelta(days=1)).isoformat(),
                "end_date": (date.today() + timedelta(days=2)).isoformat(),
            },
        )
        with self.database_connection() as connection:
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)

        # Simulate an approved but unpaid rental in the test database
        with self.database_connection() as connection:
            connection.execute(
                """
                UPDATE borrowing_requests
                SET status = 'Approved',
                    payment_status = 'Unpaid'
                WHERE id = ?
                """,
                (request_id,),
            )

        response = self.client.post(f"/requests/{request_id}/complete")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.get_request(request_id)[0], "Approved")

    def test_owner_can_record_and_settle_damage_within_deposit(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    payment_status, deposit_status
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02',
                        'Completed', 'Paid', 'Held')
                """,
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)
        response = self.client.post(
            f"/damage-status/{request_id}/damaged",
            data={"damage_report": "Cracked lens cover", "damage_charge": "25"},
        )
        self.assertEqual(response.status_code, 400)

        response = self.client.post(
            f"/damage-status/{request_id}/damaged",
            data={"damage_report": "Cracked lens cover", "damage_charge": "15"},
        )
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT damage_status, damage_report, damage_charge
                    FROM borrowing_requests WHERE id = ?
                    """,
                    (request_id,),
                ).fetchone(),
                ("Damaged", "Cracked lens cover", 15.0),
            )
            self.assertEqual(
                connection.execute(
                    """
                    SELECT user_id, message
                    FROM notifications
                    WHERE user_id = ?
                    ORDER BY id DESC
                    """,
                    (self.borrower_id,),
                ).fetchone(),
                (
                    self.borrower_id,
                    "The owner submitted a damage report. Review it and dispute "
                    "the proposed charge within 48 hours.",
                ),
            )

        self.sign_in_as(self.borrower_id)
        borrower_response = self.client.get("/my-rentals")
        self.assertEqual(borrower_response.status_code, 200)
        self.assertIn(b"Cracked lens cover", borrower_response.data)
        self.assertIn(b"Dispute Damage Report", borrower_response.data)
        self.assertIn(b"Proposed Damage Charge", borrower_response.data)
        response = self.client.post(
            f"/damage-dispute/{request_id}",
            data={"dispute_reason": "The lens cover was already cracked."},
        )
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertIn(
                (self.owner_id, "The borrower disputed the damage report for Camera. "
                 "Review the dispute before settling the deposit."),
                connection.execute("SELECT user_id, message FROM notifications").fetchall(),
            )

        self.sign_in_as(self.owner_id)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT damage_dispute_status, damage_dispute_reason
                    FROM borrowing_requests WHERE id = ?
                    """,
                    (request_id,),
                ).fetchone(),
                ("Pending", "The lens cover was already cracked."),
            )

        response = self.client.post(f"/settle-damage/{request_id}")
        self.assertEqual(response.status_code, 409)
        with self.database_connection() as connection:
            admin_id = connection.execute(
                """
                INSERT INTO users (name, email, student_id, password, role)
                VALUES ('Damage Reviewer', 'damage-reviewer@test.example',
                        'damage-reviewer-1', 'unused', 'admin')
                """
            ).lastrowid

        self.sign_in_as(admin_id)
        response = self.client.post(
            f"/damage-dispute/{request_id}/resolve",
            data={"resolution": "revise", "damage_charge": "25"},
        )
        self.assertEqual(response.status_code, 400)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT damage_dispute_status, damage_charge
                    FROM borrowing_requests WHERE id = ?
                    """,
                    (request_id,),
                ).fetchone(),
                ("Pending", 15.0),
            )
        response = self.client.post(
            f"/damage-dispute/{request_id}/resolve",
            data={"resolution": "revise", "damage_charge": "12"},
        )
        self.assertEqual(response.status_code, 302)
        self.sign_in_as(self.owner_id)
        response = self.client.post(f"/settle-damage/{request_id}")
        self.assertEqual(response.status_code, 409)

        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT damage_dispute_status, damage_dispute_resolution,
                           damage_charge
                    FROM borrowing_requests WHERE id = ?
                    """,
                    (request_id,),
                ).fetchone(),
                ("Revised", "Revised", 12.0),
            )
            connection.execute(
                """
                UPDATE borrowing_requests
                SET damage_reported_at = datetime('now', '-49 hours')
                WHERE id = ?
                """,
                (request_id,),
            )

        response = self.client.post(f"/settle-damage/{request_id}")
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT deposit_status, damage_charge, equipment.deposit
                    FROM borrowing_requests
                    JOIN equipment
                        ON borrowing_requests.equipment_id = equipment.id
                    WHERE borrowing_requests.id = ?
                    """,
                    (request_id,),
                ).fetchone(),
                ("Settlement Refund Declared", 12.0, 20.0),
            )
        owner_response = self.client.get("/requests")
        self.assertEqual(owner_response.status_code, 200)
        self.assertIn(b"Damage Charge:</strong>\n    \xc2\xa512.00", owner_response.data)
        self.assertIn(b"Refund to Borrower:</strong>\n    \xc2\xa58.00", owner_response.data)

        self.sign_in_as(self.borrower_id)
        self.assertEqual(
            self.client.post(f"/rentals/{request_id}/confirm-refund").status_code,
            302,
        )
        borrower_response = self.client.get("/my-rentals")
        self.assertIn(b"Your Dispute:", borrower_response.data)
        self.assertIn(b"Dispute Resolution:", borrower_response.data)

        self.assertRegex(
            borrower_response.data,
            rb"Final Damage Charge:</strong>\s*\xc2\xa512\.00",
        )
        self.assertRegex(
            borrower_response.data,
            rb"Refund Received:</strong>\s*\xc2\xa58\.00",
        )


    def test_damage_charge_cannot_be_settled_before_48_hour_review_window(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    payment_status, deposit_status
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02',
                        'Completed', 'Paid', 'Held')
                """,
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)
        response = self.client.post(
            f"/damage-status/{request_id}/damaged",
            data={"damage_report": "Broken handle", "damage_charge": "10"},
        )
        self.assertEqual(response.status_code, 302)

        response = self.client.post(f"/settle-damage/{request_id}")
        self.assertEqual(response.status_code, 409)
        self.assertIn(b"48-hour damage review window", response.data)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT deposit_status FROM borrowing_requests WHERE id = ?",
                    (request_id,),
                ).fetchone()[0],
                "Held",
            )

        with self.database_connection() as connection:
            connection.execute(
                """
                UPDATE borrowing_requests
                SET damage_reported_at = datetime('now', '-49 hours')
                WHERE id = ?
                """,
                (request_id,),
            )

        with self.database_connection() as connection:
            outsider_id = connection.execute(
                """
                INSERT INTO users
                (name, email, student_id, password, email_verified)
                VALUES ('Other Student', 'settlement-outsider@test.example',
                        'settlement-outsider-1', 'unused', 1)
                """
            ).lastrowid

        for user_id in (self.borrower_id, outsider_id):
            self.sign_in_as(user_id)
            self.assertIn(
                self.client.post(f"/settle-damage/{request_id}").status_code,
                (403, 404, 409)
            )

        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT deposit_status FROM borrowing_requests WHERE id=?",
                (request_id,)
            ).fetchone()[0], "Held")

        self.sign_in_as(self.owner_id)
        response = self.client.post(f"/settle-damage/{request_id}")
        self.assertEqual(response.status_code, 302)

    def test_borrower_cannot_dispute_after_review_window_or_dispute_another_rental(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    payment_status, deposit_status, damage_status,
                    damage_report, damage_charge, damage_reported_at
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02',
                        'Completed', 'Paid', 'Held', 'Damaged',
                        'Broken handle', 10, datetime('now', '-49 hours'))
                """,
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]

        self.sign_in_as(self.borrower_id)
        response = self.client.post(
            f"/damage-dispute/{request_id}",
            data={"dispute_reason": "This damage predates the rental."},
        )
        self.assertEqual(response.status_code, 409)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT damage_dispute_status
                    FROM borrowing_requests WHERE id = ?
                    """,
                    (request_id,),
                ).fetchone()[0],
                "Not Disputed",
            )

        self.sign_in_as(self.owner_id)
        response = self.client.post(
            f"/damage-dispute/{request_id}",
            data={"dispute_reason": "Not the borrower."},
        )
        self.assertEqual(response.status_code, 403)

    def test_owner_cannot_resolve_damage_disputes(self):
        for resolution in ("uphold", "revise", "cancel"):
            with self.subTest(resolution=resolution):
                with self.database_connection() as connection:
                    cursor = connection.execute(
                        """
                        INSERT INTO borrowing_requests (
                            equipment_id, borrower_id, start_date, end_date,
                            status, payment_status, deposit_status
                        )
                        VALUES (?, ?, '2026-11-01', '2026-11-02',
                                'Completed', 'Paid', 'Held')
                        """,
                        (self.equipment_id, self.borrower_id),
                    )
                    request_id = cursor.lastrowid

                self.sign_in_as(self.owner_id)
                response = self.client.post(
                    f"/damage-status/{request_id}/damaged",
                    data={
                        "damage_report": "Broken handle",
                        "damage_charge": "10",
                    },
                )
                self.assertEqual(response.status_code, 302)

                self.sign_in_as(self.borrower_id)
                response = self.client.post(
                    f"/damage-dispute/{request_id}",
                    data={"dispute_reason": "I did not cause this damage."},
                )
                self.assertEqual(response.status_code, 302)

                # Borrower cannot resolve the dispute.
                self.sign_in_as(self.borrower_id)
                response = self.client.post(
                    f"/damage-dispute/{request_id}/resolve",
                    data={
                        "resolution": resolution,
                        "damage_charge": "5",
                    },
                )
                self.assertEqual(response.status_code, 403)

                self.sign_in_as(self.owner_id)
                response = self.client.post(
                    f"/damage-dispute/{request_id}/resolve",
                    data={
                        "resolution": resolution,
                        "damage_charge": "5",
                    },
                )

                self.assertEqual(response.status_code, 403)

                with self.database_connection() as connection:
                    result = connection.execute(
                        """
                        SELECT damage_dispute_status,
                               damage_dispute_resolution,
                               damage_charge
                        FROM borrowing_requests
                        WHERE id = ?
                        """,
                        (request_id,),
                    ).fetchone()

                self.assertEqual(result, ("Pending", "", 10.0))

    def test_cancelled_damage_dispute_allows_refund_not_settlement(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date,
                    status, payment_status, deposit_status
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02',
                        'Completed', 'Paid', 'Held')
                """,
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)
        response = self.client.post(
            f"/damage-status/{request_id}/damaged",
            data={
                "damage_report": "Broken handle",
                "damage_charge": "10",
            },
        )
        self.assertEqual(response.status_code, 302)

        self.sign_in_as(self.borrower_id)
        response = self.client.post(
            f"/damage-dispute/{request_id}",
            data={"dispute_reason": "Damage existed before borrowing."},
        )
        self.assertEqual(response.status_code, 302)

        with self.database_connection() as connection:
            admin_id = connection.execute(
                """
                INSERT INTO users (name, email, student_id, password, role)
                VALUES ('Dispute Reviewer', 'dispute-reviewer@test.example',
                        'dispute-reviewer-1', 'unused', 'admin')
                """
            ).lastrowid

        self.sign_in_as(admin_id)
        response = self.client.post(
            f"/damage-dispute/{request_id}/resolve",
            data={"resolution": "cancel"},
        )
        self.assertEqual(response.status_code, 302)

        self.sign_in_as(self.owner_id)

        with self.database_connection() as connection:
            connection.execute(
                """
                UPDATE borrowing_requests
                SET damage_reported_at = datetime('now', '-49 hours')
                WHERE id = ?
                """,
                (request_id,),
            )

        response = self.client.post(f"/settle-damage/{request_id}")
        self.assertEqual(response.status_code, 409)

        response = self.client.post(f"/refund-deposit/{request_id}")
        self.assertEqual(response.status_code, 302)

        with self.database_connection() as connection:
            result = connection.execute(
                """
                SELECT deposit_status, damage_dispute_status,
                       damage_status, damage_charge
                FROM borrowing_requests
                WHERE id = ?
                """,
                (request_id,),
            ).fetchone()

        self.assertEqual(
            result,
            ("Refund Declared", "Cancelled", "Damaged", 0.0),
        )
    def test_owner_can_record_zero_damage_charge(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    payment_status, deposit_status
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02',
                        'Completed', 'Paid', 'Held')
                """,
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)
        response = self.client.post(
            f"/damage-status/{request_id}/damaged",
            data={"damage_report": "Minor scratch, no charge", "damage_charge": "0"},
        )

        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT damage_status, damage_report, damage_charge
                    FROM borrowing_requests WHERE id = ?
                    """,
                    (request_id,),
                ).fetchone(),
                ("Damaged", "Minor scratch, no charge", 0.0),
            )

    def test_owner_can_record_good_condition_on_return(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    payment_status, deposit_status
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02',
                        'Completed', 'Paid', 'Held')
                """,
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)
        response = self.client.post(f"/damage-status/{request_id}/good")

        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT damage_status, damage_report, damage_charge
                    FROM borrowing_requests WHERE id = ?
                    """,
                    (request_id,),
                ).fetchone(),
                ("Good Condition", "", 0.0),
            )

    def test_deposit_refund_requires_completed_held_good_condition(self):
        self.sign_in_as(self.owner_id)
        invalid_states = (
            ("Approved", "Held", "Good Condition"),
            ("Completed", "Pending", "Good Condition"),
            ("Completed", "Refunded", "Good Condition"),
            ("Completed", "Held", "Damaged"),
            ("Completed", "Held", "Not Checked"),
        )

        for rental_status, deposit_status, damage_status in invalid_states:
            with self.subTest(
                rental_status=rental_status,
                deposit_status=deposit_status,
                damage_status=damage_status,
            ):
                with self.database_connection() as connection:
                    connection.execute(
                        """
                        INSERT INTO borrowing_requests (
                            equipment_id, borrower_id, start_date, end_date,
                            status, deposit_status, damage_status
                        )
                        VALUES (?, ?, '2026-11-01', '2026-11-02', ?, ?, ?)
                        """,
                        (
                            self.equipment_id,
                            self.borrower_id,
                            rental_status,
                            deposit_status,
                            damage_status,
                        ),
                    )
                    request_id = connection.execute(
                        "SELECT last_insert_rowid()"
                    ).fetchone()[0]

                response = self.client.post(
                    f"/refund-deposit/{request_id}"
                )
                self.assertEqual(response.status_code, 400)
                with self.database_connection() as connection:
                    self.assertEqual(
                        connection.execute(
                            "SELECT deposit_status FROM borrowing_requests WHERE id = ?",
                            (request_id,),
                        ).fetchone()[0],
                        deposit_status,
                    )
                    connection.execute(
                        "DELETE FROM borrowing_requests WHERE id = ?",
                        (request_id,),
                    )

        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date,
                    status, deposit_status, damage_status
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02',
                        'Completed', 'Held', 'Good Condition')
                """,
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]

        response = self.client.post(f"/refund-deposit/{request_id}")
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT deposit_status FROM borrowing_requests WHERE id = ?",
                    (request_id,),
                ).fetchone()[0],
                "Refund Declared",
            )

    def test_owner_cannot_record_negative_damage_charge(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    payment_status, deposit_status
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02',
                        'Completed', 'Paid', 'Held')
                """,
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]

        self.sign_in_as(self.owner_id)
        response = self.client.post(
            f"/damage-status/{request_id}/damaged",
            data={"damage_report": "Broken part", "damage_charge": "-1"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Damage charge must be zero or greater", response.data)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT damage_status FROM borrowing_requests WHERE id = ?",
                    (request_id,),
                ).fetchone()[0],
                "Not Checked",
            )

    def test_sqlite_foreign_keys_are_enabled_on_application_connections(self):
        connection = connect_database(campusshare.DATABASE)
        with self.assertRaises(sqlite3.IntegrityError):
            try:
                connection.execute(
                    """
                    INSERT INTO borrowing_requests (
                        equipment_id, borrower_id, start_date, end_date
                    )
                    VALUES (99999, 99999, '2026-11-01', '2026-11-02')
                    """
                )
            finally:
                connection.close()

    def test_sqlite_foreign_keys_prevent_deleting_referenced_records(self):
        connection = connect_database(campusshare.DATABASE)
        try:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02')
                """,
                (self.equipment_id, self.borrower_id),
            )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "DELETE FROM equipment WHERE id = ?",
                    (self.equipment_id,),
                )
            connection.rollback()

            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "DELETE FROM users WHERE id = ?",
                    (self.owner_id,),
                )
            connection.rollback()
        finally:
            connection.close()

    def test_database_initialization_rejects_existing_orphan_records(self):
        connection = sqlite3.connect(campusshare.DATABASE)
        try:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date
                )
                VALUES (99999, 99999, '2026-11-01', '2026-11-02')
                """
            )
            connection.commit()
        finally:
            connection.close()

        with self.assertRaisesRegex(
            RuntimeError,
            "foreign-key violation",
        ):
            campusshare.init_db()

    def test_past_rental_date_is_rejected_with_styled_error(self):
        self.sign_in_as(self.borrower_id)
        response = self.client.post(
            f"/request-equipment/{self.equipment_id}",
            data={"start_date": "2020-01-01", "end_date": "2020-01-02"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b'id="start_date_error"', response.data)
        self.assertIn(b"Choose today or a future date.", response.data)
        self.assertIn(b'value="2020-01-01"', response.data)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM borrowing_requests"
                ).fetchone()[0],
                0,
            )

    def test_only_listing_owner_can_open_edit_save_or_delete(self):
        self.sign_in_as(self.borrower_id)
        edit_url = f"/edit-listing/{self.equipment_id}"
        self.assertEqual(self.client.get(edit_url).status_code, 404)
        self.assertEqual(
            self.client.post(edit_url, data=self.listing_form_data()).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(f"/delete-listing/{self.equipment_id}").status_code,
            404,
        )
        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT item_name, is_removed FROM equipment WHERE id = ?",
                (self.equipment_id,),
            ).fetchone(), ("Camera", 0))

        self.sign_in_as(self.owner_id)
        self.assertEqual(self.client.get(edit_url).status_code, 200)

    def test_non_owner_cannot_approve_and_pending_history_blocks_listing_delete(self):
        self.sign_in_as(self.borrower_id)
        response = self.client.post(
            f"/request-equipment/{self.equipment_id}",
                        data={
                "start_date": (date.today() + timedelta(days=1)).isoformat(),
                "end_date": (date.today() + timedelta(days=2)).isoformat(),
            },
        )
        self.assertEqual(
            response.status_code,
            302,
            response.get_data(as_text=True)[:2000],
        )

        with self.database_connection() as connection:
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests"
            ).fetchone()[0]

        response = self.client.post(f"/requests/{request_id}/approve")
        self.assertEqual(response.status_code, 404)
        self.assertIn(b"error-container", response.data)
        self.assertEqual(self.get_request(request_id)[0], "Pending")

        self.sign_in_as(self.owner_id)
        response = self.client.post(f"/delete-listing/{self.equipment_id}")
        self.assertEqual(response.status_code, 409)
        with self.database_connection() as connection:
            self.assertIsNotNone(
                connection.execute(
                    "SELECT id FROM equipment WHERE id = ?",
                    (self.equipment_id,),
                ).fetchone()
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM borrowing_requests WHERE id = ?",
                    (request_id,),
                ).fetchone()[0],
                1,
            )

    def test_listing_with_approved_or_completed_rental_cannot_be_deleted(self):
        self.sign_in_as(self.owner_id)
        for status in ("Approved", "Completed"):
            with self.subTest(status=status):
                with self.database_connection() as connection:
                    connection.execute(
                        """
                        INSERT INTO borrowing_requests (
                            equipment_id, borrower_id, start_date, end_date,
                            status
                        )
                        VALUES (?, ?, '2026-11-01', '2026-11-02', ?)
                        """,
                        (self.equipment_id, self.borrower_id, status),
                    )

                response = self.client.post(
                    f"/delete-listing/{self.equipment_id}"
                )

                self.assertEqual(response.status_code, 409)
                self.assertIn(b"rental history", response.data.lower())
                with self.database_connection() as connection:
                    self.assertIsNotNone(
                        connection.execute(
                            "SELECT id FROM equipment WHERE id = ?",
                            (self.equipment_id,),
                        ).fetchone()
                    )

                with self.database_connection() as connection:
                    connection.execute(
                        "DELETE FROM borrowing_requests WHERE equipment_id = ?",
                        (self.equipment_id,),
                    )

    def test_browse_rejects_page_numbers_outside_sqlite_range(self):
        response = self.client.get("/browse", query_string={"page": 10**30})
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"The requested page number is too large.", response.data)
        self.assertIn(b"error-container", response.data)

    def test_browse_paginates_and_keeps_search_filters(self):
        with self.database_connection() as connection:
            connection.executemany(
                """
                INSERT INTO equipment (
                    owner_id, item_name, category, description, condition,
                    sharing_type, price, deposit, available_from,
                    available_until, location
                )
                VALUES (?, ?, 'Camera', 'Searchable camera', 'Good',
                        'Free', 0, 0, '2026-01-01', '2027-12-31', 'Campus')
                """,
                [
                    (self.owner_id, f"Search test item {index}")
                    for index in range(25)
                ],
            )

        first_page = self.client.get("/browse?q=Search+test")
        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(first_page.data.count(b"View Details"), 24)
        self.assertIn(b"Page 1 of 2", first_page.data)

        second_page = self.client.get("/browse?q=Search+test&page=2")
        self.assertEqual(second_page.status_code, 200)
        self.assertEqual(second_page.data.count(b"View Details"), 1)
        self.assertIn(b"Page 2 of 2", second_page.data)

    def test_dashboard_does_not_count_pending_or_booked_items_as_available(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO equipment (
                    owner_id, item_name, category, description, condition,
                    sharing_type, price, deposit, available_from,
                    available_until, location
                )
                VALUES (?, 'Available book', 'Other', 'Test', 'Good',
                        'Free', 0, 0, '2026-01-01', '2027-12-31', 'Campus')
                """,
                (self.owner_id,),
            )
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02', 'Pending')
                """,
                (self.equipment_id, self.borrower_id),
            )

        self.sign_in_as(self.borrower_id)
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertRegex(
            response.get_data(as_text=True),
            r"<h2>\s*1\s*</h2>",
        )

    def test_dashboard_shows_average_rating_received_by_user(self):
        with self.database_connection() as connection:
            for rating, student_id in (
                (5, "review-1"),
                (4, "review-2"),
            ):
                connection.execute(
                    """
                    INSERT INTO users (
                        name, email, student_id, password, email_verified
                    )
                    VALUES (?, ?, ?, ?, 1)
                    """,
                    (
                        "Reviewer",
                        f"{student_id}@test.example",
                        student_id,
                        generate_password_hash("test-password-long"),
                    ),
                )
                reviewer_id = connection.execute(
                    "SELECT id FROM users WHERE student_id = ?",
                    (student_id,),
                ).fetchone()[0]
                connection.execute(
                    """
                    INSERT INTO borrowing_requests (
                        equipment_id, borrower_id, start_date, end_date, status
                    )
                    VALUES (?, ?, '2026-11-01', '2026-11-02', 'Completed')
                    """,
                    (self.equipment_id, reviewer_id),
                )
                request_id = connection.execute(
                    "SELECT last_insert_rowid()"
                ).fetchone()[0]
                connection.execute(
                    """
                    INSERT INTO ratings (
                        borrowing_request_id, rater_id, rated_user_id, rating
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (request_id, reviewer_id, self.borrower_id, rating),
                )

        self.sign_in_as(self.borrower_id)
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Average Rating", response.data)
        self.assertRegex(
            response.get_data(as_text=True),
            r"<h2>\s*4\.5\s*</h2>\s*<p>Average Rating</p>",
        )

    def test_only_message_sender_can_delete_message(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO messages (sender_id, receiver_id, message_text)
                VALUES (?, ?, 'Sender-owned message')
                """,
                (self.owner_id, self.borrower_id),
            )
            sender_message_id = connection.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]
            connection.execute(
                """
                INSERT INTO messages (sender_id, receiver_id, message_text)
                VALUES (?, ?, 'Receiver-owned message')
                """,
                (self.borrower_id, self.owner_id),
            )
            receiver_message_id = connection.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]

        self.sign_in_as(self.borrower_id)
        response = self.client.get(f"/chat/{self.owner_id}")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            f"/delete-message/{sender_message_id}".encode(),
            response.data,
        )
        self.assertIn(
            f"/delete-message/{receiver_message_id}".encode(),
            response.data,
        )

        response = self.client.post(f"/delete-message/{sender_message_id}")
        self.assertEqual(response.status_code, 403)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM messages WHERE id = ?",
                    (sender_message_id,),
                ).fetchone()[0],
                1,
            )

        response = self.client.post(f"/delete-message/{receiver_message_id}")
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT id FROM messages WHERE id = ?",
                    (receiver_message_id,),
                ).fetchone()
            )

    def test_user_can_mark_only_their_own_notifications_as_read(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO notifications (user_id, message)
                VALUES (?, 'Borrower notification')
                """,
                (self.borrower_id,),
            )
            borrower_notification_id = connection.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]
            connection.execute(
                """
                INSERT INTO notifications (user_id, message)
                VALUES (?, 'Owner notification')
                """,
                (self.owner_id,),
            )
            owner_notification_id = connection.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]

        self.sign_in_as(self.borrower_id)
        response = self.client.get("/notifications")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Mark as read", response.data)
        self.assertIn(b"Unread", response.data)

        response = self.client.post(
            f"/notifications/{owner_notification_id}/read"
        )
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT is_read FROM notifications WHERE id = ?",
                    (owner_notification_id,),
                ).fetchone()[0],
                0,
            )
            self.assertEqual(
                connection.execute(
                    "SELECT is_read FROM notifications WHERE id = ?",
                    (borrower_notification_id,),
                ).fetchone()[0],
                0,
            )

        response = self.client.post(
            f"/notifications/{borrower_notification_id}/read"
        )
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT is_read FROM notifications WHERE id = ?",
                    (borrower_notification_id,),
                ).fetchone()[0],
                1,
            )

        response = self.client.get("/notifications")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Read", response.data)
        self.assertNotIn(b"Mark as read", response.data)

    def test_notification_email_is_opt_in_and_sent_to_recipient(self):
        self.sign_in_as(self.borrower_id)
        with patch("notification_utils.send_notification_email") as send_email:
            response = self.client.post(
                f"/request-equipment/{self.equipment_id}",
                                data={
                    "start_date": (date.today() + timedelta(days=1)).isoformat(),
                    "end_date": (date.today() + timedelta(days=2)).isoformat(),
                },
            )
            self.assertEqual(response.status_code, 302)
            send_email.assert_not_called()
            with self.database_connection() as connection:
                request_id = connection.execute(
                    "SELECT id FROM borrowing_requests ORDER BY id DESC LIMIT 1"
                ).fetchone()[0]

            response = self.client.get("/notifications")
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"Email me when I receive CampusShare notifications", response.data)

            response = self.client.post(
                "/notifications/email-preference",
                data={"notification_emails_enabled": "1"},
            )
            self.assertEqual(response.status_code, 302)
            with self.database_connection() as connection:
                self.assertEqual(
                    connection.execute(
                        "SELECT notification_emails_enabled FROM users WHERE id = ?",
                        (self.borrower_id,),
                    ).fetchone()[0],
                    1,
                )

            self.sign_in_as(self.owner_id)

            # Prepare the rental for handover in the test database
            with self.database_connection() as connection:
                connection.execute(
                    """
                    UPDATE borrowing_requests
                    SET payment_status = 'Paid',
                        meetup_status = 'Confirmed',
                        meetup_owner_verified_at = CURRENT_TIMESTAMP,
                        meetup_borrower_verified_at = CURRENT_TIMESTAMP,
                        deposit_status = 'Held',
                        inspection_rejected_at = NULL
                    WHERE id = ?
                    """,
                    (request_id,),
                )

            with self.database_connection() as connection:
                connection.execute(
                    "INSERT INTO rental_condition_photos "
                    "(borrowing_request_id, uploaded_by, stage, image_path) "
                    "VALUES (?, ?, 'pickup', 'fixture.png')",
                    (request_id, self.borrower_id),
                )
            response = self.client.post(f"/requests/{request_id}/approve")
            self.assertEqual(response.status_code, 302)

            self.assertIn(
                ("borrower@test.example",
                 "Your borrowing request for Camera was approved. Confirm that you are ready for handover."),
                [call.args for call in send_email.call_args_list],
            )


    def test_notification_email_failure_is_logged_without_losing_in_app_notice(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                UPDATE users
                SET notification_emails_enabled = 1
                WHERE id = ?
                """,
                (self.owner_id,),
            )

        self.sign_in_as(self.borrower_id)
        with patch(
            "notification_utils.send_notification_email",
            side_effect=RuntimeError("SMTP settings are missing"),
        ):
            with self.assertLogs("notification_utils", level="ERROR") as logs:
                response = self.client.post(
                    f"/request-equipment/{self.equipment_id}",
                                      data={
                        "start_date": (date.today() + timedelta(days=1)).isoformat(),
                        "end_date": (date.today() + timedelta(days=2)).isoformat(),
                    },
                )
        self.assertEqual(response.status_code, 302)
        self.assertIn("Could not send an opted-in notification email", logs.output[0])
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM notifications WHERE user_id = ?",
                    (self.owner_id,),
                ).fetchone()[0],
                1,
            )

        self.sign_in_as(self.owner_id)
        page = self.client.get("/notifications")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"The email for this notification could not be sent.", page.data)


    def test_borrower_and_owner_can_review_each_other_once_after_completion(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02', 'Completed')
                """,
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests"
            ).fetchone()[0]

        self.sign_in_as(self.borrower_id)
        response = self.client.get(f"/rate/{request_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Rate Owner", response.data)
        response = self.client.post(
            f"/rate/{request_id}",
            data={"rating": "5", "comment": "Great equipment"},
        )
        self.assertEqual(response.status_code, 302)

        response = self.client.post(
            f"/rate/{request_id}",
            data={"rating": "4", "comment": "Duplicate review"},
        )
        self.assertEqual(response.status_code, 409)

        self.sign_in_as(self.owner_id)
        response = self.client.get(f"/rate/{request_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Rate Borrower", response.data)
        response = self.client.post(
            f"/rate/{request_id}",
            data={"rating": "4", "comment": "Reliable borrower"},
        )
        self.assertEqual(response.status_code, 302)

        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT rater_id, rated_user_id, rating
                    FROM ratings
                    WHERE borrowing_request_id = ?
                    ORDER BY rater_id
                    """,
                    (request_id,),
                ).fetchall(),
                [
                    (self.owner_id, self.borrower_id, 4),
                    (self.borrower_id, self.owner_id, 5),
                ],
            )

        self.sign_in_as(self.borrower_id)
        response = self.client.get("/my-reviews")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Reliable borrower", response.data)
        self.assertIn(b"4.0/5", response.data)
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertRegex(
            response.get_data(as_text=True),
            r"<h2>\s*4\.0\s*</h2>\s*<p>Average Rating</p>",
        )

        self.sign_in_as(self.owner_id)
        response = self.client.get("/requests")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"You have reviewed the borrower", response.data)

    def test_rating_schema_migration_preserves_existing_review(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status
                )
                VALUES (?, ?, '2026-11-01', '2026-11-02', 'Completed')
                """,
                (self.equipment_id, self.borrower_id),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests"
            ).fetchone()[0]
            connection.execute("DROP TABLE ratings")
            connection.execute(
                """
                CREATE TABLE ratings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    borrowing_request_id INTEGER NOT NULL UNIQUE,
                    rater_id INTEGER NOT NULL,
                    rated_user_id INTEGER NOT NULL,
                    rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
                    comment TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (borrowing_request_id)
                        REFERENCES borrowing_requests(id),
                    FOREIGN KEY (rater_id) REFERENCES users(id),
                    FOREIGN KEY (rated_user_id) REFERENCES users(id)
                )
                """
            )
            connection.execute(
                """
                INSERT INTO ratings (
                    borrowing_request_id, rater_id, rated_user_id,
                    rating, comment
                )
                VALUES (?, ?, ?, 5, 'Existing review')
                """,
                (request_id, self.borrower_id, self.owner_id),
            )

        campusshare.init_db()
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT comment FROM ratings"
                ).fetchone()[0],
                "Existing review",
            )
            connection.execute(
                """
                INSERT INTO ratings (
                    borrowing_request_id, rater_id, rated_user_id,
                    rating, comment
                )
                VALUES (?, ?, ?, 4, 'Reciprocal review')
                """,
                (request_id, self.owner_id, self.borrower_id),
            )

    def test_return_reminder_is_created_once_for_rental_due_tomorrow(self):
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status
                )
                VALUES (?, ?, ?, ?, 'Approved')
                """,
                (self.equipment_id, self.borrower_id, date.today().isoformat(),
                 tomorrow),
            )
            request_id = connection.execute(
                "SELECT id FROM borrowing_requests"
            ).fetchone()[0]

        self.assertEqual(
            create_due_return_reminders(campusshare.DATABASE, today=date.today()),
            1,
        )
        self.assertEqual(
            create_due_return_reminders(campusshare.DATABASE, today=date.today()),
            0,
        )
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT user_id, message, link
                    FROM notifications
                    WHERE message LIKE '%due for return tomorrow%'
                    """
                ).fetchall(),
                [
                    (
                        self.borrower_id,
                        f"Your rental of Camera is due for return tomorrow ({tomorrow}).",
                        "/my-rentals",
                    )
                ],
            )
            self.assertEqual(
                connection.execute(
                    """
                    SELECT borrowing_request_id, reminder_type
                    FROM rental_reminders
                    WHERE borrowing_request_id = ?
                    """,
                    (request_id,),
                ).fetchone(),
                (request_id, "return_due_tomorrow"),
            )

    def test_scheduled_return_reminder_uses_campus_date(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status
                )
                VALUES (?, ?, '2026-12-05', '2026-12-08', 'Approved')
                """,
                (self.equipment_id, self.borrower_id),
            )

        instant = datetime(2026, 12, 6, 17, tzinfo=timezone.utc)
        with patch("rental_reminders.datetime") as clock:
            clock.now.side_effect = instant.astimezone
            self.assertEqual(create_due_return_reminders(campusshare.DATABASE), 1)

    def test_hourly_return_reminder_waits_until_24_hours_before_end(self):
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status,
                    price_unit, start_time, end_time, awaiting_handover
                )
                VALUES (?, ?, '2026-12-07', '2026-12-07', 'Approved',
                        'hour', '12:00', '15:00', 0)
                """,
                (self.equipment_id, self.borrower_id),
            )

        campus_timezone = timezone(timedelta(hours=8))
        with patch("rental_reminders.datetime") as clock:
            for day, hour, minute, expected in (
                (6, 8, 0, 0), (6, 14, 59, 0), (6, 15, 0, 1),
                (6, 16, 0, 0), (7, 15, 0, 0),
            ):
                clock.now.return_value = datetime(
                    2026, 12, day, hour, minute, tzinfo=campus_timezone
                )
                with self.subTest(day=day, hour=hour, minute=minute):
                    self.assertEqual(
                        create_due_return_reminders(campusshare.DATABASE), expected
                    )

    def test_active_rental_displays_due_date_countdown(self):
        from campusshare_routes import china_now

        today = china_now().date()
        tomorrow = (today + timedelta(days=1)).isoformat()
        with self.database_connection() as connection:
            connection.execute(
                """
                INSERT INTO borrowing_requests (
                    equipment_id, borrower_id, start_date, end_date, status
                )
                VALUES (?, ?, ?, ?, 'Approved')
                """,
                (self.equipment_id, self.borrower_id, today.isoformat(),
                 tomorrow),
            )

        self.sign_in_as(self.borrower_id)
        response = self.client.get("/my-rentals")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Return due tomorrow", response.data)

    def test_listing_price_follows_sharing_type(self):
        self.sign_in_as(self.owner_id)
        for path in ("/list-item", f"/edit-listing/{self.equipment_id}"):
            for sharing_type, expected in (("Free", 0), ("Paid", 20)):
                with self.subTest(path=path, sharing_type=sharing_type):
                    data = self.listing_form_data(sharing_type=sharing_type, price="20")
                    response = self.client.post(path, data=data)
                    self.assertEqual(response.status_code, 302)
                    with self.database_connection() as connection:
                        if path == "/list-item":
                            row = connection.execute("SELECT price FROM equipment ORDER BY id DESC LIMIT 1").fetchone()
                        else:
                            row = connection.execute("SELECT price FROM equipment WHERE id = ?", (self.equipment_id,)).fetchone()
                        self.assertEqual(row[0], expected)

    def test_listing_forms_reject_unknown_sharing_type(self):
        self.sign_in_as(self.owner_id)
        for path in ("/list-item", f"/edit-listing/{self.equipment_id}"):
            with self.subTest(path=path):
                response = self.client.post(
                    path, data=self.listing_form_data(sharing_type="Unknown")
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn(b"Choose Free or Paid", response.data)

    def test_invalid_listing_amount_returns_styled_validation_error(self):
        self.sign_in_as(self.owner_id)
        response = self.client.post(
            "/list-item",
            data={
                "item_name": "Tripod",
                "category": "Tripod",
                "description": "Test tripod",
                "condition": "Good",
                "sharing_type": "Paid",
                "price": "-1",
                "deposit": "0",
                "available_from": "2026-11-01",
                "available_until": "2026-11-02",
                "location": "Campus",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"error-container", response.data)

    def test_database_open_failure_shows_styled_error_for_signed_in_user(self):
        self.sign_in_as(self.owner_id)
        with patch.object(campusshare, "connect_database", side_effect=sqlite3.OperationalError("test failure")), patch(
            "campusshare_routes.connect_database", side_effect=sqlite3.OperationalError("test failure")
        ):
            response = self.client.get("/browse")
        self.assertEqual(response.status_code, 503)
        self.assertIn(b"Database unavailable", response.data)
        self.assertNotIn(b"test failure", response.data)

    def test_failed_listing_insert_rolls_back_database_changes(self):
        with self.database_connection() as connection:
            count = connection.execute("SELECT COUNT(*) FROM equipment").fetchone()[0]
            connection.execute("""
                CREATE TRIGGER simulate_write_failure AFTER INSERT ON equipment
                BEGIN SELECT RAISE(FAIL, 'test write failure'); END
            """)

        self.sign_in_as(self.owner_id)
        response = self.client.post("/list-item", data=self.listing_form_data())
        self.assertEqual(response.status_code, 503)
        self.assertIn(b"Database unavailable", response.data)
        with self.database_connection() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM equipment").fetchone()[0], count)

    def test_missing_listing_photo_leaves_browse_and_item_detail_usable(self):
        with self.database_connection() as connection:
            connection.execute(
                "UPDATE equipment SET image_path = 'uploads/missing-photo.jpg' WHERE id = ?",
                (self.equipment_id,),
            )
        self.sign_in_as(self.borrower_id)
        for url in ("/browse", f"/equipment/{self.equipment_id}"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"Camera", response.data)
                self.assertNotIn(b"uploads/missing-photo.jpg", response.data)

    def test_listing_photo_upload_displays_replaces_and_removes_safely(self):
        self.sign_in_as(self.owner_id)
        response = self.client.post(
            "/list-item",
            data=self.listing_form_data(
                image=(io.BytesIO(b"\x89PNG\r\n\x1a\nimage-bytes"), "tripod.png")
            ),
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 302)

        with self.database_connection() as connection:
            equipment_id, image_path = connection.execute(
                "SELECT id, image_path FROM equipment ORDER BY id DESC LIMIT 1"
            ).fetchone()
        self.assertTrue(image_path.startswith("uploads/"))
        old_image = os.path.join(
            campusshare.app.config["UPLOAD_FOLDER"],
            os.path.basename(image_path),
        )
        self.assertTrue(os.path.isfile(old_image))

        browse_response = self.client.get("/browse")
        self.assertEqual(browse_response.status_code, 200)
        self.assertIn(image_path.encode(), browse_response.data)
        detail_response = self.client.get(f"/equipment/{equipment_id}")
        self.assertEqual(detail_response.status_code, 200)
        self.assertIn(image_path.encode(), detail_response.data)
        self.assertIn(b"Owner", detail_response.data)
        listings_response = self.client.get("/my-listings")
        self.assertEqual(listings_response.status_code, 200)
        self.assertIn(image_path.encode(), listings_response.data)

        response = self.client.post(
            f"/edit-listing/{equipment_id}",
            data=self.listing_form_data(
                item_name="Updated tripod",
                image=(io.BytesIO(b"\xff\xd8\xffjpeg-bytes"), "replacement.jpg"),
            ),
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(os.path.exists(old_image))

        with self.database_connection() as connection:
            new_image_path = connection.execute(
                "SELECT image_path FROM equipment WHERE id = ?",
                (equipment_id,),
            ).fetchone()[0]
        self.assertTrue(new_image_path.endswith(".jpg"))

        response = self.client.post(
            f"/edit-listing/{equipment_id}",
            data=self.listing_form_data(
                item_name="Updated tripod",
                remove_image="1",
            ),
        )
        self.assertEqual(response.status_code, 302)
        with self.database_connection() as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT image_path FROM equipment WHERE id = ?",
                    (equipment_id,),
                ).fetchone()[0]
            )

    def test_listing_photo_upload_rejects_fake_image_content(self):
        self.sign_in_as(self.owner_id)
        response = self.client.post(
            "/list-item",
            data=self.listing_form_data(
                image=(io.BytesIO(b"not a png"), "fake.png")
            ),
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"not a valid", response.data)
        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM equipment").fetchone()[0],
                1,
            )

    def test_account_deletion_requires_password_and_confirm_word(self):
        self.sign_in_as(self.borrower_id)
        self.assertEqual(self.client.get("/account/delete").status_code, 200)
        self.assertEqual(self.client.post("/account/delete", data={
            "password": "wrong", "confirmation": "DELETE",
        }).status_code, 403)
        self.assertEqual(self.client.post("/account/delete", data={
            "password": "test-password-long", "confirmation": "delete",
        }).status_code, 400)
        with self.database_connection() as connection:
            self.assertIsNone(connection.execute(
                "SELECT deleted_at FROM users WHERE id = ?", (self.borrower_id,)
            ).fetchone()[0])

    def test_account_deletion_blocks_open_rentals_and_preserves_completed_history(self):
        with self.database_connection() as connection:
            connection.execute(
                "INSERT INTO borrowing_requests "
                "(equipment_id, borrower_id, start_date, end_date, status) "
                "VALUES (?, ?, '2026-11-01', '2026-11-02', 'Pending')",
                (self.equipment_id, self.borrower_id),
            )
        self.sign_in_as(self.borrower_id)
        delete_form = {"password": "test-password-long", "confirmation": "DELETE"}
        self.assertEqual(self.client.post("/account/delete", data=delete_form).status_code, 409)
        with self.database_connection() as connection:
            connection.execute("UPDATE borrowing_requests SET status = 'Completed'")
            connection.execute(
                "INSERT INTO messages (sender_id, receiver_id, message_text) "
                "VALUES (?, ?, 'private note')", (self.borrower_id, self.owner_id),
            )
        self.assertEqual(self.client.post("/account/delete", data=delete_form).status_code, 302)
        with self.database_connection() as connection:
            user = connection.execute(
                "SELECT email, student_id, suspended, deleted_at FROM users WHERE id = ?",
                (self.borrower_id,),
            ).fetchone()
            self.assertNotEqual(user[0], "borrower@test.example")
            self.assertNotEqual(user[1], "borrower-1")
            self.assertEqual(user[2], 1)
            self.assertIsNotNone(user[3])
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM borrowing_requests WHERE borrower_id = ?",
                (self.borrower_id,),
            ).fetchone()[0], 1)
            self.assertEqual(connection.execute(
                "SELECT message_text FROM messages WHERE sender_id = ?",
                (self.borrower_id,),
            ).fetchone()[0], "[Message removed]")
        self.assertEqual(self.client.get("/dashboard").status_code, 302)


    def test_retention_expires_rentals_and_preserves_active_ratings(self):
        from pathlib import Path
        from retention_cleanup import cleanup_database

        folder = Path(self.temp_dir.name) / "expired_rental_photos"
        folder.mkdir()

        with self.database_connection() as connection:
            # Simulate the older database schema.
            definition = connection.execute(
                "SELECT sql FROM sqlite_master WHERE name='ratings'"
            ).fetchone()[0]

            connection.execute("DROP TABLE ratings")
            connection.execute(definition.replace(
                "borrowing_request_id INTEGER,",
                "borrowing_request_id INTEGER NOT NULL,"
            ))

            expired_id = connection.execute(
                """
                INSERT INTO borrowing_requests
                (equipment_id, borrower_id, start_date, end_date,
                 status, payment_status, deposit_status)
                VALUES (?, ?, '2023-01-01', '2023-01-03',
                        'Completed', 'Paid', 'Refunded')
                """,
                (self.equipment_id, self.borrower_id)
            ).lastrowid

            protected_id = connection.execute(
                """
                INSERT INTO borrowing_requests
                (equipment_id, borrower_id, start_date, end_date,
                 status, payment_status, deposit_status)
                VALUES (?, ?, '2023-01-01', '2023-01-03',
                        'Completed', 'Paid', 'Held')
                """,
                (self.equipment_id, self.borrower_id)
            ).lastrowid

            connection.execute(
                """
                INSERT INTO ratings
                (borrowing_request_id, rater_id, rated_user_id, rating)
                VALUES (?, ?, ?, 5)
                """,
                (expired_id, self.owner_id, self.borrower_id)
            )

        campusshare.init_db()

        with self.database_connection() as connection:
            column = next(
                row for row in connection.execute("PRAGMA table_info(ratings)")
                if row[1] == "borrowing_request_id"
            )
            self.assertEqual(column[3], 0)

        now = datetime(2026, 12, 31, tzinfo=timezone.utc)

        preview = cleanup_database(
            campusshare.DATABASE, now=now,
            photo_directory=folder, expire_rentals=True
        )
        self.assertEqual(preview["expired_rentals"], 1)

        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM borrowing_requests"
            ).fetchone()[0], 2)

        result = cleanup_database(
            campusshare.DATABASE, apply=True,
            now=now, photo_directory=folder, expire_rentals=True
        )
        self.assertEqual(result["expired_rentals"], 1)

        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT id FROM borrowing_requests"
            ).fetchall(), [(protected_id,)])

            self.assertEqual(connection.execute(
                "SELECT borrowing_request_id, rating FROM ratings"
            ).fetchone(), (None, 5))

            self.assertEqual(connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall(), [])

        self.sign_in_as(self.borrower_id)
        response = self.client.get("/my-reviews")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Expired rental", response.data)


    def test_backup_retention_integration(self):
        import sqlite3
        import sys
        from contextlib import closing
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from database_backup import create_backup, main

        with TemporaryDirectory() as directory:
            root = Path(directory)
            database = create_backup(campusshare.DATABASE, root)
            backups = root / "backups"
            photos = root / "photos"
            photos.mkdir()

            with closing(sqlite3.connect(database)) as connection:
                connection.execute(
                    "INSERT INTO login_attempts "
                    "(email, ip_address, attempted_at) "
                    "VALUES ('expired@example.com', '127.0.0.1', '2000-01-01')"
                )
                connection.commit()

            def remaining():
                with closing(sqlite3.connect(database)) as connection:
                    return connection.execute(
                        "SELECT COUNT(*) FROM login_attempts WHERE email = ?",
                        ("expired@example.com",)
                    ).fetchone()[0]

            command = [
                "database_backup.py",
                "--database", str(database),
                "--destination", str(backups),
                "--inspection-photos", str(photos),
            ]

            with patch.object(sys, "argv", command + ["--retention-preview"]):
                main()

            self.assertEqual(remaining(), 1)

            with patch(
                "database_backup.verify_evidence_backup",
                side_effect=ValueError("Backup verification failed")
            ):
                with patch.object(sys, "argv", command + ["--retention"]):
                    with self.assertRaises(ValueError):
                        main()

            self.assertEqual(remaining(), 1)

            with patch.object(sys, "argv", command + ["--retention"]):
                main()

            self.assertEqual(remaining(), 0)
            self.assertTrue(list(backups.glob("*.zip")))


    def test_retention_preserves_unsettled_financial_records(self):
        from tempfile import TemporaryDirectory
        from retention_cleanup import cleanup_database

        with self.database_connection() as connection:
            for payment, deposit in (
                ("Declared", "Pending"),
                ("Paid", "Declared"),
            ):
                connection.execute(
                    """
                    INSERT INTO borrowing_requests (
                        equipment_id, borrower_id, start_date,
                        end_date, status, payment_status,
                        deposit_status, damage_report
                    )
                    VALUES (?, ?, '2020-01-01', '2020-01-03',
                            'Completed', ?, ?, 'Protected evidence')
                    """,
                    (self.equipment_id, self.borrower_id, payment, deposit)
                )

        with TemporaryDirectory() as photos:
            counts = cleanup_database(
                campusshare.DATABASE,
                apply=True,
                photo_directory=photos,
                expire_rentals=True,
            )

        self.assertEqual(counts["expired_rentals"], 0)
        self.assertEqual(counts["old_rental_details_redacted"], 0)

        with self.database_connection() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM borrowing_requests "
                    "WHERE damage_report = 'Protected evidence'"
                ).fetchone()[0],
                2,
            )

    def test_retention_cleanup_previews_without_changing_rows(self):
        from retention_cleanup import cleanup_database
        with self.database_connection() as connection:
            connection.execute(
                "INSERT INTO login_attempts (email, ip_address, attempted_at) "
                "VALUES ('old@test.example', '127.0.0.1', '2020-01-01')"
            )
        counts = cleanup_database(campusshare.DATABASE, apply=False)
        self.assertEqual(counts["login_attempts"], 1)
        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM login_attempts"
            ).fetchone()[0], 1)

    def test_retention_cleanup_applies_only_eligible_rows(self):
        from retention_cleanup import cleanup_database
        with self.database_connection() as connection:
            connection.execute(
                "INSERT INTO messages (sender_id, receiver_id, message_text, created_at) "
                "VALUES (?, ?, 'old message', '2020-01-01')",
                (self.owner_id, self.borrower_id),
            )
            connection.execute(
                "INSERT INTO messages (sender_id, receiver_id, message_text, created_at) "
                "VALUES (?, ?, 'recent message', '2026-11-01')",
                (self.owner_id, self.borrower_id),
            )
            connection.execute(
                "INSERT INTO borrowing_requests "
                "(equipment_id, borrower_id, start_date, end_date, status, "
                "damage_report, damage_dispute_status) "
                "VALUES (?, ?, '2020-01-01', '2020-01-03', 'Completed', "
                "'private history', 'Not Disputed')",
                (self.equipment_id, self.borrower_id),
            )
            completed_id = connection.execute(
                "SELECT max(id) FROM borrowing_requests"
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO borrowing_requests "
                "(equipment_id, borrower_id, start_date, end_date, status, "
                "damage_report, damage_dispute_status) "
                "VALUES (?, ?, '2020-01-01', '2020-01-03', 'Completed', "
                "'keep pending evidence', 'Pending')",
                (self.equipment_id, self.borrower_id),
            )
        counts = cleanup_database(campusshare.DATABASE, apply=True)
        self.assertEqual(counts["messages"], 1)
        self.assertEqual(counts["old_rental_details_redacted"], 1)
        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT message_text FROM messages"
            ).fetchall(), [("recent message",)])
            self.assertEqual(connection.execute(
                "SELECT damage_report FROM borrowing_requests WHERE id = ?",
                (completed_id,),
            ).fetchone()[0], "")
            self.assertEqual(connection.execute(
                "SELECT damage_report FROM borrowing_requests "
                "WHERE damage_dispute_status = 'Pending'"
            ).fetchone()[0], "keep pending evidence")
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM borrowing_requests"
            ).fetchone()[0], 2)


    def test_retention_preserves_protected_inspection_photos(self):
        from pathlib import Path
        from retention_cleanup import cleanup_database

        folder = Path(self.temp_dir.name) / "retention_photos"
        folder.mkdir()

        scenarios = (
            ("expired.jpg", "2023-12-30", "Not Disputed", None),
            ("recent.jpg", "2026-11-01", "Not Disputed", None),
            ("disputed.jpg", "2023-12-30", "Pending", None),
            ("review.jpg", "2023-12-30", "Not Disputed", "2024-01-01"),
        )

        with self.database_connection() as connection:
            for filename, end_date, dispute, review in scenarios:
                request_id = connection.execute(
                    """
                    INSERT INTO borrowing_requests
                    (equipment_id, borrower_id, start_date, end_date,
                     status, payment_status, deposit_status,
                     damage_dispute_status, unreturned_review_opened_at)
                    VALUES (?, ?, ?, ?, 'Completed', 'Paid', 'Refunded', ?, ?)
                    """,
                    (self.equipment_id, self.borrower_id,
                     end_date, end_date, dispute, review)
                ).lastrowid

                connection.execute(
                    """
                    INSERT INTO rental_condition_photos
                    (borrowing_request_id, uploaded_by, stage, image_path)
                    VALUES (?, ?, 'pickup', ?)
                    """,
                    (request_id, self.borrower_id, filename)
                )

                (folder / filename).write_bytes(b"temporary test photo")

        now = datetime(2026, 12, 31, tzinfo=timezone.utc)

        preview = cleanup_database(
            campusshare.DATABASE, now=now, photo_directory=folder
        )

        self.assertEqual(preview["expired_photo_files"], 1)
        self.assertEqual(len(list(folder.glob("*.jpg"))), 4)

        result = cleanup_database(
            campusshare.DATABASE, apply=True,
            now=now, photo_directory=folder
        )

        self.assertEqual(result["expired_photo_records"], 1)
        self.assertEqual(result["expired_photo_files"], 1)
        self.assertFalse((folder / "expired.jpg").exists())

        for filename in ("recent.jpg", "disputed.jpg", "review.jpg"):
            self.assertTrue((folder / filename).exists())

        with self.database_connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM rental_condition_photos"
            ).fetchone()[0], 3)

        self.assertEqual(
            cleanup_database(
                campusshare.DATABASE, apply=True,
                now=now, photo_directory=folder
            )["expired_photo_files"],
            0
        )

    def test_unknown_url_uses_styled_not_found_page(self):
        response = self.client.get("/does-not-exist")
        self.assertEqual(response.status_code, 404)
        self.assertIn(b"error-container", response.data)
        self.assertIn(b"Page not found", response.data)


if __name__ == "__main__":
    unittest.main()
