import math
import os
import platform
import statistics
import tempfile
import time

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from threading import Barrier, Thread
from urllib.request import build_opener, ProxyHandler

from werkzeug.serving import make_server, WSGIRequestHandler


LISTING_COUNT = 1000
CONCURRENT_USERS = 50
REQUESTS_PER_USER = 5
TARGET = 2.0


class QuietHandler(WSGIRequestHandler):
    def log_request(self, *args, **kwargs):
        pass


def p95(samples):
    return sorted(samples)[math.ceil(len(samples) * 0.95) - 1]


def main():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        database_path = str(root / "performance.db")

        import database

        original_connect = database.connect_database

        def isolated_connect(path, *args, **kwargs):
            return original_connect(database_path, *args, **kwargs)

        database.connect_database = isolated_connect

        os.environ["FLASK_SECRET_KEY"] = os.urandom(32).hex()
        os.environ["CAMPUSSHARE_ENV"] = "development"
        os.environ["CAMPUSSHARE_TRUSTED_PROXY_HOPS"] = "0"

        import app as application

        application.DATABASE = database_path
        application.app.config["UPLOAD_FOLDER"] = str(root / "uploads")
        application.init_db()

        start = (date.today() - timedelta(days=30)).isoformat()
        end = (date.today() + timedelta(days=365)).isoformat()

        with closing(original_connect(database_path)) as connection:
            owner_id = connection.execute(
                """
                INSERT INTO users (
                    name, email, student_id, password, email_verified
                )
                VALUES (
                    'Benchmark Owner', 'benchmark@example.test',
                    'benchmark-owner', 'not-used', 1
                )
                """
            ).lastrowid

            connection.executemany(
                """
                INSERT INTO equipment (
                    owner_id, item_name, category, description,
                    condition, sharing_type, price, deposit,
                    available_from, available_until, location
                )
                VALUES (?, ?, 'Equipment', 'Performance test item',
                        'Good', 'Free', 0, 0, ?, ?, 'Campus')
                """,
                [
                    (owner_id, f"Benchmark item {i}", start, end)
                    for i in range(LISTING_COUNT)
                ]
            )

            connection.commit()

            count = connection.execute(
                "SELECT COUNT(*) FROM equipment"
            ).fetchone()[0]

        server = make_server(
            "127.0.0.1", 0, application.app,
            threaded=True,
            request_handler=QuietHandler
        )

        base_url = f"http://127.0.0.1:{server.server_port}"

        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()

        barrier = Barrier(CONCURRENT_USERS)

        def simulated_user(user_id):
            opener = build_opener(ProxyHandler({}))
            results = []

            for index in range(REQUESTS_PER_USER):
                page = (user_id % 42) + 1

                if (user_id + index) % 2 == 0:
                    category = "Search"
                    path = f"/browse?q=Benchmark&page={page}"
                else:
                    category = "Browse"
                    path = f"/browse?category=Equipment&page={page}"

                barrier.wait(timeout=60)

                url = base_url + path
                started = time.perf_counter()

                try:
                    with opener.open(url, timeout=30) as response:
                        body = response.read()

                        if (
                            response.status != 200
                            or response.geturl() != url
                            or b"Benchmark item" not in body
                        ):
                            raise RuntimeError("Unexpected page response")

                    error = None

                except Exception as exc:
                    error = str(exc)

                elapsed = time.perf_counter() - started
                results.append((category, elapsed, error))

            return results

        try:
            print("Environment:", platform.platform())
            print("Python:", platform.python_version())
            print("Logical CPUs:", os.cpu_count())
            print("Connection: actual HTTP over localhost")
            print("Listings:", count)
            print("Concurrent simulated users:", CONCURRENT_USERS)

            with ThreadPoolExecutor(max_workers=CONCURRENT_USERS) as executor:
                results = [
                    sample
                    for user_results in executor.map(
                        simulated_user, range(CONCURRENT_USERS)
                    )
                    for sample in user_results
                ]

            errors = [error for _, _, error in results if error]
            samples = [
                elapsed for _, elapsed, error in results if not error
            ]

            print("Total requests:", len(results))
            print("Successful requests:", len(samples))
            print("Failed requests:", len(errors))

            if not samples:
                print("RESULT: FAIL")
                return 1

            print(f"Median response: {statistics.median(samples):.3f}s")
            print(f"P95 response: {p95(samples):.3f}s")
            print(f"Maximum response: {max(samples):.3f}s")

            for category in ("Browse", "Search"):
                group = [
                    elapsed for name, elapsed, error in results
                    if name == category and not error
                ]
                if group:
                    print(f"{category} p95: {p95(group):.3f}s")

            within_target = sum(value <= TARGET for value in samples)

            print(
                f"Requests within 2 seconds: "
                f"{100 * within_target / len(results):.2f}%"
            )

            for error in errors[:5]:
                print("Request error:", error)

            passed = not errors and p95(samples) <= TARGET

            print("RESULT:", "PASS" if passed else "FAIL")
            return 0 if passed else 1

        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    raise SystemExit(main())
