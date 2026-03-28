# Decap CMS (self-hosted) for DataKru blogs

Decap CMS provides a simple browser editor for `blogs/*.md` and image uploads to `static/blog/`.

## Admin URL

- `https://datakru.com/admin/`

This is served as static files from:

- `admin/index.html`
- `admin/config.yml`

## What you can edit

- Frontmatter fields: `title`, `slug`, `author`, `published_date`, `tags`, `excerpt`, `featured`, `featured_image`
- Markdown body
- Image uploads (`media_folder: static/blog`, `public_folder: /static/blog`)

## Authentication: GitHub OAuth proxy (recommended)

Decap’s GitHub backend does **not** log in with a password in your app. It opens a popup that talks to a small **OAuth proxy** you host. Your `admin/config.yml` is already set to:

- `base_url: https://admin-auth.datakru.com`
- `auth_endpoint: auth` → full URL `https://admin-auth.datakru.com/auth`

The proxy implements the two paths Decap expects ([Decap docs](https://decapcms.org/docs/backends-overview/)): `/auth` (start) and `/callback` (GitHub redirects back here).

This repo includes:

- **`oauth-proxy/`** — Node server (`netlify-cms-oauth-provider-node`) exposing `/auth` and `/callback`
- **`k8s/base/decap-oauth.yaml`** — Deployment, Service, Ingress for `admin-auth.datakru.com`

### Step 1 — GitHub OAuth App

1. GitHub → **Settings** → **Developer settings** → **OAuth Apps** → **New OAuth App** (or edit an existing one).
2. **Application name:** e.g. `DataKru Decap CMS`
3. **Homepage URL:** `https://datakru.com`
4. **Authorization callback URL:** **`https://admin-auth.datakru.com/callback`**  
   This must match **`COMPLETE_URL`** in the Deployment (see `k8s/base/decap-oauth.yaml`).
5. Save the **Client ID** and generate a **Client secret**.

Use a GitHub user that can **push** to `iamaditya010/dataengineeringapp` (the repo in `admin/config.yml`).

### Step 2 — DNS

In your DNS provider (same zone as `datakru.com`), add:

- **Name:** `admin-auth` (full host: `admin-auth.datakru.com`)
- **Type:** **A** (same IPv4 as `datakru.com`) or **CNAME** to the same hostname your main site uses (e.g. your load balancer / ingress hostname).

Verify:

```bash
dig +short admin-auth.datakru.com
```

You should get the same target you use for the main site (after propagation).

### Step 3 — Kubernetes secret (credentials)

In the namespace where you deploy (e.g. `datakru-prod`):

```bash
export KUBECONFIG=~/.kube/config-hetzner-datakru   # if you use this file

kubectl -n datakru-prod create secret generic decap-oauth-github \
  --from-literal=OAUTH_CLIENT_ID='YOUR_CLIENT_ID' \
  --from-literal=OAUTH_CLIENT_SECRET='YOUR_CLIENT_SECRET' \
  --dry-run=client -o yaml | kubectl apply -f -
```

If the secret already exists, delete it and recreate, or use `kubectl create secret ... --dry-run=client -o yaml | kubectl apply -f -` with new values.

### Step 4 — Build and push the OAuth image

From the repo root (use your registry/tag; **build `linux/amd64` if your cluster nodes are amd64**):

```bash
cd oauth-proxy
docker build -t YOUR_REGISTRY/datakru-decap-oauth:v1.0.0 .
docker push YOUR_REGISTRY/datakru-decap-oauth:v1.0.0
```

Default image name in manifests: `iamaditya010/datakru-decap-oauth` — adjust `k8s/overlays/prod/kustomization.yaml` `images:` if you use another registry.

### Step 5 — Deploy

```bash
kubectl apply -k k8s/overlays/prod
kubectl -n datakru-prod rollout status deployment/decap-oauth
kubectl -n datakru-prod get ingress decap-oauth-ingress
```

Wait until cert-manager issues **`admin-auth-tls`** (same pattern as the main site). Then:

- `https://admin-auth.datakru.com/healthz` → should return `ok`
- Open `https://datakru.com/admin/` → **Login with GitHub** should complete without `NXDOMAIN`

### Step 6 — After you publish in Decap

Saving in Decap **commits to Git**. Your live site shows new content after the next **deploy** that includes those commits (e.g. new `datakru-app` image build, or your CI/CD pipeline that updates the running revision).

## Minimal editor workflow

1. Open `/admin/`
2. **Login with GitHub** (via the OAuth proxy)
3. Create/edit posts, upload images to `static/blog/`
4. Save (creates/commits on `main` in the configured repo)
5. Deploy so production serves the updated files

## Remove Tina remnants in cluster

If you previously deployed Tina:

```bash
kubectl -n datakru-prod delete deployment tina-admin --ignore-not-found
kubectl -n datakru-prod delete service tina-admin-service --ignore-not-found
kubectl -n datakru-prod delete ingress tina-admin-ingress --ignore-not-found
kubectl -n datakru-prod get pods,svc,ingress | grep tina-admin
```
