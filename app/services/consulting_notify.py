"""Optional email alert when a consulting form is submitted (SMTP env required)."""

from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage

from app.models.consulting_inquiry import ConsultingInquiry

logger = logging.getLogger(__name__)

DEFAULT_NOTIFY_TO = "aditya.padhi@datakru.com"


def _smtp_configured() -> bool:
    return bool(os.getenv("SMTP_HOST", "").strip())


def notify_consulting_inquiry(inquiry: ConsultingInquiry) -> None:
    """Send a plain-text alert. No-op if SMTP is not configured."""
    if not _smtp_configured():
        logger.info(
            "Consulting inquiry #%s saved; SMTP not configured (set SMTP_HOST to enable email alerts).",
            inquiry.id,
        )
        return

    to_addr = os.getenv("CONSULTING_NOTIFY_TO", DEFAULT_NOTIFY_TO).strip()
    from_addr = os.getenv("SMTP_FROM", os.getenv("SMTP_USER", to_addr)).strip()
    host = os.getenv("SMTP_HOST", "").strip()
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")

    subject = f"[DataKru] Consulting inquiry from {inquiry.name}"
    body = (
        f"New architecture sprint / consulting inquiry\n\n"
        f"Name: {inquiry.name}\n"
        f"Email: {inquiry.email}\n"
        f"Company: {inquiry.company or '—'}\n"
        f"Type: {inquiry.inquiry_type}\n"
        f"Submitted: {inquiry.created_at}\n\n"
        f"Message:\n{inquiry.message}\n"
    )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to_addr
    msg.set_content(body)

    try:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            if os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes"):
                smtp.starttls()
            if user and password:
                smtp.login(user, password)
            smtp.send_message(msg)
        logger.info("Consulting inquiry #%s — notification sent to %s", inquiry.id, to_addr)
    except Exception as exc:
        logger.warning(
            "Consulting inquiry #%s saved but email notify failed: %s",
            inquiry.id,
            exc,
        )
