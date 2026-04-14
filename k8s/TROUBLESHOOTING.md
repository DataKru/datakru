# Troubleshooting (Hetzner k3s, single node)

## Pods stuck in **Pending**

**Cause:** Usually the node doesn’t have enough CPU/memory (scheduler can’t place the pod), or a PVC isn’t bound yet.

**1. See why a pod is Pending**

```bash
export KUBECONFIG=~/.kube/config-hetzner-datakru

# Replace <pod-name> with e.g. mysql-0, metabase-9dfcc6586-bj2m, datakru-app-8459bd7cfb-5
kubectl describe pod -n datakru-prod <pod-name>
```

In **Events** at the bottom look for:

- **`0/1 nodes are available: insufficient memory`** or **`insufficient cpu`**  
  → Node is overcommitted. We’ve lowered resource requests in base; re-apply and/or scale down something.
- **`waiting for volume "mysql-storage" to be bound`** (or similar)  
  → PVC not bound. Check: `kubectl get pvc -n datakru-prod`. If a PVC stays `Pending`, check `storageClassName: local-path` and that `local-path-provisioner` is running in the cluster.

**2. Re-apply after lowering resources**

If you pulled the latest base (with lower CPU/memory requests), re-apply so the scheduler can place the pods:

```bash
cd dataengineeringapp
kubectl apply -k k8s/overlays/prod
```

**3. Check node capacity**

```bash
kubectl describe node
```

Look at **Allocated resources** – if memory/CPU requests are close to capacity, some pods will stay Pending until you reduce requests or add a node.

---

## datakru-app: **ImagePullBackOff** or **ErrImagePull**

**Cause:** Image name or pull secret is wrong.

- Confirm the image in `k8s/base/app-deployment.yaml` is correct, e.g. `ghcr.io/<your-user>/datakru-app:<tag>` or `iamaditya010/datakru-app:v1.0.2`.
- Ensure the registry secret exists and is used by the deployment:
  ```bash
  kubectl get secret datakru-registry-secret -n datakru-prod
  ```

---

## datakru-app stuck in **ContainerCreating** (Pending, no extra events)

**Cause:** Pod is scheduled but the container never starts. Usually: **image pull** (slow or failing silently) or **volume mount** (PVC not ready / attach hanging).

**1. Check namespace events (image pull / volume)**

```bash
kubectl get events -n datakru-prod --sort-by='.lastTimestamp' | tail -30
```

Look for `Pulling`, `Pulled`, `Failed`, `MountVolume`, or `Volume not attached`.

**2. Confirm registry secret and PVC**

```bash
kubectl get secret datakru-registry-secret -n datakru-prod
kubectl get pvc -n datakru-prod
```

- Secret must exist. For Docker Hub: `kubectl create secret docker-registry datakru-registry-secret -n datakru-prod --docker-server=https://index.docker.io/v1/ --docker-username=<user> --docker-password=<token> --docker-email=<email>`.
- `app-uploads-pvc` should be **Bound**. If Pending, check storage class and local-path provisioner.

**3. On the node (if you have SSH)**

SSH to the node (e.g. 95.217.134.72) and check k3s logs for this pod:

```bash
sudo journalctl -u k3s -f --no-pager | grep -E "datakru-app|Pull|Mount|error"
```

Or list images to see if the app image is present: `sudo k3s crictl images | grep datakru`.

**4. Restart the pod once (after fixing secret/PVC if needed)**

```bash
kubectl delete pod -n datakru-prod -l app=datakru-app
# Deployment will create a new pod; watch: kubectl get pods -n datakru-prod -w
```

**5. Test image pull without volumes (from your laptop)**

If the pod stays in ContainerCreating with no events, the hang is on the node (image pull or volume mount). To see if **image pull** works, run a temporary pod with the same image and no PVCs:

```bash
kubectl run datakru-pull-test -n datakru-prod --rm -it --restart=Never \
  --image=iamaditya010/datakru-app:v1.0.2 \
  --image-pull-policy=Always \
  --overrides='{"spec":{"imagePullSecrets":[{"name":"datakru-registry-secret"}]}}' \
  -- sleep 5
```

- If this **succeeds** (pod runs and exits), the image pulls fine; the issue is likely **volume mount** (PVC attach on the node). Check on the node: `sudo journalctl -u k3s -n 200 --no-pager | grep -E "datakru|app-uploads|Mount|error"`, or try removing the volume from the deployment temporarily to confirm.
- If this **hangs or fails** (ImagePullBackOff, ErrImagePull), the issue is **image pull** (registry secret, rate limit, or network on the node). Fix the secret or check node network/Docker Hub limits.

