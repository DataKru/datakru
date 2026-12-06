"""Create and consume password-reset tokens; send reset email via SMTP."""

from __future__ import annotations

import hashlib
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from app.models.password_reset import PasswordResetToken
from app.models.user import User
from app.services.auth import get_password_hash, get_user_by_email
from app.services.smtp_mail import send_plain_email, smtp_configured

logger = logging.getLogger(__name__)

DEFAULT_SITE_URL = "https://datakru.com"
TOKEN_TTL_MINUTES = 60
MIN_PASSWORD_LEN = 8


def _site_url() -> str:
    return (os.getenv("PUBLIC_SITE_URL") or DEFAULT_SITE_URL).rstrip("/")


def hash_reset_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_reset_token(db: Session, user: User) -> str:
    """Invalidate prior unused tokens for this user and issue a new one. Returns raw token."""
    now = datetime.now(timezone.utc)
    (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .update(
            {PasswordResetToken.used_at: now},
            synchronize_session=False,
        )
    )
    raw = secrets.token_urlsafe(32)
    row = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_reset_token(raw),
        expires_at=now + timedelta(minutes=TOKEN_TTL_MINUTES),
    )
    db.add(row)
    db.commit()
    return raw


def lookup_valid_token(db: Session, raw_token: str) -> Optional[Tuple[PasswordResetToken, User]]:
    if not raw_token or len(raw_token) > 200:
        return None
    token_hash = hash_reset_token(raw_token)
    row = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == token_hash)
        .first()
    )
    if row is None or row.used_at is not None:
        return None
    expires = row.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        return None
    user = db.query(User).filter(User.id == row.user_id).first()
    if user is None or user.is_active is False:
        return None
    return row, user


def consume_reset_token(db: Session, raw_token: str, new_password: str) -> Optional[User]:
    """Mark token used and set password. Returns user on success."""
    found = lookup_valid_token(db, raw_token)
    if not found:
        return None
    row, user = found
    user.hashed_password = get_password_hash(new_password)
    row.used_at = datetime.now(timezone.utc)
    db.add(user)
    db.add(row)
    db.commit()
    db.refresh(user)
    return user


def request_password_reset(db: Session, email: str) -> bool:
    """
    Always returns True to the caller for UX (no email enumeration).
    Sends mail only when the account exists and SMTP is configured.
    """
    email = (email or "").strip().lower()
    if not email:
        return True
    user = get_user_by_email(db, email)
    if not user or user.is_active is False:
        logger.info("Password reset requested for unknown/inactive email")
        return True
    if not smtp_configured():
        logger.warning("Password reset skipped; SMTP not configured")
        return True
    raw = create_reset_token(db, user)
    site = _site_url()
    link = f"{site}/auth/reset-password?token={raw}"
    display = (user.full_name or user.username or "there").strip()
    subject = "Reset your DataKru password"
    body = (
        f"Hi {display},\n\n"
        f"We received a request to reset your DataKru password.\n\n"
        f"Open this link within {TOKEN_TTL_MINUTES} minutes:\n{link}\n\n"
        f"If you did not ask for this, you can ignore this email.\n\n"
        f"— DataKru Team\n"
    )
    html_body = (
        f"<p>Hi {display},</p>"
        f"<p>We received a request to reset your DataKru password.</p>"
        f'<p><a href="{link}">Reset your password</a> '
        f"(link expires in {TOKEN_TTL_MINUTES} minutes).</p>"
        f"<p>If you did not ask for this, you can ignore this email.</p>"
        f"<p>— DataKru Team</p>"
    )
    sent = send_plain_email(
        to_addr=user.email,
        subject=subject,
        body=body,
        html_body=html_body,
        purpose="password_reset",
    )
    if sent:
        logger.info("Password reset email queued/sent for user_id=%s", user.id)
    return True
