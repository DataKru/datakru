# Dev / staging host (deferred)

**Current practice:** Ship and verify on **production only** (`https://datakru.com`).

- Pre-release: local tests + manual checks in the browser.
- Post-release: `bash scripts/smoke_prod.sh` and `bash scripts/smoke_stranger_public.sh`.

We are **not** running `dev.datakru.com` or a separate staging website while the team is solo-founder scale. That avoids TLS/DNS drift and duplicate ops work.

## Optional DNS cleanup

If `dev.datakru.com` still points at your ingress but you are not using dev, remove or repurpose those **A/AAAA** records in your DNS provider so traffic does not hit a fake/default ingress cert.

## When you add a team

1. Revive **`k8s/overlays/dev`** (namespace `datakru-dev`) on the cluster.
2. Point DNS at ingress only if you want a public dev host; otherwise use port-forward or an internal URL.
3. Add a staging smoke script and wire it into [DEPLOY_RELEASE_CHECKLIST.md](../DEPLOY_RELEASE_CHECKLIST.md).

Legacy single-server dev scripts were removed. Use prod k8s only until you revive `k8s/overlays/dev`.
