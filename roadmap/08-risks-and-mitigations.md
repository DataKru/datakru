# Risks and mitigations

## Platform and scale

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Long jobs block or crash app process | High | High | Q2: dedicated worker/queue; fair-use concurrent job cap (Q1) |
| Single k3s cluster failure | Medium | High | Backups ([09-q1-trust-checklist.md](09-q1-trust-checklist.md)); status via `/health`; runbook in `k8s/TROUBLESHOOTING.md` |
| MySQL data loss | Low | Critical | Scheduled backups; test restore quarterly |
| Storage growth on uploads PVC | Medium | Medium | Per-user storage cap; monitor disk |

## Security and trust

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Weak default `SECRET_KEY` | Medium | High | Enforce `app-secret` in prod; document in deploy checklist |
| MLflow/Marquez exposed without auth | Medium | High | Network policies; ingress restrictions; don’t share URLs publicly |
| CORS `*` | Medium | Medium | Tighten when frontends split |
| No RBAC | High | Medium | Q3 roadmap; honest enterprise scoping in sprint |

## Product and market

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Upload-only limits deals | High | Medium | Connector v1 Q3; sprint sets expectations |
| Compete with “free scripts” | High | Low | Emphasize lineage, jobs, ML Studio, governance |
| Paid tier delayed too long | Medium | Low | Enterprise revenue focus Year 1 |
| Founder bandwidth | High | High | Ruthless Q1 scope; defer SLM if consulting load high |

## Legal and ops

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Missing privacy/terms | Was High | Medium | Q1 pages live |
| No CI | Was High | Medium | GitHub Actions |
| Manual deploy errors | Medium | High | `DEPLOY_RELEASE_CHECKLIST.md` + tag discipline |

## Review cadence

- **Monthly:** top 3 risks from this table in founder review
- **Quarterly:** update likelihood after incidents or deals
