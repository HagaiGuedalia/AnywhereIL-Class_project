from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest
from sqlite_pool import SQLitePool


class PoolTests(unittest.TestCase):
    def test_exclusive_concurrent_leases_and_rollback(self):
        with tempfile.TemporaryDirectory() as directory:
            pool = SQLitePool(Path(directory)/"test.db",size=4)
            conn = pool.acquire()
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("CREATE TABLE values_table(id INTEGER PRIMARY KEY)")
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("INSERT INTO values_table VALUES(1)")
            pool.release(conn)
            def sample(_):
                conn = pool.acquire()
                try:
                    self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0],1)
                    return conn.execute("SELECT count(*) FROM values_table").fetchone()[0]
                finally:
                    pool.release(conn)
            try:
                with ThreadPoolExecutor(max_workers=12) as executor:
                    self.assertEqual(list(executor.map(sample,range(60))),[0]*60)
            finally:
                pool.close()
