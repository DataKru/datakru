# DataKru Architecture Documentation

## Current Architecture (As Deployed)

### 1. **MySQL Database**
- **Location**: Running on **HOST** (Ubuntu VM), NOT in Docker
- **Service**: `systemctl status mysql` (systemd service)
- **Port**: 3306
- **Bind Address**: `0.0.0.0` (listening on all interfaces)
- **Databases**:
  - `datakru` - Main DataKru application database
  - `metabase` - Metabase metadata database
- **Users**:
  - `datakru_user` - For DataKru application
  - `metabase_user` - For Metabase

### 2. **Metabase**
- **Location**: Running in **Docker container**
- **Image**: `metabase/metabase:latest`
- **Port**: 3001 (host) → 3000 (container)
- **Network Mode**: Currently `host` (after recent fix attempt)
- **Issue**: Can't connect to MySQL on host

### 3. **DataKru Application**
- **Location**: Running on **HOST** (FastAPI/Python)
- **Port**: 8000
- **Database**: Connects to MySQL on `localhost:3306`

## Network Architecture

```
┌─────────────────────────────────────────────────────────┐
│              Ubuntu VM (206.189.130.253)                │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  MySQL (Host Service)                          │   │
│  │  - Port: 3306                                  │   │
│  │  - Bind: 0.0.0.0 (all interfaces)             │   │
│  │  - Databases: datakru, metabase                │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  DataKru (FastAPI)                             │   │
│  │  - Port: 8000                                  │   │
│  │  - Connects to: localhost:3306                 │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  Metabase (Docker Container)                   │   │
│  │  - Port: 3001 (host) → 3000 (container)        │   │
│  │  - Network: host (current)                     │   │
│  │  - Should connect to: localhost:3306           │   │
│  │  - Issue: Connection failing                   │   │
│  └─────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

## Connection Flow

### Current Setup (Host Network Mode)
```
Metabase Container (host network)
    ↓
localhost:3306
    ↓
MySQL on Host
```

### Previous Setup (Bridge Network - Failed)
```
Metabase Container (bridge network)
    ↓
172.17.0.1:3306 (Docker bridge gateway)
    ↓
MySQL on Host
```

## Why Connection is Failing

### Possible Causes:
1. **MySQL not accepting connections from localhost** (unlikely, but possible)
2. **Metabase crashing before connection attempt** (OutOfMemory or other error)
3. **MySQL user permissions** (user exists but can't connect from container)
4. **Network configuration** (host network mode not working properly)

## Recommended Fix

### Option 1: Fix Host Network Mode (Current)
- Metabase is in host network mode
- Should connect to `localhost:3306`
- Need to verify MySQL accepts localhost connections
- Need to check Metabase logs for actual error

### Option 2: Use Bridge Network Properly
- Put Metabase back in bridge network
- Use `172.17.0.1` as MySQL host
- Ensure MySQL user has permissions for `172.17.0.%`
- Ensure MySQL bind-address is `0.0.0.0`

### Option 3: Move MySQL to Docker (Not Recommended)
- Would require data migration
- More complex setup
- Not necessary for current use case

## Next Steps

1. **Check actual error** in Metabase logs
2. **Verify MySQL accepts localhost connections**
3. **Test connection manually** from inside container
4. **Fix based on actual error**
