import os
import sqlite3
import tempfile
import unittest

from pathlib import Path
from zipfile import ZipFile

from database_backup import create_backup, create_evidence_backup


class DatabaseBackupTests(unittest.TestCase):
    def test_backup_is_a_valid_copy_of_the_source_database(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source_path = os.path.join(temp_dir, "source.db")
            backup_dir = os.path.join(temp_dir, "backups")
            connection = sqlite3.connect(source_path)
            try:
                connection.execute("CREATE TABLE sample (value TEXT NOT NULL)")
                connection.execute("INSERT INTO sample VALUES ('preserved')")
                connection.commit()
            finally:
                connection.close()

            backup_path = create_backup(source_path, backup_dir)

            connection = sqlite3.connect(backup_path)
            try:
                self.assertEqual(
                    connection.execute("PRAGMA integrity_check").fetchone()[0],
                    "ok",
                )
                self.assertEqual(
                    connection.execute("SELECT value FROM sample").fetchone()[0],
                    "preserved",
                )
            finally:
                connection.close()


    def test_evidence_backup_includes_only_referenced_photos(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.db"
            photos = root / "photos"
            photos.mkdir()
            (photos / "evidence.jpg").write_bytes(b"evidence")
            (photos / "unreferenced.jpg").write_bytes(b"unreferenced")
            with sqlite3.connect(source) as connection:
                connection.execute("CREATE TABLE rental_condition_photos (image_path TEXT)")
                connection.execute("INSERT INTO rental_condition_photos VALUES ('evidence.jpg')")
            connection.close()
            bundle = create_evidence_backup(source, root / "backups", photos)
            with ZipFile(bundle) as archive:
                self.assertEqual(
                    archive.namelist(),
                    ["campusshare.db", "inspection_photos/evidence.jpg"],
                )
                self.assertEqual(archive.read("inspection_photos/evidence.jpg"), b"evidence")

            (photos / "evidence.jpg").unlink()
            with self.assertRaises(FileNotFoundError):
                create_evidence_backup(source, root / "backups", photos)
            self.assertEqual(list((root / "backups").iterdir()), [bundle])


if __name__ == "__main__":
    unittest.main()
