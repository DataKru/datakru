# Production Readiness Audit: datakru.com
**Target Launch Date:** 15th August, 2026  
**Current Date:** 9th August, 2026 (6 Days to Launch)

---

## Executive Summary

datakru.com is a clean, well-designed, and minimal marketing website for a data engineering platform. The theme switcher is implemented cleanly without causing unstyled layout shifts, and the "Beta Honesty" section is excellent for setting realistic user expectations.

However, there are a few **critical showstoppers** (e.g., a completely duplicated page, broken codebase links, and missing SEO metadata) and several **operational/security recommendations** that must be addressed before the August 15th launch.

---

## 🚨 Critical Showstoppers (Fix Before Launch)

### 1. Duplicate Content and Wrong Title on `/tools`
The [tools page](https://datakru.com/tools) is a copy-paste duplicate of the [platform page](https://datakru.com/platform). 
* **The Bug:** It has the title `<title>Platform — DataKru</title>` and the heading `<h1>How DataKru works</h1>`.
* **The Fix:** Create a dedicated `/tools` page that details the six tools highlighted on the landing page: Ingestion, Quality, Standardize, Mapping, Transform, and Explore.

### 2. Broken Relative Code Repository Paths in `/docs`
On the [docs page](https://datakru.com/docs), several resources are listed with literal relative repository paths:
* `roadmap/README.md`
* `docs/DATA_AND_OPS_SPEC.md`
* `docs/DATA_AGENT_ROADMAP.md`
* `docs/ML_OPENSOURCE_STACK.md`
* `docs/DEPLOY_QUICK.md`
* `docs/DEPLOY_WORKFLOW.md`
* `docs/DEPLOY_RELEASE_CHECKLIST.md`
* `k8s/README.md`

* **The Bug:** If clicked, these links either lead to a `404 Not Found` or expose raw local files.
* **The Fix:** If these docs are meant for public users, render them to clean HTML routes (e.g., `/docs/deploy-quick`). If they are for internal development only, remove them from the public website documentation.

### 3. Missing SEO, Open Graph (OG), and Twitter Metadata
While the landing page (`/`) and the blog (`/blogs`) have robust meta tags, key pages like `/platform`, `/tools`, `/docs`, and `/pricing` are missing:
* Meta description
* Canonical URLs
* Open Graph tag elements (`og:type`, `og:title`, `og:description`, `og:image`)
* Twitter card meta tags
* **The Fix:** Add standard SEO metadata block to the `<head>` of all secondary pages.

---

## 🔒 Security & Operations Checklist

### 1. Registration and Form Spam Protection
* **Issue:** The registration page `/auth/register` and the newsletter signup `/api/beta-signup` are fully open. Because the platform has "free fair-use limits" with no card required, it is highly vulnerable to bot registration and database spam.
* **Recommendations:**
  * Implement rate-limiting (e.g., Nginx `limit_req` or application-level middleware) on `/auth/register`, `/auth/login`, and `/api/*` endpoints.
  * Add a basic captcha (e.g., Turnstile or reCAPTCHA v3) on registration and contact forms.
  * Send email confirmation links to verify users before creating workspaces.

### 2. Verify Google Analytics 4 (GA4) Property
* **Issue:** All pages are using the measurement ID `G-ME2H3EWKWC`.
* **Check:** Ensure this is a clean, production-specific GA4 stream configured for `datakru.com` and not inherited from your personal branding site (`adityanp.com`) or a staging environment.

### 3. Server Security Headers
Verify your production reverse proxy (Nginx, Caddy, Cloudflare, etc.) serves the following security headers:
* `Strict-Transport-Security` (HSTS): Enforce HTTPS.
* `X-Frame-Options: DENY`: Prevent clickjacking.
* `X-Content-Type-Options: nosniff`: Prevent MIME-type sniffing.
* `Content-Security-Policy` (CSP): Restrict script, style, and frame sources to prevent XSS.

---

## ✍️ Content & UX Improvements

### 1. Verify RSS/Atom Feed Output
* **Issue:** The blog references `/blogs/feed`.
* **The Check:** Make sure the RSS generation script outputs valid XML schema and correct HTTP headers (`application/rss+xml` or `application/xml`) when queried by feed readers.

### 2. Form Redirects and Fallbacks
* **Issue:** The newsletter signup uses standard form submit:
  ```html
  <form action="/api/beta-signup" method="post">
  ```
  If `/api/beta-signup` returns JSON directly (e.g., `{"success": true}`), it will break the site layout and show raw JSON to users.
  * **The Fix:** Update it to submit using AJAX/fetch (similar to the Architecture Inquiry form), or ensure the server redirects back to `/blogs?signup=success`.

---

## 📅 Action Plan / Release Checklist (15th August Launch)

| Component | Task | Priority | Status |
| :--- | :--- | :---: | :---: |
| **SEO / Content** | Rewrite [tools page](https://datakru.com/tools) to show core tools instead of duplicating platform text | 🔴 Critical | `[x]` |
| **SEO / Content** | Remove or web-enable repository markdown links on [docs page](https://datakru.com/docs) | 🔴 Critical | `[x]` |
| **SEO / Content** | Add meta descriptions, canonical URLs, and OG tags to all public routes | 🔴 Critical | `[x]` |
| **UX** | Convert newsletter signup form to AJAX or handle server redirect correctly | 🟡 Medium | `[x]` |
| **Infrastructure** | Check that `G-ME2H3EWKWC` GA4 ID is the dedicated production stream | 🟡 Medium | `[ ]` founder |
| **Infrastructure** | Configure security headers (HSTS, CSP, X-Frame-Options) on server | 🟡 Medium | `[x]` app + nginx; Cloudflare/ingress mirror optional |
| **Security** | Configure rate-limiting & spam filtering on signup / auth routes | 🔴 Critical | `[x]` app-level; Turnstile = founder keys |
| **DNS / Redirects**| Ensure naked domain redirects (`http` -> `https` and `www` -> naked or vice-versa) | 🟡 Medium | `[ ]` founder |
