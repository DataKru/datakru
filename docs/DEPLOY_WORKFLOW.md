# Safe production workflow: local → Git → Docker → cluster

This is the recommended path so **production only runs images you explicitly built from known commits**, and rollbacks stay simple.

## 1. Develop locally

- Run the app locally (venv + `uvicorn` or `python main.py`).
- Change code or content under `blogs/`, `templates/`, `static/`, etc.
- Smoke-test: homepage, `/blogs`, `/health`.

The **`redesign/`** folder is a local design reference only; it is **excluded from Docker images** via `.dockerignore`. Production UI comes from **`templates/`** and **`static/`** (including `static/brand/tokens.css`).

## 2. Commit and push (single source of truth)

```bash
git status
git add -p
git commit -m "Describe the change clearly"
git push origin main
```

**Rule:** the image you deploy should always correspond to a **commit SHA** you can name. Avoid “mystery” images built from dirty trees.

**Critical for the marketing homepage:** files that are **not committed** (e.g. `templates/marketing_home.html`, `static/brand/`, `static/css/dk_*.css`) exist only on your laptop. A `docker build` **on this machine** copies them in, but **CI or another machine** will **not** have them until you `git add`, `commit`, and `push`. If production still shows the old blue hero, you almost certainly deployed an image built **without** those files in the git revision.

Optional: tag releases (`v1.0.7`) when you cut a production deploy.

### Marketing / homepage rollout (explicit tag)

After committing and pushing the templates + static assets:

```bash
export REGISTRY=iamaditya010
export TAG=marketing-redesign-$(date +%Y%m%d)-$(git rev-parse --short HEAD)

docker build --platform linux/amd64 -f Dockerfile.prod -t ${REGISTRY}/datakru-app:${TAG} .
docker push ${REGISTRY}/datakru-app:${TAG}

kubectl -n datakru-prod set image deployment/datakru-app datakru-app=${REGISTRY}/datakru-app:${TAG}
kubectl -n datakru-prod rollout status deployment/datakru-app
```

Verify the new HTML (should include the current hero line / `dk-hero`, not `AI-Powered Platform`):

```bash
curl -fsS https://datakru.com/ | grep -E 'Give every builder|AI-Powered' | head
```

## 3. Build the Docker images (reproducible)

From the **repo root** (same layout as CI):

```bash
export TAG=v1.0.7   # or use the short git SHA: $(git rev-parse --short HEAD)
export REGISTRY=iamaditya010   # your Docker Hub / registry user

docker build --platform linux/amd64 -f Dockerfile.prod -t ${REGISTRY}/datakru-app:${TAG} .
docker push ${REGISTRY}/datakru-app:${TAG}

docker build --platform linux/amd64 -f services/voice_service/Dockerfile -t ${REGISTRY}/datakru-voice-service:${TAG} .
docker push ${REGISTRY}/datakru-voice-service:${TAG}
```

- Use **`linux/amd64`** when your Kubernetes nodes are **amd64** (typical on Hetzner/AWS). Building on Apple Silicon without this often yields **arm64** images and **crash loops** on amd64 nodes.
- After `docker push`, the registry is the handoff between “CI built it” and “cluster runs it”.

## 4. Deploy to Kubernetes (explicit rollout)

```bash
export KUBECONFIG=~/.kube/config-hetzner-datakru   # your prod kubeconfig

kubectl -n datakru-prod set image deployment/datakru-app \
  datakru-app=${REGISTRY}/datakru-app:${TAG}

kubectl -n datakru-prod set image deployment/datakru-voice-service \
  datakru-voice-service=${REGISTRY}/datakru-voice-service:${TAG}

kubectl -n datakru-prod rollout status deployment/datakru-app
kubectl -n datakru-prod rollout status deployment/datakru-voice-service
```

Verify:

```bash
curl -fsS https://datakru.com/health
curl -fsS https://datakru.com/voice-api/status
curl -fsSI https://datakru.com/blogs/ | head -5
```

## 5. If something goes wrong

```bash
kubectl -n datakru-prod rollout undo deployment/datakru-app
kubectl -n datakru-prod rollout status deployment/datakru-app
kubectl -n datakru-prod rollout undo deployment/datakru-voice-service
kubectl -n datakru-prod rollout status deployment/datakru-voice-service
```

## Optional hardening (later)

- **CI:** GitHub Actions (or similar) on `push` to `main`: run tests → build → push image → **optional** manual approval → deploy.
- **Separate services:** blog/CMS on different Deployments only after **splitting** the app or serving static admin from nginx; see architecture discussions in the repo. Until then, one image means one deploy surface—mitigate with **staging**, **tags**, and **rollout undo**.

## Related

- Decap CMS: `docs/DECAP_CMS.md`
- Blog setup: `BLOG_SETUP.md`
