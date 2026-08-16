"""Optional email alert when a consulting form is submitted (SMTP env required)."""

from __future__ import annotations

import logging
import os

from app.models.consulting_inquiry import ConsultingInquiry
from app.services.smtp_mail import send_plain_email, smtp_configured

logger = logging.getLogger(__name__)

DEFAULT_NOTIFY_TO = "aditya.padhi@datakru.com"


def notify_consulting_inquiry(inquiry: ConsultingInquiry) -> None:
    """Send a plain-text alert. No-op if SMTP is not configured."""
    if not smtp_configured():
        logger.info(
            "Consulting inquiry #%s saved; SMTP not configured (set SMTP_HOST to enable email alerts).",
            inquiry.id,
        )
        return

    to_addr = os.getenv("CONSULTING_NOTIFY_TO", DEFAULT_NOTIFY_TO).strip()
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
    send_plain_email(
        to_addr=to_addr,
        subject=subject,
        body=body,
        purpose=f"Consulting inquiry #{inquiry.id}",
    )
