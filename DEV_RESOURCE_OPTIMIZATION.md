# 🔧 Dev Environment Resource Optimization

## 📊 Current Situation

Your 2GB RAM, 1 vCPU droplet is running:
- DataKru FastAPI (main)
- DataKru Dev
- MySQL
- Metabase (Docker)
- Nginx
- System processes

**Problem**: CPU usage exceeding 100%, high memory usage, containers competing for resources.

## ✅ Solution: Resource Limits

### 1. Metabase Resource Limits

**Before**: Unlimited CPU and memory
**After**: 
- CPU: Max 0.5 cores (50%), Reserve 0.25 cores (25%)
- Memory: Max 512MB, Reserve 256MB

### 2. MySQL Optimization

**Before**: 256MB buffer pool, 50 connections
**After**:
- Buffer pool: 128MB
- Max connections: 20
- Reduced cache sizes

### 3. Docker Daemon Limits

- Log rotation: 10MB max, 3 files
- File descriptor limits: 64,000

## 🚀 Quick Apply

```bash
# Apply all resource limits
./deploy/limit-docker-resources.sh

# Check current usage
./deploy/check-docker-resources.sh
```

## 📋 What Gets Limited

### Metabase Container

```yaml
deploy:
  resources:
    limits:
      cpus: '0.5'        # 50% of 1 CPU
      memory: 512M        # 512MB max
    reservations:
      cpus: '0.25'       # 25% reserved
      memory: 256M        # 256MB reserved
```

### MySQL Configuration

```ini
[mysqld]
innodb_buffer_pool_size = 128M    # Reduced from 256M
max_connections = 20              # Reduced from 50
table_open_cache = 1000
tmp_table_size = 32M
max_heap_table_size = 32M
```

## 📊 Expected Results

### Before Optimization:
- CPU: 100%+ (spikes)
- Memory: ~1.8GB used
- Disk I/O: 500+ MB/s spikes
- Containers: Unlimited resources

### After Optimization:
- CPU: 50-70% average (spikes limited)
- Memory: ~1.2GB used
- Disk I/O: Reduced
- Containers: Hard limits enforced

## 🔍 Monitoring

### Check Resource Usage:

```bash
# Real-time Docker stats
docker stats

# System resources
htop

# Container limits
docker inspect <container_name> | grep -A 10 Resources
```

### Check if Limits Are Applied:

```bash
# Run the check script
./deploy/check-docker-resources.sh

# Or manually
docker stats --no-stream
```

## ⚠️ Trade-offs

### What You Gain:
- ✅ Stable performance
- ✅ No resource spikes
- ✅ Predictable behavior
- ✅ Better for 2GB RAM

### What You Lose:
- ⚠️ Slower Metabase queries (limited CPU)
- ⚠️ Slower MySQL (smaller buffer pool)
- ⚠️ Fewer concurrent connections

**For Dev Environment**: These trade-offs are acceptable!

## 🎯 Additional Optimizations

### Stop Unused Services:

```bash
# Stop dev environment if not needed
sudo systemctl stop datakru-dev
sudo systemctl disable datakru-dev

# Stop PostgreSQL if not using
sudo systemctl stop postgresql
sudo systemctl disable postgresql
```

### Clean Up Docker:

```bash
# Remove unused images
docker image prune -a

# Remove unused volumes
docker volume prune

# Remove unused networks
docker network prune

# Full cleanup (careful!)
docker system prune -a --volumes
```

### Add Swap (if not already):

```bash
# Create 2GB swap
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## 📈 Resource Allocation Summary

| Service | CPU Limit | Memory Limit | Notes |
|---------|-----------|--------------|-------|
| Metabase | 0.5 cores | 512MB | Docker limit |
| MySQL | N/A | 128MB buffer | Config limit |
| DataKru | N/A | ~200MB | Process limit |
| Nginx | N/A | ~50MB | Process limit |
| System | N/A | ~500MB | Reserved |
| **Total** | **0.5 cores** | **~1.4GB** | **Within 2GB** |

## 🔄 Rollback

If you need to remove limits:

```bash
# Restore original Metabase config
cd /opt/datakru/metabase
cp docker-compose.yml.backup docker-compose.yml
docker-compose up -d

# Restore MySQL config
sudo cp /etc/mysql/mysql.conf.d/mysqld.cnf.backup.* /etc/mysql/mysql.conf.d/mysqld.cnf
sudo systemctl restart mysql
```

## 💡 Best Practices for Dev

1. ✅ **Use resource limits** - Prevents one service from hogging resources
2. ✅ **Monitor regularly** - Check `docker stats` and `htop`
3. ✅ **Stop unused services** - Only run what you need
4. ✅ **Clean up regularly** - Remove unused Docker images/volumes
5. ✅ **Use swap** - Provides buffer for memory spikes

## 🚨 When to Upgrade

Consider upgrading to 4GB RAM if:
- You frequently hit memory limits
- Services crash due to OOM
- Performance is consistently poor
- You need more concurrent users

---

**Next Steps:**
1. Run `./deploy/limit-docker-resources.sh`
2. Monitor with `./deploy/check-docker-resources.sh`
3. Adjust limits if needed
