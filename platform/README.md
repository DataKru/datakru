# DataKru platform toolchain

**Single upgrade point** for Python version, core package floors, and platform bundle identity.

## Canonical file

Edit [`toolchain.yaml`](toolchain.yaml):

- `python` / `base_image` — must match Docker `PYTHON_IMAGE` build-arg default
- `platform_bundle` — shown in `/api/platform/version` and Docker label `org.datakru.platform.bundle`
- `tools.*` — minimum versions documented here; enforce in `requirements/ml.txt` and `requirements/base.txt`

## Upgrade workflow

1. Bump fields in `toolchain.yaml` (and `docker.mlflow_image` if MLflow server version changes).
2. Update pinned floors in `requirements/base.txt` / `requirements/ml.txt` if needed.
3. Optional: `pip-compile requirements.txt -o requirements.lock` (if using pip-tools).
4. Rebuild images from repo root:
   ```bash
   docker build --platform linux/amd64 -f Dockerfile.prod \
     --build-arg PYTHON_IMAGE=$(grep base_image platform/toolchain.yaml | awk '{print $2}') \
     -t iamaditya010/datakru-app:TAG .
   ```
5. Deploy app tag + apply k8s MLflow manifest if `docker.mlflow_image` changed.
6. Verify: `GET /api/platform/version` and smoke an `ml_train` job.

## Requirements layout

| File | Contents |
|------|----------|
| `requirements/base.txt` | FastAPI, DB, pandas, DE stack |
| `requirements/ml.txt` | mlflow, sklearn (floors from toolchain) |
| `requirements/dev.txt` | local dev only |
| `requirements.txt` | `-r` includes for Docker and `pip install -r requirements.txt` |
