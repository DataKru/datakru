# DataKru – Kubernetes deployment (base + overlays)

**Canonical deployment** for Hetzner is **prod overlay** (`kubectl apply -k k8s/overlays/prod`). The flat YAMLs in `k8s/*.yaml` are **legacy** and not used for new deploys.

**Dev/staging (`dev.datakru.com`)** is **not** used in the solo-founder release path. The `overlays/dev` tree is kept for a future team — see [../docs/ops/DEV_ENVIRONMENT_DEFERRED.md](../docs/ops/DEV_ENVIRONMENT_DEFERRED.md).

**If datakru-app is stuck Pending or ContainerCreating** (often due to `app-uploads-pvc` / local-path), use the **no-PVC overlay** so the app runs without that volume:  
`kubectl apply -k k8s/overlays/prod-no-pvc` (see [TROUBLESHOOTING.md](TROUBLESHOOTING.md)).

Layout:

- **`base/`** – Shared manifests (MySQL StatefulSet, app Deployment, Services, Ingress). No namespace; overlays set it.
- **`overlays/dev`** – *(deferred)* Namespace `datakru-dev` — not deployed in current ops.
- **`overlays/prod`** – Namespace `datakru-prod`, ingress host `datakru.com` (from base).

## Domain / DNS requirements (Observability)

Create these DNS records to point at your ingress/load-balancer public IP:

- `metabase.datakru.com` -> `<INGRESS_IP>`
- `marquez.datakru.com` -> `<INGRESS_IP>`
- `api.marquez.datakru.com` -> `<INGRESS_IP>`

For the app:

- `datakru.com` / `www.datakru.com` -> `<INGRESS_IP>` (prod)

*(Optional)* Remove unused DNS for `dev.datakru.com` and `*.dev.datakru.com` if you are not running dev — see [DEV_ENVIRONMENT_DEFERRED.md](../docs/ops/DEV_ENVIRONMENT_DEFERRED.md).

After DNS resolves, cert-manager issues TLS certs from the Ingress hosts automatically.

Storage uses **local-path** (k3s default). Replace with `longhorn` or `hcloud-volumes` if you use them.

---

## 1. One-time cluster setup (if not already done)

- Install **nginx Ingress** and **cert-manager**.
- Create a **ClusterIssuer** for Let’s Encrypt (e.g. `letsencrypt-prod`), so Ingress TLS works.

---

## 2. Create namespaces (optional; overlays include them)

```bash
kubectl apply -f k8s/overlays/dev/namespace.yaml
kubectl apply -f k8s/overlays/prod/namespace.yaml
```

Or skip and let the overlay apply create them.

You do **not** need extra namespaces for Marquez/Metabase; they deploy into the same environment namespace:

- Dev: `datakru-dev`
- Prod: `datakru-prod`

---

## 3. Create secrets per namespace

Secrets are not in Git. Create them before deploying.

**Dev:**

```bash
kubectl create secret generic mysql-secret -n datakru-dev \
  --from-literal=root-password=YOUR_ROOT_PASSWORD \
  --from-literal=database=dataengineering_db \
  --from-literal=username=dataeng_user \
  --from-literal=password=YOUR_DB_PASSWORD

kubectl create secret generic app-secret -n datakru-dev \
  --from-literal=secret-key=YOUR_APP_SECRET_KEY

kubectl create secret docker-registry datakru-registry-secret -n datakru-dev \
  --docker-server=ghcr.io \
  --docker-username=YOUR_GITHUB_USER \
  --docker-password=YOUR_GITHUB_PAT
```

**Observability (Metabase + Marquez):**

```bash
kubectl create secret generic metabase-db-secret -n datakru-dev \
  --from-literal=database=metabase --from-literal=username=metabase \
  --from-literal=password=YOUR_METABASE_DB_PASSWORD

kubectl create secret generic marquez-db-secret -n datakru-dev \
  --from-literal=username=marquez --from-literal=password=YOUR_MARQUEZ_DB_PASSWORD

# Metabase admin (used by metabase-setup Job to auto-create admin + connect MySQL)
kubectl create secret generic metabase-admin-secret -n datakru-dev \
  --from-literal=email=admin@datakru.com \
  --from-literal=password=YOUR_METABASE_ADMIN_PASSWORD
```

**Prod:** same with `-n datakru-prod` and production passwords.

---

## 4. Deploy with Kustomize

**Dev** (run from `dataengineeringapp/`):

```bash
kubectl apply -k k8s/overlays/dev
```

**Prod**:

```bash
kubectl apply -k k8s/overlays/prod
```

Apply order is handled by Kustomize (namespace first, then base resources in the order listed in `base/kustomization.yaml`).

### Metabase Auto-Setup Job

After applying, a **Job** (`metabase-setup`) runs automatically. It:
1. Waits for Metabase to be healthy
2. Creates the admin account (from `metabase-admin-secret`)
3. Connects the MySQL data source (from `mysql-secret`)

If Metabase is already set up, the Job is a no-op (exits 0).

To re-run (e.g. after a fresh Metabase DB):

```bash
kubectl delete job metabase-setup -n datakru-prod --ignore-not-found
kubectl apply -k k8s/overlays/prod-no-pvc
```

---

## 5. Image in base

In `base/app-deployment.yaml` the image is set to `ghcr.io/YOUR_GITHUB_USER/datakru-app:v1.0.2`. Replace `YOUR_GITHUB_USER` (and tag if needed). For overlay-specific tags, add a patch in `overlays/dev` or `overlays/prod` that replaces the image.

---

## 6. Apply order (reference)

If you apply without Kustomize, use this order:

1. Namespace  
2. ConfigMap (`mysql-init-script`)  
3. Secrets (`mysql-secret`, `app-secret`, `datakru-registry-secret`)  
4. MySQL Service  
5. MySQL StatefulSet (creates PVC via volumeClaimTemplate)  
6. App PVC  
7. App Service  
8. App Deployment  
9. Ingress  

Using `kubectl apply -k overlays/<env>` does the equivalent in one go.
