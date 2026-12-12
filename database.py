import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "DATA" / "jobhunt.db"

def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection

def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                job_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                company TEXT,
                location TEXT,
                url TEXT,
                status TEXT NOT NULL DEFAULT 'Saved',
                notes TEXT DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()

def list_applications():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM applications ORDER BY updated_at DESC"
        ).fetchall()
        return [dict(row) for row in rows]

def upsert_application(job):
    required = ("job_id", "title")
    if not all(str(job.get(k, "")).strip() for k in required):
        raise ValueError("job_id and title are required.")
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO applications
                (job_id, title, company, location, url, status, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(job_id) DO UPDATE SET
                title=excluded.title,
                company=excluded.company,
                location=excluded.location,
                url=excluded.url,
                status=excluded.status,
                notes=excluded.notes,
                updated_at=CURRENT_TIMESTAMP
        """, (
            str(job["job_id"]), str(job["title"]),
            str(job.get("company", "")), str(job.get("location", "")),
            str(job.get("url", "")), str(job.get("status", "Saved")),
            str(job.get("notes", ""))
        ))
        conn.commit()
    return next((x for x in list_applications() if x["job_id"] == str(job["job_id"])), None)

def update_application(job_id, status=None, notes=None):
    allowed = {"Saved", "Not applied", "Applied", "Interview", "Rejected", "Offer"}
    if status is not None and status not in allowed:
        raise ValueError("Invalid application status.")
    with get_connection() as conn:
        current = conn.execute(
            "SELECT * FROM applications WHERE job_id = ?", (str(job_id),)
        ).fetchone()
        if current is None:
            return None
        conn.execute("""
            UPDATE applications
            SET status=?, notes=?, updated_at=CURRENT_TIMESTAMP
            WHERE job_id=?
        """, (
            status if status is not None else current["status"],
            notes if notes is not None else current["notes"],
            str(job_id)
        ))
        conn.commit()
    return next((x for x in list_applications() if x["job_id"] == str(job_id)), None)

def delete_application(job_id):
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM applications WHERE job_id = ?", (str(job_id),)
        )
        conn.commit()
        return cursor.rowcount > 0
