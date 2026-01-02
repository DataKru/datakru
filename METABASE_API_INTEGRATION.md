# DataKru + Metabase API Integration

## Overview

This integration enables:
1. **API-based login** - DataKru users are automatically synced to Metabase
2. **Shared databases** - Three-tier database structure for analytics
3. **Seamless navigation** - Users click "Visualization" and get auto-logged into Metabase

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         DataKru Application                          │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────────────────┐ │
│  │  User Login  │──▶│ Metabase API │──▶│ Auto-create/login user   │ │
│  └──────────────┘   │   Service    │   │ in Metabase              │ │
│                     └──────────────┘   └──────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
                                │
         ┌──────────────────────┼──────────────────────┐
         ▼                      ▼                      ▼
┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐
│ 1) datakru      │   │ 2) metabase     │   │ 3) datakru_     │
│ (Master DB)     │   │ (Metadata)      │   │    analytics    │
├─────────────────┤   ├─────────────────┤   ├─────────────────┤
│ - users         │   │ - core_user     │   │ - user_stats    │
│ - sessions      │   │ - report_card   │   │ - platform_     │
│ - user_datasets │   │ - dashboard     │   │   metrics       │
│ - analysis_     │   │ - ...           │   │ - sample_sales  │
│   results       │   │                 │   │                 │
│ - metabase_     │   │                 │   │                 │
│   user_sync     │   │                 │   │                 │
└─────────────────┘   └─────────────────┘   └─────────────────┘
         │                                           │
         └───────────────────┬───────────────────────┘
                             ▼
                   ┌─────────────────┐
                   │    Metabase     │
                   │  (Visualization)│
                   └─────────────────┘
```

## Database Structure

### 1. DataKru Master Database (`datakru`)
Main application database:
- `users` - User accounts
- `user_activity_log` - Tracks all user actions
- `user_datasets` - Metadata about uploaded files
- `analysis_results` - EDA and analysis results
- `metabase_user_sync` - Links DataKru users to Metabase users

### 2. Metabase Database (`metabase`)
Managed by Metabase itself - stores dashboards, questions, etc.

### 3. Analytics Database (`datakru_analytics`)
Shared analytics data for visualization:
- `user_stats_daily` - Per-user daily statistics
- `platform_metrics_daily` - Platform-wide metrics
- `sample_sales_data` - Sample data for testing

## API Endpoints

### Health Check
```bash
GET /api/metabase/health

Response:
{
  "healthy": true,
  "status": "ok",
  "url": "http://localhost:3001"
}
```

### Sync User
Creates a DataKru user in Metabase (if not exists) and returns session.
```bash
POST /api/metabase/sync-user
Content-Type: application/json

{
  "datakru_user_id": 1,
  "email": "user@example.com",
  "first_name": "John",
  "last_name": "Doe",
  "password": "userpassword"
}

Response:
{
  "success": true,
  "metabase_user_id": 2,
  "session_token": "abc123...",
  "metabase_url": "http://localhost:3001"
}
```

### Login
Login existing user and get session token.
```bash
POST /api/metabase/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "userpassword"
}

Response:
{
  "success": true,
  "session_token": "abc123...",
  "metabase_url": "http://localhost:3001"
}
```

### Redirect (Seamless Login)
Login and redirect to Metabase in one step.
```bash
GET /api/metabase/redirect?email=user@example.com&password=userpassword

Response: 302 Redirect to Metabase with session cookie set
```

### List Databases
```bash
GET /api/metabase/databases

Response:
{
  "databases": [
    {"id": 1, "name": "Sample Database", "engine": "h2"},
    {"id": 2, "name": "DataKru Analytics", "engine": "mysql"},
    {"id": 3, "name": "DataKru Main", "engine": "mysql"}
  ]
}
```

## Deployment

### Step 1: Copy Files to Server
```bash
# From your local machine
scp deploy/setup-integration-tables.sql root@206.189.130.253:/tmp/
scp deploy/deploy-metabase-integration.sh root@206.189.130.253:/tmp/
```

### Step 2: Run Setup Script
```bash
# On the server
chmod +x /tmp/deploy-metabase-integration.sh
/tmp/deploy-metabase-integration.sh
```

### Step 3: Deploy DataKru Code
Update your DataKru deployment with the new files:
- `app/services/metabase_auth_service.py`
- `app/routers/metabase_integration.py`
- Updated `app/main.py`

### Step 4: Test
```bash
# Test health
curl http://206.189.130.253:8000/api/metabase/health

# Test sync
curl -X POST http://206.189.130.253:8000/api/metabase/sync-user \
  -H "Content-Type: application/json" \
  -d '{
    "datakru_user_id": 1,
    "email": "test@example.com",
    "first_name": "Test",
    "last_name": "User",
    "password": "TestPass123"
  }'
```

## Frontend Integration

### Option 1: Direct Link with Auto-Login
```html
<a href="/api/metabase/redirect?email={{user.email}}&password={{user.password}}">
  Open Visualization
</a>
```

### Option 2: JavaScript with Session Token
```javascript
async function openMetabase() {
  const response = await fetch('/api/metabase/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      email: currentUser.email,
      password: currentUser.password
    })
  });
  
  const data = await response.json();
  if (data.success) {
    // Cookie is set, just redirect
    window.open(data.metabase_url, '_blank');
  }
}
```

### Option 3: Embed Dashboard (iframe)
```html
<iframe 
  src="http://206.189.130.253:3001/public/dashboard/YOUR_DASHBOARD_ID"
  width="100%" 
  height="600"
  frameborder="0">
</iframe>
```

## Environment Variables

Add to your `.env` file:
```env
METABASE_URL=http://localhost:3001
METABASE_ADMIN_EMAIL=adityanarayanpadhi@gmail.com
METABASE_ADMIN_PASSWORD=your_metabase_password
```

## Security Considerations

1. **Password handling**: Currently passes password in URL for redirect. Consider:
   - Using encrypted tokens
   - Session-based approach with cookies
   - JWT tokens

2. **HTTPS**: Enable HTTPS in production for secure cookie handling

3. **CORS**: Configure CORS if embedding Metabase in iframe from different domain
