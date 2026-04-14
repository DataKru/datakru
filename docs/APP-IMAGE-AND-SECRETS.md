# DataKru app image and secrets (prod)

The **datakru-app** pod needs:

1. A container image (your app) that Kubernetes can pull (e.g. from **ghcr.io**).
2. **app-secret** – used as the app’s `SECRET_KEY` (session/crypto).
3. **datakru-registry-secret** – used to pull the image from **ghcr.io** if the package is private.

Do this once per environment (e.g. `datakru-prod`).

---

## 1. Build and push the app image to GitHub Container Registry (ghcr.io)

Use your **GitHub username** and a **tag** (e.g. `v1.0.2` or `latest`).

**1.1 Log in to ghcr.io**

You need a **GitHub Personal Access Token (PAT)** with `read:packages` and `write:packages` (or at least `write:packages` to push).

```bash
echo YOUR_GITHUB_PAT | docker login ghcr.io -u YOUR_GITHUB_USERNAME --password-stdin
```

**1.2 Build the image**

From the **dataengineeringapp** directory (where the Dockerfile is):

```bash
cd /path/to/dataengineeringapp
docker build -f Dockerfile.prod -t ghcr.io/YOUR_GITHUB_USERNAME/datakru-app:v1.0.2 .
```

Replace `YOUR_GITHUB_USERNAME` with your real GitHub username (e.g. `iamaditya010`). Use any tag you like instead of `v1.0.2`.

**1.3 Push to ghcr.io**

```bash
docker push ghcr.io/YOUR_GITHUB_USERNAME/datakru-app:v1.0.2
```

---

## 2. Create Kubernetes secrets in `datakru-prod`

**2.1 app-secret** (for the app’s `SECRET_KEY`)

Use a long random string (e.g. from `openssl rand -hex 32`):

```bash
kubectl create secret generic app-secret -n datakru-prod \
  --from-literal=secret-key="$(openssl rand -hex 32)"
```

Or set it yourself:

```bash
kubectl create secret generic app-secret -n datakru-prod \
  --from-literal=secret-key=YOUR_LONG_RANDOM_SECRET_KEY
```

**2.2 datakru-registry-secret** (so the cluster can pull from ghcr.io)

Use the **same** GitHub username and PAT you used for `docker login`:

```bash
kubectl create secret docker-registry datakru-registry-secret -n datakru-prod \
  --docker-server=ghcr.io \
  --docker-username=YOUR_GITHUB_USERNAME \
  --docker-password=YOUR_GITHUB_PAT
```

- **YOUR_GITHUB_USERNAME** – your GitHub login (e.g. `iamaditya010`).
- **YOUR_GITHUB_PAT** – a Personal Access Token with `read:packages` (and `write:packages` if you push from the same token).

---

## 3. Set the image name in the deployment

Edit **`k8s/base/app-deployment.yaml`** and replace the image line with the image you pushed:

```yaml
image: ghcr.io/YOUR_GITHUB_USERNAME/datakru-app:v1.0.2
```

Example (if your username is `iamaditya010` and tag is `v1.0.2`):

```yaml
image: ghcr.io/iamaditya010/datakru-app:v1.0.2
```

Then apply:

```bash
kubectl apply -k k8s/overlays/prod
```

---

## 4. Check that the app pod runs

```bash
kubectl get pods -n datakru-prod -l app=datakru-app
kubectl logs -n datakru-prod -l app=datakru-app -f
```

---

## Quick checklist

- [ ] Docker image built and pushed to `ghcr.io/<your-user>/datakru-app:<tag>`
- [ ] `app-secret` created in `datakru-prod`
- [ ] `datakru-registry-secret` created in `datakru-prod`
- [ ] `k8s/base/app-deployment.yaml` updated with your image (no `YOUR_GITHUB_USER`)
- [ ] `kubectl apply -k k8s/overlays/prod` run

If the image is **public** on ghcr.io, some setups can pull without a registry secret; to be safe, create **datakru-registry-secret** anyway.
