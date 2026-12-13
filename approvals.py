import hashlib
import os
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from urllib.parse import quote

from pydantic import BaseModel, Field, field_validator
from database import get_connection


class ApprovalCreate(BaseModel):
    action: str = Field(min_length=3, max_length=100)
    job_title: str = Field(min_length=1, max_length=300)
    company: str = Field(default="", max_length=300)
    destination: str = Field(default="", max_length=1000)
    details: str = Field(default="", max_length=3000)

    @field_validator("destination")
    @classmethod
    def validate_destination(cls, value):
        value = value.strip()
        if not value:
            return value
        from urllib.parse import urlsplit
        parsed = urlsplit(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("Destination must be a valid HTTP or HTTPS URL.")
        return value


class ApprovalDecision(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    decision: str


def init_approval_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS approval_requests (
                id TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                job_title TEXT NOT NULL,
                company TEXT NOT NULL DEFAULT '',
                destination TEXT NOT NULL DEFAULT '',
                details TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Pending',
                token_hash TEXT,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                resolved_at TEXT,
                notification_status TEXT NOT NULL DEFAULT 'not_configured'
            )
        """)
        conn.commit()


def _send_notification(data, token):
    keys = ("JOBHUNT_SMTP_HOST", "JOBHUNT_SMTP_PORT", "JOBHUNT_SMTP_USER",
            "JOBHUNT_SMTP_PASSWORD", "JOBHUNT_NOTIFY_EMAIL", "JOBHUNT_FRONTEND_URL")
    if not all(os.getenv(key) for key in keys):
        return "not_configured"
    frontend = os.getenv("JOBHUNT_FRONTEND_URL").rstrip("/")
    link = f"{frontend}/#approval={quote(token)}"
    msg = EmailMessage()
    msg["Subject"] = f"JOBHUNT AI approval needed: {data.job_title}"
    msg["From"] = os.getenv("JOBHUNT_SMTP_USER")
    msg["To"] = os.getenv("JOBHUNT_NOTIFY_EMAIL")
    msg.set_content(
        "JOBHUNT AI prepared an external action. Nothing has been submitted.\n\n"
        f"Action: {data.action}\nJob: {data.job_title}\nCompany: {data.company or 'Not specified'}\n"
        f"Destination: {data.destination or 'Not specified'}\nDetails: {data.details or 'None'}\n\n"
        "Open JOBHUNT AI to review and approve this exact request:\n" + link +
        "\n\nThis one-time link expires in 24 hours."
    )
    try:
        with smtplib.SMTP(os.getenv("JOBHUNT_SMTP_HOST"), int(os.getenv("JOBHUNT_SMTP_PORT")), timeout=15) as server:
            server.starttls()
            server.login(os.getenv("JOBHUNT_SMTP_USER"), os.getenv("JOBHUNT_SMTP_PASSWORD"))
            server.send_message(msg)
        return "sent"
    except Exception:
        return "failed"


def create_approval_request(data):
    token = secrets.token_urlsafe(32)
    request_id = secrets.token_hex(12)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=24)
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO approval_requests
            (id, action, job_title, company, destination, details, status, token_hash,
             expires_at, created_at, notification_status)
            VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?, 'sending')
        """, (request_id, data.action, data.job_title, data.company, data.destination,
              data.details, hashlib.sha256(token.encode()).hexdigest(),
              expires.isoformat(), now.isoformat()))
        conn.commit()
    notification = _send_notification(data, token)
    with get_connection() as conn:
        conn.execute("UPDATE approval_requests SET notification_status=? WHERE id=?",
                     (notification, request_id))
        conn.commit()
    return {"id": request_id, "status": "Pending", "notification_status": notification,
            "expires_at": expires.isoformat()}


def list_approval_requests():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT id, action, job_title, company, destination, details, status,
                   expires_at, created_at, resolved_at, notification_status
            FROM approval_requests ORDER BY created_at DESC
        """).fetchall()
        return [dict(row) for row in rows]


def resolve_approval(token, decision):
    if decision not in ("Approved", "Rejected"):
        raise ValueError("Decision must be Approved or Rejected.")
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    now = datetime.now(timezone.utc)
    with get_connection() as conn:
        # Serialize decisions so simultaneous requests cannot consume one token twice.
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM approval_requests WHERE token_hash = ?", (token_hash,)).fetchone()
        if row is None or row["status"] != "Pending":
            conn.rollback()
            raise ValueError("Invalid, expired, or already-used approval link.")
        if datetime.fromisoformat(row["expires_at"]) <= now:
            conn.execute("UPDATE approval_requests SET status='Expired', token_hash=NULL WHERE id=? AND status='Pending'", (row["id"],))
            conn.commit()
            raise ValueError("This approval link has expired.")
        cursor = conn.execute("""
            UPDATE approval_requests SET status=?, token_hash=NULL, resolved_at=?
            WHERE id=? AND status='Pending' AND token_hash=?
        """, (decision, now.isoformat(), row["id"], token_hash))
        if cursor.rowcount != 1:
            conn.rollback()
            raise ValueError("This approval request has already been resolved.")
        conn.commit()
    return {"id": row["id"], "status": decision,
            "message": "Decision recorded. JOBHUNT AI has not submitted anything; the application still requires a supported submission step."}
