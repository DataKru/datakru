# 🚀 Server Resource Optimization Guide

## 📊 Current Setup

- **Droplet**: 1 vCPU, 2GB RAM
- **Services Running**:
  - DataKru FastAPI (main app)
  - DataKru Dev (dev environment)
  - Nginx (web server)
  - MySQL (database)
  - Metabase (Docker container)
  - PostgreSQL (if still running)

## ⚠️ Resource Constraints

### Current Issues with 2GB RAM:

1. **Metabase**: Requires ~512MB-1GB RAM
2. **MySQL**: Uses ~200-400MB RAM
3. **FastAPI (2 instances)**: ~100-200MB each
4. **Nginx**: ~20-50MB
5. **System**: ~300-500MB
6. **PostgreSQL** (if running): ~200-400MB

**Total**: ~1.5-2.5GB RAM needed (you're at the limit!)

### Performance Impact:

- ⚠️ Slow response times
- ⚠️ Service crashes/restarts
- ⚠️ OOM (Out of Memory) kills
- ⚠️ Swap usage (very slow)

## ✅ Solutions

### Option 1: Optimize Current Setup (Free)

#### A. Stop Unused Services

```bash
# Stop PostgreSQL if not using it
sudo systemctl stop postgresql
sudo systemctl disable postgresql

# Or stop dev environment if not needed
sudo systemctl stop datakru-dev
sudo systemctl disable datakru-dev
```

#### B. Configure MySQL Memory Limits

```bash
# Edit MySQL config
sudo nano /etc/mysql/mysql.conf.d/mysqld.cnf

# Add these lines:
[mysqld]
innodb_buffer_pool_size = 256M
max_connections = 50
table_open_cache = 2000
```

#### C. Configure Metabase Memory

```bash
# Edit docker-compose.yml or add environment variable
MB_JAVA_TIMEZONE=UTC
JAVA_OPTS=-Xmx512m -Xms256m
```

#### D. Add Swap Space

```bash
# Create 2GB swap file
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile

# Make permanent
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

### Option 2: Upgrade Droplet (Recommended)

#### Recommended Plans:

| Plan | vCPU | RAM | Price | Best For |
|------|------|-----|-------|----------|
| **Basic** | 1 | 2GB | $12/mo | Current (minimal) |
| **Basic** | 2 | 4GB | $24/mo | ✅ **Recommended** |
| **Basic** | 4 | 8GB | $48/mo | Production |
| **CPU-Optimized** | 2 | 4GB | $36/mo | High CPU needs |

#### How to Upgrade:

1. Go to DigitalOcean Dashboard
2. Select your droplet
3. Click **Settings** → **Resize**
4. Choose new plan
5. Click **Resize Droplet**
6. Wait 1-2 minutes (downtime)

**Note**: You can resize down too, but it requires a snapshot first.

### Option 3: Split Services (Advanced)

Run Metabase on a separate smaller droplet:

- **Main Droplet** (1 vCPU, 2GB): DataKru app, MySQL, Nginx
- **Metabase Droplet** (1 vCPU, 1GB): Just Metabase

Total: ~$18/month (vs $24 for 4GB single droplet)

## 📈 Resource Monitoring

### Check Current Usage:

```bash
# Run the resource check script
./check-server-resources.sh

# Or manually:
free -h                    # Memory
df -h                      # Disk
top                        # Live processes
htop                       # Better process viewer (install: apt install htop)
```

### Set Up Monitoring:

```bash
# Install monitoring tools
sudo apt update
sudo apt install -y htop iotop nethogs

# Monitor in real-time
htop                        # CPU/Memory
iotop                       # Disk I/O
nethogs                     # Network
```

## 🎯 Recommendations

### For Current Setup (2GB RAM):

1. ✅ **Stop PostgreSQL** if not using it
2. ✅ **Add 2GB swap** space
3. ✅ **Limit MySQL** memory to 256MB
4. ✅ **Limit Metabase** to 512MB
5. ✅ **Monitor** with `htop`

### For Better Performance:

1. ✅ **Upgrade to 4GB RAM** ($24/month)
   - Comfortable for all services
   - Room for growth
   - Better user experience

2. ✅ **Consider 8GB** if you plan to:
   - Add more users
   - Run more data processing
   - Add more services

## 🔧 Quick Optimization Script

I'll create a script to optimize your current setup:

```bash
# Run optimization
./optimize-server-resources.sh
```

This will:
- Configure MySQL memory limits
- Add swap space
- Optimize Metabase memory
- Disable unnecessary services

## 📊 Expected Performance

### With 2GB RAM (Optimized):
- ⚠️ Works but slow under load
- ⚠️ May crash with multiple users
- ⚠️ Swap usage = slow performance

### With 4GB RAM:
- ✅ Smooth operation
- ✅ Handles multiple users
- ✅ No swap needed
- ✅ Room for growth

### With 8GB RAM:
- ✅ Excellent performance
- ✅ Production-ready
- ✅ Can handle heavy workloads
- ✅ Future-proof

## 💰 Cost Comparison

| Setup | Monthly Cost | Performance |
|-------|--------------|-------------|
| Current (2GB) | $12 | ⚠️ Limited |
| Optimized (2GB) | $12 | ⚠️ Better but still limited |
| Upgraded (4GB) | $24 | ✅ Good |
| Upgraded (8GB) | $48 | ✅ Excellent |

## 🚀 Next Steps

1. **Immediate**: Run `./check-server-resources.sh` to see current usage
2. **Short-term**: Optimize current setup (add swap, limit services)
3. **Long-term**: Upgrade to 4GB RAM for better performance

---

**Need Help?** Check your current usage first, then decide on optimization vs upgrade!
