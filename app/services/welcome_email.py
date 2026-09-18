"""Welcome email after registration (SMTP env required)."""

from __future__ import annotations

import html
import logging
import os

from app.services.smtp_mail import send_plain_email, smtp_configured

logger = logging.getLogger(__name__)

DEFAULT_SITE_URL = "https://datakru.com"


def _plain_body(*, display: str, username: str, site: str) -> str:
    return (
        f"Hi {display},\n\n"
        f"You're on DataKru — free beta for practical data work:\n"
        f"ingest, quality, transform, explore.\n\n"
        f"Sign in: {site}/auth/login\n"
        f"Username: {username}\n\n"
        f"First 15 minutes\n"
        f"  1. Upload a CSV → {site}/tools/ingestion\n"
        f"  2. Run a pipeline → {site}/tools/pipeline\n"
        f"  3. Confirm in Jobs → {site}/tools/jobs\n"
        f"  Guide: {site}/docs#get-started\n\n"
        f"On your dashboard, meet Disha — DataKru's data agent.\n"
        f"Type a command for quality, pipelines, or lineage.\n\n"
        f"Coming next: festival demand analytics for Dussehra / Diwali season\n"
        f"(teaser only — not live in the product yet).\n\n"
        f"FAQ: {site}/docs#faq\n"
        f"Help: hello@datakru.com · {site}/support\n\n"
        f"— DataKru Team\n"
    )


