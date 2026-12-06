# shared/db_pymssql.py

import logging
import os
import time
from contextlib import contextmanager

import pymssql

# The serverless database auto-pauses after 15 idle minutes. The first
# connection after a pause fails (error 40613 "database not currently
# available") while it resumes, which takes up to about a minute. Retrying the
# *connect* step is always safe: no SQL has run yet, so nothing can be applied
# twice.
CONNECT_RETRY_DELAYS = (3, 5, 8, 10, 12, 15)  # seconds; ~53s total


class AzureSQLDB:
    def __init__(self, connect=None, sleep=None):
        # Accept pyodbc-style "host,port" as well as a plain host name.
        host = (os.getenv("DB_HOST") or "").strip()
        self.server, _, port = host.partition(",")
        self.port = port.strip() or "1433"
        self.database = os.getenv("DB_NAME")
        self.user = os.getenv("DB_USER")
        self.password = os.getenv("DB_PASS")
        self._connect = connect or pymssql.connect
        self._sleep = sleep or time.sleep

        if not all([self.server, self.database, self.user, self.password]):
            missing = [k for k in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASS") if not os.getenv(k)]
            raise RuntimeError(f"Missing required environment variable(s): {', '.join(missing)}")

    def _open(self):
        attempts = len(CONNECT_RETRY_DELAYS) + 1
        for attempt in range(1, attempts + 1):
            try:
                return self._connect(
                    server=self.server,
                    port=self.port,
                    user=self.user,
                    password=self.password,
                    database=self.database,
                    login_timeout=30,
                )
            except (pymssql.OperationalError, pymssql.InterfaceError) as e:
                if attempt == attempts:
                    raise
                delay = CONNECT_RETRY_DELAYS[attempt - 1]
                logging.warning(
                    "DB connect attempt %d/%d failed (%s); database may be resuming. Retrying in %ss.",
                    attempt, attempts, e, delay,
                )
                self._sleep(delay)

    @contextmanager
    def get_connection(self):
        conn = self._open()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def get_cursor(self):
        """Yields a dict cursor. Rolls back on error; always closes."""
        with self.get_connection() as conn:
            cursor = conn.cursor(as_dict=True)
            try:
                yield cursor
            except Exception:
                conn.rollback()
                raise
            finally:
                cursor.close()

    def execute(self, sql, params=()):
        """Run INSERT/UPDATE/DELETE, commit, and return the affected row count."""
        with self.get_cursor() as cursor:
            if params:
                cursor.execute(sql, params)
            else:
                cursor.execute(sql)
            cursor.connection.commit()
            return cursor.rowcount

    def fetch_all(self, sql, params=()):
        """Run a SELECT and return a list of dicts (column name -> value)."""
        with self.get_cursor() as cursor:
            if params:
                cursor.execute(sql, params)
            else:
                cursor.execute(sql)
            return cursor.fetchall()
