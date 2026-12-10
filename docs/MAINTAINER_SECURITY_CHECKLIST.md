# Maintainer security checklist (private ops)

Use this checklist when preparing public releases. **Do not paste secret values
into issues, PRs, or chat logs.**

## Credential hygiene

- [ ] Confirm `.env` remains gitignored and never committed
- [ ] Rotate any credentials that ever appeared in tracked `k8s/*secret*.yaml`
      or deploy helper scripts if those values were used on a real cluster
- [ ] Replace tracked secret manifests with sealed-secret / external-secret
      templates (requires maintainer-approved change; do not rewrite git history
      without explicit approval)
- [ ] Ensure production `SECRET_KEY` is unique and not the development default
- [ ] Remove or force-reset seed users from `init_db.py` before shared deploys
- [ ] Enable GitHub **private vulnerability reporting** on `DataKru/datakru`
- [ ] Verify `SECURITY.md` contact (`hello@datakru.com`) is monitored

## Public documentation hygiene

- [ ] Avoid publishing live private IPs, bastion hostnames, or personal emails
      beyond intentional public contacts
- [ ] Keep GTM / pricing strategy docs clearly marked as planning material
- [ ] Re-run honesty audit ([HONEST_POSITIONING.md](HONEST_POSITIONING.md))
      before marketing pushes

## Dependency hygiene

- [ ] Run `pip-audit -r requirements.txt` and triage high/critical findings
- [ ] Review Metabase AGPL implications before any combined distribution
- [ ] Refresh [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) when adding
      direct dependencies
