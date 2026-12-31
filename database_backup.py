import argparse
from contextlib import closing
from datetime import datetime
import os
import sqlite3
from shutil import copyfileobj
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


PROJECT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(PROJECT_DIRECTORY, "campusshare.db")
BACKUP_DIRECTORY = os.path.join(PROJECT_DIRECTORY, "backups")


def create_backup(database_path=DATABASE_PATH, backup_directory=BACKUP_DIRECTORY):
    if not os.path.isfile(database_path):
        raise FileNotFoundError(f"Database not found: {database_path}")

    os.makedirs(backup_directory, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup_path = os.path.join(backup_directory, f"campusshare-{timestamp}.db")

    with closing(sqlite3.connect(database_path)) as source:
        with closing(sqlite3.connect(backup_path)) as destination:
            source.backup(destination)
            destination.commit()

    return backup_path


def create_evidence_backup(database_path, backup_directory, photo_directory, listing_photo_directory=None):
    """Publish a SQLite snapshot and its referenced inspection photos together."""
    destination = Path(backup_directory)
    destination.mkdir(parents=True, exist_ok=True)
    photo_directory = Path(photo_directory).resolve()

    with TemporaryDirectory(dir=destination) as staging:
        snapshot = Path(create_backup(database_path, staging))
        with closing(sqlite3.connect(snapshot)) as database:
            filenames = database.execute(
                "SELECT DISTINCT image_path FROM rental_condition_photos"
            ).fetchall()

            listing_files = []
            if listing_photo_directory is not None:
                listing_files = database.execute(
                    "SELECT DISTINCT image_path FROM equipment WHERE image_path LIKE 'uploads/%'"
                ).fetchall()

        bundle = snapshot.with_suffix(".zip")
        with ZipFile(bundle, "w", compression=ZIP_DEFLATED) as archive:
            archive.write(snapshot, "campusshare.db")
            for (filename,) in filenames:
                photo = (photo_directory / filename).resolve()
                if (
                    Path(filename).name != filename
                    or photo.parent != photo_directory
                    or photo.suffix.lower() != ".jpg"
                ):
                    raise ValueError("Invalid inspection photo path in database.")
                archive.write(photo, f"inspection_photos/{filename}")


            if listing_photo_directory is not None:
                listing_root = Path(listing_photo_directory).resolve()

                for (image_path,) in listing_files:
                    filename = image_path.removeprefix("uploads/")
                    photo = (listing_root / filename).resolve()

                    if (
                        not filename
                        or "/" in filename
                        or chr(92) in filename
                        or ":" in filename
                        or photo.parent != listing_root
                        or photo.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}
                    ):
                        raise ValueError("Invalid listing photo path in database.")

                    archive.write(photo, f"static/uploads/{filename}")

        published = destination / bundle.name
        os.replace(bundle, published)
        return published



def verify_evidence_backup(backup_path):
    """Verify archive integrity and the restored SQLite database."""
    with TemporaryDirectory() as directory:
        snapshot = Path(directory) / "restored.db"

        with ZipFile(backup_path) as archive:
            if archive.testzip() is not None:
                raise ValueError("Backup ZIP integrity check failed.")

            with archive.open("campusshare.db") as source:
                with snapshot.open("wb") as destination:
                    copyfileobj(source, destination)

        with closing(sqlite3.connect(snapshot)) as connection:
            if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Backup database integrity check failed.")


def run_retention(database_path, backup_directory, photo_directory, *, apply=False):
    from retention_cleanup import cleanup_database, cleanup_backup_directory
    from security_logs import cleanup_security_logs

    log_directory = Path(database_path).resolve().parent / "instance" / "security_logs"

    counts = cleanup_database(
        database_path,
        apply=apply,
        photo_directory=photo_directory,
        expire_rentals=True,
    )

    print("Retention applied." if apply else "Retention preview only.")
    for category, count in counts.items():
        print(f"{category}: {count}")

    print("Security logs:", cleanup_security_logs(log_directory, apply=apply))
    print("Backup rotation:", cleanup_backup_directory(backup_directory, apply=apply))


def main():
    parser = argparse.ArgumentParser(description="Create a consistent SQLite backup.")
    parser.add_argument(
        "--database",
        default=DATABASE_PATH,
        help="Source database path (defaults to campusshare.db).",
    )
    parser.add_argument(
        "--destination",
        default=BACKUP_DIRECTORY,
        help="Directory to store the timestamped backup.",
    )
    parser.add_argument(
        "--inspection-photos",
        help="Include referenced inspection photos from this private directory.",
    )
    retention = parser.add_mutually_exclusive_group()
    retention.add_argument("--retention-preview", action="store_true")
    retention.add_argument("--retention", action="store_true")

    arguments = parser.parse_args()

    if (arguments.retention or arguments.retention_preview) and not arguments.inspection_photos:
        parser.error("Retention requires a complete evidence backup.")

    if arguments.inspection_photos:
        listing_directory = Path(arguments.database).resolve().parent / "static" / "uploads"
        try:
            backup_path = create_evidence_backup(
                arguments.database, arguments.destination,
                arguments.inspection_photos, listing_directory
            )
        except (OSError, ValueError):
            fallback = create_backup(arguments.database, arguments.destination)
            print(f"Database-only backup preserved: {fallback}")
            raise
    else:
        backup_path = create_backup(arguments.database, arguments.destination)
    print(f"Database backup created: {backup_path}")

    if arguments.retention or arguments.retention_preview:
        verify_evidence_backup(backup_path)
        print("Backup verification: PASS")

        run_retention(
            arguments.database,
            arguments.destination,
            arguments.inspection_photos,
            apply=arguments.retention,
        )



if __name__ == "__main__":
    main()
