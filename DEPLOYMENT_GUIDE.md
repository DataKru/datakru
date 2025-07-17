# DataKru Kubernetes Deployment Guide

This guide walks you through deploying the DataKru Data Engineering Application to DigitalOcean Kubernetes.

## Prerequisites

### 1. DigitalOcean Account Setup
- DigitalOcean account with billing enabled
- `doctl` CLI tool installed and configured
- Docker installed on your local machine

### 2. Install Required Tools

```bash
# Install DigitalOcean CLI
brew install doctl  # macOS
# or
curl -sL https://github.com/digitalocean/doctl/releases/download/v1.104.0/doctl-1.104.0-linux-amd64.tar.gz | tar -xzv

# Install kubectl
brew install kubectl  # macOS
# or 
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"

# Verify installations
doctl version
kubectl version --client
docker --version
```

### 3. Configure DigitalOcean CLI

```bash
# Get your API token from DigitalOcean dashboard
doctl auth init

# Verify authentication
doctl account get
```

## Step 1: Create DigitalOcean Infrastructure

### 1.1 Create Container Registry

```bash
# Create a container registry
doctl registry create datakru-registry

# Get registry info
doctl registry get datakru-registry
```

### 1.2 Create Kubernetes Cluster

```bash
# Create a Kubernetes cluster
doctl kubernetes cluster create datakru-k8s \
  --region nyc3 \
  --node-pool "name=worker-pool;size=s-2vcpu-2gb;count=3;auto-scale=true;min-nodes=2;max-nodes=5" \
  --wait

# Configure kubectl
doctl kubernetes cluster kubeconfig save datakru-k8s

# Verify cluster
kubectl get nodes
```

## Step 2: Prepare Application for Deployment

### 2.1 Update Configuration Files

1. **Update Registry Name**:
   Edit `deploy/build-and-push.sh`:
   ```bash
   REGISTRY_NAME="datakru-registry"  # Your actual registry name
   ```

2. **Update Domain**:
   Edit `k8s/ingress.yaml`:
   ```yaml
   spec:
     tls:
     - hosts:
       - datakru.yourdomain.com  # Your actual domain
   ```

3. **Update Email for SSL**:
   Edit `deploy/setup-nginx-ingress.sh`:
   ```yaml
   email: your-email@example.com  # Your actual email
   ```

4. **Update Secrets**:
   Generate new secrets for production:
   ```bash
   # Generate base64 encoded secrets
   echo -n "your-strong-mysql-password" | base64
   echo -n "your-super-secret-jwt-key-for-production" | base64
   ```
   Update `k8s/mysql-secret.yaml` and `k8s/app-secret.yaml`

### 2.2 Add Health Endpoint to Main App

Update `app/main.py` or `app/main_no_eda.py` to include the health router:

```python
from app.routers import health

# Add to your FastAPI app
app.include_router(health.router, tags=["health"])
```

## Step 3: Build and Deploy

### 3.1 Make Scripts Executable

```bash
chmod +x deploy/*.sh
```

### 3.2 Build and Push Docker Image

```bash
# Build and push the application image
./deploy/build-and-push.sh v1.0.0

# Or use latest tag
./deploy/build-and-push.sh
```

### 3.3 Setup Ingress Controller

```bash
# Setup NGINX ingress and cert-manager
./deploy/setup-nginx-ingress.sh
```

### 3.4 Deploy Application

```bash
# Deploy the full application stack
./deploy/deploy-to-k8s.sh
```

## Step 4: DNS Configuration

### 4.1 Get LoadBalancer IP

```bash
kubectl get svc -n ingress-nginx ingress-nginx-controller
```

### 4.2 Configure DNS

Point your domain to the LoadBalancer IP:
- Create an A record: `datakru.yourdomain.com` → `LOADBALANCER_IP`
- Wait for DNS propagation (5-30 minutes)

## Step 5: Verify Deployment

### 5.1 Check Application Status

```bash
# Check all pods
kubectl get pods -n datakru

# Check services
kubectl get svc -n datakru

# Check ingress
kubectl get ingress -n datakru

# View application logs
kubectl logs -f deployment/datakru-app -n datakru
```

### 5.2 Test Application

```bash
# Test health endpoint
kubectl port-forward -n datakru svc/datakru-app-service 8080:80
curl http://localhost:8080/health

# Or test via domain (after DNS setup)
curl https://datakru.yourdomain.com/health
```

## Step 6: Production Considerations

### 6.1 Scaling

```bash
# Scale application pods
kubectl scale deployment datakru-app --replicas=5 -n datakru

# Enable horizontal pod autoscaling
kubectl autoscale deployment datakru-app --cpu-percent=70 --min=2 --max=10 -n datakru
```

### 6.2 Monitoring

```bash
# View resource usage
kubectl top pods -n datakru
kubectl top nodes

# Set up monitoring (optional)
# Install Prometheus and Grafana for monitoring
```

### 6.3 Backup

```bash
# Backup MySQL data regularly
kubectl exec -n datakru deployment/mysql -- mysqldump -u root -p datakru_db > backup.sql
```

## Troubleshooting

### Common Issues

1. **Pods not starting**:
   ```bash
   kubectl describe pod <pod-name> -n datakru
   kubectl logs <pod-name> -n datakru
   ```

2. **Database connection issues**:
   ```bash
   kubectl exec -it deployment/mysql -n datakru -- mysql -u root -p
   ```

3. **SSL certificate issues**:
   ```bash
   kubectl describe certificaterequest -n datakru
   kubectl logs -n cert-manager deployment/cert-manager
   ```

4. **Ingress not working**:
   ```bash
   kubectl describe ingress datakru-ingress -n datakru
   kubectl logs -n ingress-nginx deployment/ingress-nginx-controller
   ```

### Useful Commands

```bash
# Port forward for local testing
kubectl port-forward -n datakru svc/datakru-app-service 8080:80

# Get shell access to application pod
kubectl exec -it deployment/datakru-app -n datakru -- /bin/bash

# View all resources
kubectl get all -n datakru

# Delete entire deployment
kubectl delete namespace datakru
```

## Cost Optimization

- Use spot instances for non-critical workloads
- Set up cluster autoscaling
- Monitor resource usage and right-size your nodes
- Consider using DigitalOcean's managed database for production

## Security Best Practices

- Regularly update Docker images
- Use non-root users in containers
- Enable network policies
- Rotate secrets regularly
- Enable audit logging
- Use private container registry

## Support

For issues with:
- DigitalOcean: Check their documentation and support
- Kubernetes: Use `kubectl` help and Kubernetes documentation
- Application: Check application logs and health endpoints

---

**Next Steps**: After successful deployment, consider setting up monitoring, alerting, and CI/CD pipelines for automated deployments. 