### datakru-app: **"failed to process volumes=[uploads-storage]: context deadline exceeded"**

**Cause:** The image is on the node (pull is fine). The **PVC `app-uploads-pvc`** is not mounting in time — local-path or the kubelet volume layer is timing out. Common on k3s with `local-path` when the backing directory is slow, stuck, or had a previous bad state.

**Fix (choose one):**

**Option A – Fresh PVC (keeps using persistent storage, may lose existing uploads)**

```bash
# From your laptop
kubectl delete pod -n datakru-prod -l app=datakru-app
kubectl delete pvc app-uploads-pvc -n datakru-prod
kubectl apply -k k8s/overlays/prod
# Wait for the new PVC to bind, then a new app pod will start with a new volume
kubectl get pvc -n datakru-prod
kubectl get pods -n datakru-prod -l app=datakru-app -w
```

**Option B – Use emptyDir so the app starts (no persistence for uploads/static until PVC is fixed)**

Use the overlay that switches the app to `emptyDir` (no PVC). From repo root:

```bash
kubectl apply -k k8s/overlays/prod-no-pvc
kubectl delete pod -n datakru-prod -l app=datakru-app
```

Uploads and static files will be lost on pod restart. When the node/PVC issue is resolved, switch back to the normal overlay and re-apply.

---

## Marquez API restarts / not healthy

**Cause:** Often DB connection (config or secret), or **readiness/liveness probe 404** (the image may not expose `/api/v1/health`).

- Probes are set to **TCP port 5000** so the pod becomes Ready when the API is listening; no HTTP path required.
- Check logs: `kubectl logs -n datakru-prod deployment/marquez -f`
- Ensure `marquez-db-secret` exists and the Marquez API can reach `marquez-db:5432`.

---

## datakru-app: always 2 pods (one Running, one Pending)

**Cause:** Two ReplicaSets exist (old + new from a rollout). The deployment has `replicas: 1`, but the old ReplicaSet still has a pod until the new one is Ready, so you see two pods. The deployment now uses `strategy: type: Recreate` so future rollouts replace the pod instead of creating a second one.

**To get to a single pod now:** Scale to 1, delete the extra ReplicaSet, then delete any Pending pod so only the Running one remains:

```bash
kubectl scale deployment/datakru-app -n datakru-prod --replicas=1
kubectl get rs -n datakru-prod -l app=datakru-app
# Delete the ReplicaSet that has the Pending pod (e.g. datakru-app-8cfdcbbd6):
kubectl delete rs -n datakru-prod <OLD_RS_NAME>
kubectl get pods -n datakru-prod -l app=datakru-app
```

---

## Multiple pods (2-2) for the same app – "duplicates"

After a rollout or `kubectl apply`, you can see **two** pods for `datakru-app` or **two** for `metabase`. They are not duplicates: they belong to **two ReplicaSets** (old + new). The deployment controller will eventually scale the old ReplicaSet to 0 so only one pod remains.

**To clean up and keep 1 pod per app:**

```bash
# Scale to 1
kubectl scale deployment/datakru-app -n datakru-prod --replicas=1
kubectl scale deployment/metabase -n datakru-prod --replicas=1
kubectl scale deployment/marquez -n datakru-prod --replicas=1

# Delete OLD ReplicaSets (the one with 0 DESIRED or the older of the two)
kubectl get rs -n datakru-prod
# Then: kubectl delete rs -n datakru-prod <old-rs-name>   # keep the one that has 1 DESIRED
```

---

## Metabase: **CrashLoopBackOff** / Back-off restarting

**Cause:** Often DB connection (wrong host/secret) or app still starting (migrations); probes can kill the container before Metabase is ready.

- Probes use **180s** liveness and **120s** readiness initial delay so first startup and migrations can finish.
- If it still crashes, check logs: `kubectl logs -n datakru-prod deployment/metabase --previous` and `kubectl logs -n datakru-prod deployment/metabase -f`. Fix DB URL, `metabase-db-secret`, or network to `metabase-db:5432`.

### Metabase: **"the password is an empty string"** (Postgres SCRAM)

**Cause:** The secret `metabase-db-secret` has an empty `password` (or the key is missing). Metabase and the Postgres StatefulSet both use this secret; Postgres may have been created with a different password, or the secret was created with a blank value.

**Fix:** Recreate the secret with a **non-empty** password. If Postgres was first started with an empty password, it has already initialized with that; use either (A) or (B).

