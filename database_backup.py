import argparse
from contextlib import closing
from datetime import datetime
import os
import sqlite3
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
    arguments = parser.parse_args()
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


if __name__ == "__main__":
    main()
