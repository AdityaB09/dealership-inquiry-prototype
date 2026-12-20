from contextlib import closing
import hashlib
import json
import os
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit


def default_store():
    root = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    return root / "DealershipInquiry" / "submissions.sqlite3"


def inquiry_key(homepage, vehicle, evidence, email, phone):
    host = (urlsplit(homepage).hostname or "").lower()
    host = host.removeprefix("www.")
    vin = str(evidence.get("vin") or "").strip().upper()
    stock = str(evidence.get("stock") or
                evidence.get("stock_number") or "").strip().upper()

    identity = vin or stock or vehicle.split("?")[0].split("#")[0]

    data = json.dumps([
        host,
        identity,
        email.strip().lower(),
        "".join(c for c in phone if c.isdigit())
    ], separators=(",", ":"))

    return hashlib.sha256(data.encode("utf-8")).hexdigest()


class SubmissionStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS submissions (
                    inquiry_key TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def reserve(self, key):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            cursor = db.execute("""
                INSERT OR IGNORE INTO submissions
                (inquiry_key, status)
                VALUES (?, 'RESERVED')
            """, (key,))
            return cursor.rowcount == 1

    def reserve_verified_retry(self, key):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            cursor = db.execute(
                "UPDATE submissions SET status = 'RESERVED', "
                "updated_at = CURRENT_TIMESTAMP "
                "WHERE inquiry_key = ? "
                "AND status = 'VERIFIED_PRECLICK_FAILURE'",
                (key,)
            )
            return cursor.rowcount == 1

    def status(self, key):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            row = db.execute("""
                SELECT status FROM submissions
                WHERE inquiry_key = ?
            """, (key,)).fetchone()

        return row[0] if row else None

    def finish(self, key, status):
        if status not in (
            "CONFIRMED", "ACCEPTED", "UNVERIFIED", "FAILED_SUBMISSION", "FAILED_VALIDATION", "VERIFIED_PRECLICK_FAILURE"
        ):
            raise ValueError("Invalid submission status")

        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.execute("""
                UPDATE submissions
                SET status = ?, updated_at = CURRENT_TIMESTAMP
                WHERE inquiry_key = ? AND status = 'RESERVED'
            """, (status, key))
