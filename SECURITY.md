# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| `main` (latest) | Yes |
| Tagged releases (`v1.05` and newer) | Best-effort security fixes |
| Older / untagged snapshots | No |

DataKru is under active development. Prefer the latest `main` branch or a
current tagged release when deploying or evaluating the platform.

## Reporting a vulnerability

**Do not open a public GitHub issue for security vulnerabilities.**

Please report security issues privately so we can fix them before disclosure.

### Preferred: GitHub private vulnerability reporting

If [private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability)
is enabled on [DataKru/datakru](https://github.com/DataKru/datakru):

1. Open the repository **Security** tab.
2. Choose **Report a vulnerability**.
3. Include impact, reproduction steps, and affected versions or commits.

### Alternative: private email

Email **hello@datakru.com** with subject line:

`[SECURITY] <short summary>`

Include:

- Description of the issue and potential impact
- Steps to reproduce (proof-of-concept if available)
- Affected version, commit, or deployment context
- Whether you plan coordinated disclosure

We aim to acknowledge reports within **5 business days** and to share an
initial assessment within **14 days**. Timeline for fixes depends on severity
and complexity.

Please do **not** include secrets from production systems in public channels,
paste sites, or pull requests.

## Scope guidance

In scope (examples):

- Authentication or session flaws
- Authorization bypass between users
- Remote code execution, path traversal, or unsafe file handling
- Injection against the API or job runners
- Exposure of credentials or sensitive configuration in the public tree

Out of scope (examples):

- Denial of service via resource exhaustion without a concrete bug
- Issues that require physical access or already-compromised host credentials
- Vulnerabilities only present when operators disable documented production
  security checks (`ENVIRONMENT=production` guards)

## Production hardening notes for operators

- Set a strong unique `SECRET_KEY`; never use the development default.
- Prefer MySQL (or another managed database) over local SQLite for production.
- Keep `COOKIE_SECURE=true` and HTTPS termination in front of the app.
- Restrict `CORS_ALLOW_ORIGINS` to known hosts.
- Treat default seed users from `init_db.py` as **local-dev only**; rotate or
  remove them before any shared or public deployment.
- Review `docs/PROD_SECURITY_VERIFICATION.md` and
  `scripts/verify_prod_security.sh` before production cutover.

## Dependency and supply-chain reports

Reports about vulnerable transitive dependencies are welcome. Prefer private
reporting when a known CVE is exploitable in DataKru's default configuration.
Otherwise, open a normal issue labeled `security` after checking that the
dependency is still used.
