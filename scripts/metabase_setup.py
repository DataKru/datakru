#!/usr/bin/env python3
"""
Metabase Auto-Setup Script
Runs once after a fresh Metabase deploy to:
  1. Wait for Metabase to be healthy
  2. Complete initial setup (admin account)
  3. Connect the MySQL data source

Idempotent: exits 0 if Metabase is already set up.

Env vars (all required):
  METABASE_URL            – e.g. http://metabase:3000
  METABASE_ADMIN_EMAIL    – admin email for Metabase
  METABASE_ADMIN_PASSWORD – admin password for Metabase
  MYSQL_HOST              – MySQL host (e.g. mysql-service)
  MYSQL_PORT              – MySQL port (e.g. 3306)
  MYSQL_DATABASE          – MySQL database name
  MYSQL_USER              – MySQL username
  MYSQL_PASSWORD          – MySQL password
"""
import os
import sys
import time
import json
import logging

try:
    import requests
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "requests"])
    import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("metabase-setup")

METABASE_URL = os.environ.get("METABASE_URL", "http://metabase:3000").rstrip("/")
ADMIN_EMAIL = os.environ["METABASE_ADMIN_EMAIL"]
ADMIN_PASSWORD = os.environ["METABASE_ADMIN_PASSWORD"]
MYSQL_HOST = os.environ.get("MYSQL_HOST", "mysql-service")
MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
MYSQL_DATABASE = os.environ["MYSQL_DATABASE"]
MYSQL_USER = os.environ["MYSQL_USER"]
MYSQL_PASSWORD = os.environ["MYSQL_PASSWORD"]

SITE_NAME = os.environ.get("SITE_NAME", "DataKru Analytics")
HEALTH_TIMEOUT = int(os.environ.get("HEALTH_TIMEOUT", "300"))
HEALTH_INTERVAL = int(os.environ.get("HEALTH_INTERVAL", "5"))


def wait_for_health():
    """Poll /api/health until Metabase is ready or timeout."""
    deadline = time.time() + HEALTH_TIMEOUT
    log.info("Waiting for Metabase at %s (timeout %ds)...", METABASE_URL, HEALTH_TIMEOUT)
    while time.time() < deadline:
        try:
            r = requests.get(f"{METABASE_URL}/api/health", timeout=5)
            if r.status_code == 200 and r.json().get("status") == "ok":
                log.info("Metabase is healthy.")
                return
        except Exception:
            pass
        time.sleep(HEALTH_INTERVAL)
    log.error("Timed out waiting for Metabase health.")
    sys.exit(1)


def is_setup_complete():
    """Check whether initial setup has already been done."""
    try:
        r = requests.get(f"{METABASE_URL}/api/session/properties", timeout=10)
        if r.status_code == 200:
            props = r.json()
            return props.get("has-user-setup", False)
    except Exception as e:
        log.warning("Could not check setup status: %s", e)
    return False


def run_initial_setup():
    """POST /api/setup to create admin + configure site."""
    log.info("Running initial Metabase setup...")
    # Metabase expects a setup token from /api/session/properties
    setup_token = None
    try:
        r = requests.get(f"{METABASE_URL}/api/session/properties", timeout=10)
        if r.status_code == 200:
            setup_token = r.json().get("setup-token")
    except Exception:
        pass

    if not setup_token:
        log.error("Could not retrieve setup-token. Setup may already be complete.")
        return False

    first_name = ADMIN_EMAIL.split("@")[0].title()

    payload = {
        "token": setup_token,
        "user": {
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD,
            "first_name": first_name,
            "last_name": "Admin",
            "site_name": SITE_NAME,
        },
        "prefs": {
            "site_name": SITE_NAME,
            "site_locale": "en",
            "allow_tracking": False,
        },
        "database": {
            "engine": "mysql",
            "name": "DataKru MySQL",
            "details": {
                "host": MYSQL_HOST,
                "port": MYSQL_PORT,
                "dbname": MYSQL_DATABASE,
                "user": MYSQL_USER,
                "password": MYSQL_PASSWORD,
                "ssl": False,
            },
        },
    }

    try:
        r = requests.post(f"{METABASE_URL}/api/setup", json=payload, timeout=60)
        if r.status_code == 200:
            log.info("Initial setup complete. Admin: %s", ADMIN_EMAIL)
            return True
        else:
            log.error("Setup failed: %s %s", r.status_code, r.text[:500])
            return False
    except Exception as e:
        log.error("Setup request failed: %s", e)
        return False


def get_admin_session():
    """Login as admin, return session token."""
    r = requests.post(
        f"{METABASE_URL}/api/session",
        json={"username": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        timeout=10,
    )
    if r.status_code == 200:
        return r.json().get("id")
    log.error("Admin login failed: %s %s", r.status_code, r.text[:300])
    return None


def ensure_mysql_connected(session_token):
    """Add MySQL data source if not already connected."""
    headers = {"X-Metabase-Session": session_token}

    r = requests.get(f"{METABASE_URL}/api/database", headers=headers, timeout=10)
    if r.status_code != 200:
        log.error("Could not list databases: %s", r.status_code)
        return

    databases = r.json().get("data", [])
    for db in databases:
        details = db.get("details", {})
        if (
            db.get("engine") == "mysql"
            and details.get("host") == MYSQL_HOST
            and details.get("dbname") == MYSQL_DATABASE
        ):
            log.info("MySQL data source already connected (id=%s).", db["id"])
            return

    log.info("Adding MySQL data source...")
    payload = {
        "name": "DataKru MySQL",
        "engine": "mysql",
        "details": {
            "host": MYSQL_HOST,
            "port": MYSQL_PORT,
            "dbname": MYSQL_DATABASE,
            "user": MYSQL_USER,
            "password": MYSQL_PASSWORD,
            "ssl": False,
        },
    }
    r = requests.post(
        f"{METABASE_URL}/api/database", headers=headers, json=payload, timeout=30
    )
    if r.status_code == 200:
        log.info("MySQL data source added (id=%s).", r.json().get("id"))
    else:
        log.error("Failed to add MySQL: %s %s", r.status_code, r.text[:500])


def main():
    wait_for_health()

    if is_setup_complete():
        log.info("Metabase already set up. Ensuring MySQL is connected...")
        session_token = get_admin_session()
        if session_token:
            ensure_mysql_connected(session_token)
        else:
            log.warning("Could not login as admin; MySQL check skipped.")
        log.info("Done (already initialized).")
        return

    success = run_initial_setup()
    if not success:
        log.error("Initial setup failed.")
        sys.exit(1)

    # After setup, also verify MySQL is connected
    session_token = get_admin_session()
    if session_token:
        ensure_mysql_connected(session_token)

    log.info("Metabase setup complete.")


if __name__ == "__main__":
    main()
