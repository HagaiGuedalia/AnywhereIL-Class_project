"""Small exclusive-lease SQLite pool for the single-process development app."""
from pathlib import Path
from queue import LifoQueue
import sqlite3


class SQLitePool:
    def __init__(self, path, size=16):
        self.path = Path(path).resolve()
        self.available = LifoQueue(maxsize=size)
        self.connections = []
        try:
            for _ in range(size):
                conn = sqlite3.connect(str(self.path),timeout=20,isolation_level=None,check_same_thread=False)
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA foreign_keys=ON")
                self.connections.append(conn)
                self.available.put(conn)
        except BaseException:
            self.close()
            raise

    def acquire(self):
        # The pool is at least the AnyIO worker count; a connection is never
        # shared concurrently. A bounded timeout still fails safely on misuse.
        return self.available.get(timeout=20)

    def release(self, conn):
        if conn.in_transaction:
            conn.rollback()
        self.available.put_nowait(conn)

    def close(self):
        for conn in self.connections:
            conn.close()
        self.connections.clear()
