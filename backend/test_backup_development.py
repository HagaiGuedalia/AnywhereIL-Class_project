import pathlib
from contextlib import closing
import sqlite3
import tempfile
import unittest
from backup_development import backup, restore


class BackupTests(unittest.TestCase):
    def test_online_backup_and_restore_preserve_committed_records(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            source = root / "source.sqlite3"
            with closing(sqlite3.connect(source)) as conn:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("CREATE TABLE sample(id INTEGER PRIMARY KEY, value TEXT)")
                conn.execute("INSERT INTO sample VALUES(1,?)", ("פרטי בדיקה",))
                conn.commit()
            snapshot = backup(source, root / "backups")
            recovered = restore(snapshot, root / "recovered.sqlite3")
            with closing(sqlite3.connect(recovered)) as conn:
                self.assertEqual(conn.execute("SELECT value FROM sample").fetchone()[0], "פרטי בדיקה")
                self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            with self.assertRaises(FileExistsError):
                restore(snapshot, recovered)
            with closing(sqlite3.connect(source)) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM sample").fetchone()[0], 1)

    def test_missing_source_is_not_created(self):
        with tempfile.TemporaryDirectory() as folder:
            missing = pathlib.Path(folder) / "missing.sqlite3"
            with self.assertRaises(FileNotFoundError):
                backup(missing, pathlib.Path(folder) / "backups")
            self.assertFalse(missing.exists())
