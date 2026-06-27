# Q1 trust checklist — safe to invite customers

Use this alongside [docs/DEPLOY_RELEASE_CHECKLIST.md](../docs/DEPLOY_RELEASE_CHECKLIST.md).

## Product trust

- [x] **CI** — `.github/workflows/ci.yml` runs unit tests on push/PR
- [x] **Fair-use limits** — `app/utils/fair_use.py` enforced on upload + job create
- [x] **Privacy policy** — `/privacy`
- [x] **Terms of service** — `/terms`
- [x] **Docs hub** — `/docs` minimal index linking to repo docs
- [ ] **Onboarding email** — sequence to beta list (manual OK)
- [ ] **In-app first-pipeline hint** — dashboard or tools banner (optional)

## Operations

- [ ] **Staging deploy** — validate on `k8s/overlays/dev` before prod tag
- [ ] **MySQL backup** — scheduled snapshot or mysqldump; restore tested once
- [ ] **Public health** — `https://datakru.com/health` monitored (UptimeRobot or similar)
- [ ] **Incident contact** — `hello@datakru.com` on Support page (done)

## Security baseline (prod)

- [ ] `SECRET_KEY` and DB secrets only from k8s secrets (no defaults)
- [ ] MLflow/Marquez URLs not in public marketing
- [ ] Review `k8s/base/network-policies.yaml` after each new service

## GTM alignment

- [x] Pricing page: Free | Pro coming soon | Enterprise from $2k
- [x] Roadmap folder published in repo
- [ ] 3 Q1 blogs (see [04-go-to-market.md](04-go-to-market.md))
- [ ] 2 architecture sprint pitches

## Sign-off

When all **Product trust** and **Security baseline** items are checked, increase paid acquisition and outbound enterprise volume.

*Checklist version: 2026-06-23*
