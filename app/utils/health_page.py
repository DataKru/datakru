"""Minimal branded HTML for public health endpoints (browsers only)."""

from __future__ import annotations

from html import escape


def _shell(title: str, status: str, status_class: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex">
  <title>{escape(title)} — DataKru</title>
  <style>
    :root {{
      --bg: #0b1220;
      --card: #121a2b;
      --text: #e8edf7;
      --muted: #94a3b8;
      --ok: #34d399;
      --bad: #f87171;
      --accent: #60a5fa;
      --border: #1e293b;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: radial-gradient(1200px 600px at 20% -10%, #1e3a5f 0%, transparent 55%),
                  var(--bg);
      color: var(--text);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 1.5rem;
    }}
    .card {{
      width: min(440px, 100%);
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 1.75rem 1.5rem;
      box-shadow: 0 24px 48px rgba(0,0,0,.35);
    }}
    .brand {{
      font-size: 1.125rem;
      font-weight: 600;
      letter-spacing: -0.02em;
      margin-bottom: 1.25rem;
    }}
    .brand span {{ color: var(--accent); }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 0.5rem;
      font-size: 0.875rem;
      font-weight: 600;
      padding: 0.35rem 0.75rem;
      border-radius: 999px;
      margin-bottom: 1rem;
    }}
    .pill.ok {{ background: rgba(52, 211, 153, 0.12); color: var(--ok); }}
    .pill.bad {{ background: rgba(248, 113, 113, 0.12); color: var(--bad); }}
    .dot {{
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: currentColor;
      box-shadow: 0 0 12px currentColor;
    }}
    h1 {{
      font-size: 1.25rem;
      margin: 0 0 0.5rem;
      font-weight: 600;
    }}
    p {{ margin: 0 0 1rem; color: var(--muted); font-size: 0.9375rem; line-height: 1.5; }}
    dl {{
      margin: 0 0 1.25rem;
      display: grid;
      grid-template-columns: auto 1fr;
      gap: 0.35rem 1rem;
      font-size: 0.875rem;
    }}
    dt {{ color: var(--muted); }}
    dd {{ margin: 0; font-family ui-monospace, SFMono-Regular, Menlo, monospace; }}
    .links {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem 1rem;
      font-size: 0.875rem;
    }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .json-hint {{
      margin-top: 1.25rem;
      padding-top: 1rem;
      border-top: 1px solid var(--border);
      font-size: 0.75rem;
      color: var(--muted);
    }}
    code {{ font-size: 0.85em; }}
  </style>
</head>
<body>
  <main class="card">
    <div class="brand">datakru<span>.</span></div>
    <div class="pill {status_class}"><span class="dot" aria-hidden="true"></span>{escape(status)}</div>
    {body_html}
    <p class="json-hint">API / monitors: <code>curl -fsS https://datakru.com/health</code></p>
  </main>
</body>
</html>"""


def liveness_html() -> str:
    body = """
    <h1>Service status</h1>
    <p>The DataKru app is up. This page is for humans; uptime tools still read JSON.</p>
    <dl>
      <dt>Endpoint</dt><dd>/health</dd>
      <dt>Payload</dt><dd>{"status": "healthy"}</dd>
    </dl>
    <div class="links">
      <a href="/">Home</a>
      <a href="/health/db">Database check</a>
      <a href="/docs">Docs</a>
    </div>
    """
    return _shell("Health", "Healthy", "ok", body)


def database_html(*, connected: bool, detail: str = "") -> str:
    if connected:
        status, cls = "Healthy", "ok"
        headline = "Database connected"
        extra = f"<dt>Detail</dt><dd>{escape(detail)}</dd>" if detail else ""
        body = f"""
    <h1>{headline}</h1>
    <p>Readiness probe uses this route. MySQL answered successfully.</p>
    <dl>
      <dt>Endpoint</dt><dd>/health/db</dd>
      {extra}
    </dl>
    <div class="links">
      <a href="/health">App liveness</a>
      <a href="/">Home</a>
    </div>
    """
    else:
        status, cls = "Unhealthy", "bad"
        body = f"""
    <h1>Database unreachable</h1>
    <p>{escape(detail or "The app could not reach MySQL.")}</p>
    <div class="links">
      <a href="/health">App liveness</a>
      <a href="/support">Support</a>
    </div>
    """
    return _shell("Database health", status, cls, body)
