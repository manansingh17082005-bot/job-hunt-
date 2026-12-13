import hashlib
import os
import secrets
import smtplib
import sqlite3
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from urllib.parse import quote

from database import get_connection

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

def _send_notification(job_title, company, action, destination, details, token):
    required = ["JOBHUNT_SMTP_HOST", "JOBHUNT_SMTP_PORT", "JOBHUNT_SMTP_USER",
                "JOBHUNT_SMTP_PASSWORD", "JOBHUNT_NOTIFY_EMAIL", "JOBHUNT_FRONTEND_URL"]
    if not all(os.getenv(key) for key in required):
        return "not_configured"
    frontend = os.getenv("JOBHUNT_FRONTEND_URL").rstrip("/")
    link = f"{frontend}/?approval={quote(token)}"
    message = EmailMessage()
    message["Subject"] = f"JOBHUNT AI approval needed: {job_title}"
    message["From"] = os.getenv("JOBHUNT_SMTP_USER")
    message["To"] = os.getenv("JOBHUNT_NOTIFY_EMAIL")
    message.set_content(
        "JOBHUNT AI has prepared an external action and is waiting for your approval.\n\n"
        f"Action: {action}\nJob: {job_title}\nCompany: {company or 'Not specified'}\n"
        f"Destination: {destination or 'Not specified'}\nDetails: {details or 'No extra details'}\n\n"
        "Nothing has been sent or submitted. Review the request and confirm inside JOBHUNT AI:\n"
        f"{link}\n\nThis one-time approval link expires in 24 hours. If you did not request this, ignore it."
    )
    try:
        with smtplib.SMTP(os.getenv("JOBHUNT_SMTP_HOST"), int(os.getenv("JOBHUNT_SMTP_PORT")), timeout=15) as server:
            server.starttls()
            server.login(os.getenv("JOBHUNT_SMTP_USER"), os.getenv("JOBHUNT_SMTP_PASSWORD"))
            server.send_message(message)
        return "sent"
    except Exception:
        return "failed"

def create_approval_request(data):
    token = secrets.token_urlsafe(32)
    request_id = secrets.token_hex(12)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=24)
    status = _send_notification(
        data.action, data.job_title, data.company, data.destination, data.details, token
    ) if False else "not_configured"
    # Send notification using the exact action details, then persist only a token hash.
    status = _send_notification(
        data.job_title, data.company, data.action, data.destination, data.details, token
    )
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO approval_requests
            (id, action, job_title, company, destination, details, status, token_hash,
             expires_at, created_at, notification_status)
            VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?, ?)
        """, (request_id, data.action, data.job_title, data.company, data.destination,
              data.details, hashlib.sha256(token.encode()).hexdigest(),
              expires.isoformat(), now.isoformat(), status))
        conn.commit()
    return {"id": request_id, "status": "Pending", "notification_status": status,
            "expires_at": expires.isoformat(), "approval_token": token}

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
        row = conn.execute(
            "SELECT * FROM approval_requests WHERE token_hash = ?", (token_hash,)
        ).fetchone()
        if row is None:
            raise ValueError("This approval link is invalid or has already been used.")
        if row["status"] != "Pending":
            raise ValueError("This request is no longer pending.")
        if datetime.fromisoformat(row["expires_at"]) < now:
            conn.execute("UPDATE approval_requests SET status='Expired', token_hash=NULL WHERE id=?", (row["id"],))
            conn.commit()
            raise ValueError("This approval link has expired. Create a new request.")
        conn.execute("""
            UPDATE approval_requests
            SET status=?, token_hash=NULL, resolved_at=?
            WHERE id=? AND status='Pending'
        """, (decision, now.isoformat(), row["id"]))
        conn.commit()
    return {"id": row["id"], "status": decision,
            "message": "Approval recorded. This does not submit the application; the external action executor must separately verify approval."}