**(A) Fresh DB (no data to keep):** Delete the Metabase DB PVC so Postgres re-initializes with the new secret, then create the secret and restart:

```bash
kubectl delete secret metabase-db-secret -n datakru-prod
kubectl create secret generic metabase-db-secret -n datakru-prod \
  --from-literal=database=metabase \
  --from-literal=username=metabase \
  --from-literal=password=YOUR_METABASE_DB_PASSWORD

# Remove the DB volume so Postgres re-inits with the new password
kubectl delete pvc data-metabase-db-0 -n datakru-prod
kubectl delete pod -n datakru-prod -l app=metabase-db
# Wait for metabase-db-0 to be Running, then:
kubectl rollout restart deployment/metabase -n datakru-prod
```

**(B) Keep existing DB data:** Set the Postgres user password inside the running DB to match the new secret, then update the secret and restart Metabase only:

```bash
# Set new password inside Postgres (run once)
kubectl exec -it metabase-db-0 -n datakru-prod -- psql -U metabase -d metabase -c "ALTER USER metabase PASSWORD 'YOUR_METABASE_DB_PASSWORD';"

kubectl delete secret metabase-db-secret -n datakru-prod
kubectl create secret generic metabase-db-secret -n datakru-prod \
  --from-literal=database=metabase \
  --from-literal=username=metabase \
  --from-literal=password=YOUR_METABASE_DB_PASSWORD

kubectl rollout restart deployment/metabase -n datakru-prod
```

To **inspect** the current secret value: `kubectl get secret metabase-db-secret -n datakru-prod -o jsonpath='{.data.password}' | base64 -d; echo`

---

## Ingress / TLS not working

- Ensure **cert-manager** and the **ClusterIssuer** (e.g. `letsencrypt-prod`) are installed.
- Check certificate: `kubectl get certificate -n datakru-prod`
- Check ingress: `kubectl describe ingress -n datakru-prod datakru-ingress`
- DNS for your domain must point to the Hetzner node IP (see DEPLOYMENT.md).

---

### Browser: **"Your connection is not private"** / **NET::ERR_CERT_AUTHORITY_INVALID** (https://datakru.com)

**Cause:** The site is served with a certificate the browser doesn’t trust — often no valid Let’s Encrypt cert yet, or cert-manager/ClusterIssuer not set up.

**1. Check ClusterIssuer and cert-manager**

```bash
kubectl get clusterissuer
kubectl get pods -n cert-manager
```

- If **ClusterIssuer** is missing, create it (edit email first):
  ```bash
  # Edit k8s/cert-manager-cluster-issuer.yaml and set spec.acme.email to your email
  kubectl apply -f k8s/cert-manager-cluster-issuer.yaml
  ```
- If **cert-manager** pods are not Running, install cert-manager (see [cert-manager docs](https://cert-manager.io/docs/installation/)).

**2. Check Certificate and secret for datakru.com**

```bash
kubectl get certificate -n datakru-prod
kubectl get secret datakru-tls -n datakru-prod
kubectl describe certificate -n datakru-prod  # look for datakru-tls or the one for datakru-ingress
```

- Ingress uses secret **datakru-tls**. cert-manager creates it when it issues a cert (via the `cert-manager.io/cluster-issuer: "letsencrypt-prod"` annotation on the Ingress).
- If the Certificate exists but is not **Ready**, check: `kubectl describe certificate -n datakru-prod` and `kubectl logs -n cert-manager deployment/cert-manager`.

**3. DNS must point to the cluster**

- **datakru.com** (and www if you use it) must resolve to the **external IP** of your ingress (e.g. Hetzner node IP or LoadBalancer).
  ```bash
  kubectl get svc -n ingress-nginx   # or the namespace where ingress-nginx-controller runs
  # Then: dig datakru.com +short   (should return that IP)
  ```
- If DNS points elsewhere or is wrong, Let’s Encrypt HTTP-01 challenge will fail and no cert will be issued.

**4. Trigger certificate issue / renewal**

- If you just added the ClusterIssuer or fixed DNS, delete the secret so cert-manager re-issues:
  ```bash
  kubectl delete secret datakru-tls -n datakru-prod
  # cert-manager will recreate it; watch: kubectl get certificate -n datakru-prod -w
  ```
- Or delete the Certificate resource if it exists and re-apply the Ingress so cert-manager creates it again.

**5. Confirm Ingress TLS**

```bash
kubectl describe ingress -n datakru-prod datakru-ingress
```

- Under **TLS**, the secret should be **datakru-tls** and the host **datakru.com**. Once **datakru-tls** is present and contains a valid cert, https://datakru.com should work.
