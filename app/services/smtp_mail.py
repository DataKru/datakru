"""Shared SMTP helpers. No-op when SMTP_HOST is unset."""

from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage
from email.utils import formataddr
from typing import Optional

logger = logging.getLogger(__name__)


def smtp_configured() -> bool:
    return bool(os.getenv("SMTP_HOST", "").strip())


def _from_header() -> str:
    from_addr = os.getenv("SMTP_FROM", os.getenv("SMTP_USER", "hello@datakru.com")).strip()
    from_name = os.getenv("SMTP_FROM_NAME", "DataKru Team").strip()
    if from_addr and "<" not in from_addr and from_name:
        return formataddr((from_name, from_addr))
    return from_addr


def send_plain_email(
    *,
    to_addr: str,
    subject: str,
    body: str,
    html_body: Optional[str] = None,
    purpose: str = "email",
) -> bool:
    """
    Send a plain-text message via SMTP env (optional HTML alternative).
    Returns True if sent, False if skipped or failed (never raises to callers).
    """
    if not smtp_configured():
        logger.info("%s skipped; SMTP not configured (set SMTP_HOST).", purpose)
        return False

    to_addr = (to_addr or "").strip()
    if not to_addr:
        logger.warning("%s skipped; empty recipient.", purpose)
        return False

    host = os.getenv("SMTP_HOST", "").strip()
    port = int(os.getenv("SMTP_PORT", "587").strip() or "587")
    user = os.getenv("SMTP_USER", "").strip()
    # Trailing newline/space from kubectl/copy-paste causes Brevo 535 auth failures.
    password = os.getenv("SMTP_PASSWORD", "").strip()

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = _from_header()
    msg["To"] = to_addr
    msg.set_content(body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    try:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            smtp.ehlo()
            if os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes"):
                smtp.starttls()
                smtp.ehlo()
            if user and password:
                smtp.login(user, password)
            smtp.send_message(msg)
        logger.info("%s sent to %s", purpose, to_addr)
        return True
    except Exception as exc:
        logger.warning("%s failed for %s: %s", purpose, to_addr, exc)
        return False
