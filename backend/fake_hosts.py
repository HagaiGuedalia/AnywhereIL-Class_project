"""In-memory host_profiles table for the API tests. Not used by the application."""

from types import SimpleNamespace

from postgrest.exceptions import APIError


class FakeHosts:
    def __init__(self, *rows, error=None):
        self.rows = [dict(row) for row in rows]
        self.error = error
        self.calls = []

    def table(self, name):
        assert name == "host_profiles"
        return _Query(self)

    def rpc(self, name, params):
        self.calls.append((name, params))
        return SimpleNamespace(execute=lambda: self._approve(params))

    def _approve(self, params):
        # Like public.approve_host in database/007_host_integrity.sql.
        if self.error:
            raise self.error
        row = self.find(params["p_host"])
        if row is None or row["application_status"] != "pending":
            raise APIError({"code": "23514", "message": "secret-detail"})
        row["application_status"] = "approved"
        return SimpleNamespace(data={"user_id": row["user_id"], "application_status": "approved"})

    def find(self, user_id):
        return next((row for row in self.rows if row["user_id"] == str(user_id)), None)


class _Query:
    def __init__(self, database):
        self.database = database
        self.changes = None
        self.filters = []
        self.sort = []
        self.window = None

    def select(self, columns, count=None, head=False):
        self.columns = columns.split(",")
        self.count, self.head = count, head
        return self

    def update(self, changes):
        self.changes = changes
        return self

    def eq(self, column, value):
        self.filters.append((column, [value]))
        return self

    def in_(self, column, values):
        self.filters.append((column, values))
        return self

    def order(self, column):
        self.sort.append(column)
        return self

    def range(self, first, last):
        self.window = slice(first, last + 1)
        return self

    def execute(self):
        if self.database.error:
            raise self.database.error
        rows = [row for row in self.database.rows if all(row[name] in values for name, values in self.filters)]
        if self.changes is not None:
            for row in rows:
                row.update(self.changes)
            return SimpleNamespace(data=[dict(row) for row in rows])
        if self.count:
            return SimpleNamespace(data=[] if self.head else rows, count=len(rows))
        if self.sort:
            rows.sort(key=lambda row: [row[column] for column in self.sort])
        if self.window:
            rows = rows[self.window]
        return SimpleNamespace(data=[{name: row[name] for name in self.columns} for row in rows])