def _html_body(*, display: str, username: str, site: str) -> str:
    d = html.escape(display)
    u = html.escape(username)
    s = html.escape(site)
    logo_url = f"{s}/static/brand/datakru-avatar-square.png"
    return f"""\
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Welcome to DataKru</title>
</head>
<body style="margin:0;padding:0;background:#f6f7f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;color:#0A0E1A;">
  <div style="display:none;max-height:0;overflow:hidden;opacity:0;">
    Your DataKru workspace is ready. Upload your first file and meet Disha.
  </div>
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f6f7f9;padding:40px 16px;">
    <tr>
      <td align="center">
        <table role="presentation" width="600" cellspacing="0" cellpadding="0" style="max-width:600px;width:100%;">
          <tr>
            <td style="padding:0 8px 22px;">
              <a href="{s}" style="text-decoration:none;">
                <img src="{logo_url}" width="48" height="48" alt="DataKru"
                     style="display:block;width:48px;height:48px;border:0;border-radius:10px;">
              </a>
            </td>
          </tr>
          <tr>
            <td style="background:#ffffff;border:1px solid #e3e5e8;border-radius:16px;padding:44px 44px 40px;">
              <p style="margin:0 0 12px;font-size:13px;font-weight:600;letter-spacing:0.08em;text-transform:uppercase;color:#E8823A;">
                Welcome to DataKru
              </p>
              <h1 style="margin:0 0 18px;font-size:32px;font-weight:650;letter-spacing:-0.035em;line-height:1.18;color:#0A0E1A;">
                Your workspace is ready.
              </h1>
              <p style="margin:0 0 12px;font-size:17px;line-height:1.6;color:#252936;">
                Hi {d},
              </p>
              <p style="margin:0 0 28px;font-size:16px;line-height:1.65;color:#555b69;">
                Bring in a file, check its quality, transform it, and explore the result—all in one workspace.
                Start with the guided path below.
              </p>
              <table role="presentation" cellspacing="0" cellpadding="0" style="margin:0 0 34px;">
                <tr>
                  <td style="border-radius:9px;background:#0A0E1A;">
                    <a href="{s}/auth/login"
                       style="display:inline-block;padding:14px 24px;font-size:15px;font-weight:600;color:#ffffff;text-decoration:none;">
                      Open your workspace&nbsp; →
                    </a>
                  </td>
                </tr>
              </table>
              <p style="margin:0 0 14px;font-size:13px;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;color:#777d89;">
                Get your first result
              </p>
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0"
                     style="margin:0 0 30px;border:1px solid #e6e8eb;border-radius:12px;background:#fafafa;">
                <tr>
                  <td width="44" valign="top" style="padding:18px 0 14px 18px;">
                    <span style="display:inline-block;width:27px;height:27px;border-radius:50%;background:#0A0E1A;color:#ffffff;text-align:center;line-height:27px;font-size:12px;font-weight:700;">1</span>
                  </td>
                  <td style="padding:18px 18px 14px 10px;">
                    <a href="{s}/tools/ingestion" style="font-size:15px;font-weight:600;color:#0A0E1A;text-decoration:none;">Upload a CSV</a>
                    <p style="margin:4px 0 0;font-size:14px;line-height:1.5;color:#676d79;">Bring your first dataset into DataKru.</p>
                  </td>
                </tr>
                <tr>
                  <td width="44" valign="top" style="padding:14px 0 14px 18px;border-top:1px solid #e6e8eb;">
                    <span style="display:inline-block;width:27px;height:27px;border-radius:50%;background:#0A0E1A;color:#ffffff;text-align:center;line-height:27px;font-size:12px;font-weight:700;">2</span>
                  </td>
                  <td style="padding:14px 18px 14px 10px;border-top:1px solid #e6e8eb;">
                    <a href="{s}/tools/pipeline" style="font-size:15px;font-weight:600;color:#0A0E1A;text-decoration:none;">Run a pipeline</a>
                    <p style="margin:4px 0 0;font-size:14px;line-height:1.5;color:#676d79;">Process the file with a clear, manual run.</p>
                  </td>
                </tr>
                <tr>
                  <td width="44" valign="top" style="padding:14px 0 18px 18px;border-top:1px solid #e6e8eb;">
                    <span style="display:inline-block;width:27px;height:27px;border-radius:50%;background:#0A0E1A;color:#ffffff;text-align:center;line-height:27px;font-size:12px;font-weight:700;">3</span>
                  </td>
                  <td style="padding:14px 18px 18px 10px;border-top:1px solid #e6e8eb;">
                    <a href="{s}/tools/jobs" style="font-size:15px;font-weight:600;color:#0A0E1A;text-decoration:none;">Review the result</a>
                    <p style="margin:4px 0 0;font-size:14px;line-height:1.5;color:#676d79;">Confirm your job completed successfully.</p>
                  </td>
                </tr>
              </table>
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0"
                     style="background:#0A0E1A;border-radius:12px;">
                <tr>
                  <td style="padding:22px 24px;">
                    <p style="margin:0 0 5px;font-size:15px;font-weight:650;color:#ffffff;">Meet DataKru's Disha</p>
                    <p style="margin:0;font-size:14px;line-height:1.55;color:#c8cbd2;">
                      Ask for help with quality checks, pipelines, or lineage directly from your dashboard.
                    </p>
                  </td>
                  <td width="92" align="right" style="padding:22px 24px 22px 0;">
                    <a href="{s}/auth/dashboard" style="font-size:14px;font-weight:600;color:#F5F1E8;text-decoration:none;">Meet Disha →</a>
                  </td>
                </tr>
              </table>
              <p style="margin:26px 0 0;font-size:13px;line-height:1.55;color:#777d89;">
                Signed up as <strong style="color:#555b69;">{u}</strong>.
                Need help? Read the <a href="{s}/docs#get-started" style="color:#0A0E1A;">quick-start guide</a>
                or reply to this email.
              </p>
            </td>
          </tr>
          <tr>
            <td style="padding:24px 8px;text-align:center;">
              <p style="margin:0 0 7px;font-size:13px;color:#777d89;">DataKru Team</p>
              <p style="margin:0;font-size:12px;line-height:1.5;color:#989da7;">
                <a href="{s}" style="color:#777d89;text-decoration:none;">datakru.com</a>
                &nbsp;·&nbsp;
                <a href="{s}/support" style="color:#777d89;text-decoration:none;">Support</a>
                &nbsp;·&nbsp;
                <a href="mailto:hello@datakru.com" style="color:#777d89;text-decoration:none;">hello@datakru.com</a>
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""


def send_welcome_email(username: str, email: str, full_name: str = "") -> bool:
    """Send a short welcome + getting-started pointer. No-op if SMTP unset."""
    if not smtp_configured():
        logger.info(
            "Welcome email for %s skipped; SMTP not configured (set SMTP_HOST).",
            username,
        )
        return False

    site = os.getenv("PUBLIC_SITE_URL", DEFAULT_SITE_URL).rstrip("/")
    display = (full_name or "").strip() or username
    subject = "Welcome to DataKru"
    plain = _plain_body(display=display, username=username, site=site)
    html_body = _html_body(display=display, username=username, site=site)
    return send_plain_email(
        to_addr=email,
        subject=subject,
        body=plain,
        html_body=html_body,
        purpose=f"Welcome email for {username}",
    )
