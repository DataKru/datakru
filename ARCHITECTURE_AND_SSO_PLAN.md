# DataKru Architecture & SSO Integration Plan

## Current Architecture

### 1. **DataKru Main Application**
- **Framework**: FastAPI (Python)
- **Database**: MySQL (`datakru` database)
- **Authentication**: JWT tokens stored in cookies (`session_token`)
- **User Storage**: `uploads/user_{id}/` for user files
- **Port**: 8000 (main app)

### 2. **Metabase (Visualization)**
- **Framework**: Java/Clojure application
- **Metadata Database**: MySQL (`metabase` database)
- **Port**: 3001
- **Current Issue**: Stuck at 30% initialization (MySQL connection)

### 3. **Current Flow**
```
User Login → DataKru Dashboard → Click "Data Visualization" → Redirect to Metabase (separate login required)
```

## Problems Identified

1. **MySQL Connection Issue**: Metabase can't connect to MySQL metadata database
2. **No SSO**: Users must login twice (DataKru + Metabase)
3. **Database-First Approach**: Currently requires database setup before visualization
4. **No File-Based Visualization**: Can't visualize uploaded files directly

## Proposed Solution

### Phase 1: Fix MySQL Connection (Structural Fix)

**Root Cause**: Metabase container can't reach MySQL on host

**Solution**: Use proper Docker networking with `host.docker.internal` and ensure MySQL accepts connections

```yaml
# docker-compose.yml
services:
  metabase:
    environment:
      MB_DB_TYPE: mysql
      MB_DB_HOST: host.docker.internal  # Use this instead of 172.17.0.1
      MB_DB_PORT: 3306
      MB_DB_DBNAME: metabase
      MB_DB_USER: metabase_user
      MB_DB_PASS: DataKru2024#Metabase
    extra_hosts:
      - "host.docker.internal:host-gateway"  # Required for Docker
```

### Phase 2: Single Sign-On (SSO) Integration

**Goal**: User logs into DataKru once, Metabase auto-authenticates

**Approach**: Use Metabase's JWT-based SSO

#### 2.1 Configure Metabase for JWT SSO

1. **Enable JWT Authentication in Metabase**
   - Admin → Settings → Authentication → JWT
   - Configure JWT secret (same as DataKru's `SECRET_KEY`)
   - Set JWT identity claim to `sub` (username)

2. **Generate JWT Token in DataKru**
   - When user clicks "Data Visualization"
   - Generate JWT with user info
   - Redirect to Metabase with JWT token

#### 2.2 Implementation

```python
# app/routers/web_pages.py
@router.get("/tools/visualization")
async def visualization_redirect(request: Request, db: Session = Depends(get_db)):
    """Redirect to Metabase with JWT SSO"""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect
    
    # Generate JWT token for Metabase
    from app.services.auth import create_access_token
    from datetime import timedelta
    
    # Create token with user info
    token_data = {
        "sub": user.username,  # Metabase expects 'sub' for username
        "email": user.email,
        "first_name": user.full_name.split()[0] if user.full_name else user.username,
        "last_name": user.full_name.split()[-1] if user.full_name and len(user.full_name.split()) > 1 else "",
    }
    
    token = create_access_token(
        data=token_data,
        expires_delta=timedelta(hours=24)  # Longer expiry for SSO
    )
    
    # Redirect to Metabase with JWT
    metabase_url = os.getenv("METABASE_URL", "http://206.189.130.253:3001")
    redirect_url = f"{metabase_url}/auth/sso?jwt={token}"
    
    return RedirectResponse(url=redirect_url, status_code=302)
```

### Phase 3: File-Based Visualization (Recommended Approach)

**Goal**: Allow users to visualize uploaded files directly without database setup

#### 3.1 Architecture

```
User Uploads File → DataKru Processes → Convert to SQLite/Parquet → Metabase Reads → Visualization
```

#### 3.2 Implementation Strategy

**Option A: SQLite per User (Recommended)**
- Create SQLite database for each user: `uploads/user_{id}/data.db`
- When user uploads file, load into SQLite
- Connect SQLite to Metabase as a database source
- Users can visualize immediately

**Option B: Parquet Files**
- Convert uploaded files to Parquet format
- Use Metabase's file-based connectors (if available)
- Or use DuckDB connector to read Parquet files

**Option C: Temporary MySQL Tables**
- Load uploaded files into temporary MySQL tables
- Connect to Metabase
- Clean up after session

#### 3.3 Recommended: SQLite Approach

**Why SQLite?**
- ✅ No setup required
- ✅ File-based (easy to backup)
- ✅ Fast for small-medium datasets
- ✅ Metabase supports SQLite natively
- ✅ User isolation (one DB per user)

**Implementation**:

```python
# app/services/file_to_database.py
import sqlite3
import pandas as pd
import os

class FileToDatabaseService:
    def __init__(self, user_id: int):
        self.user_id = user_id
        self.db_path = f"uploads/user_{user_id}/data.db"
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
    
    def load_file_to_db(self, file_path: str, table_name: str = None):
        """Load uploaded file into SQLite database"""
        if not table_name:
            table_name = os.path.basename(file_path).split('.')[0]
        
        # Read file
        ext = file_path.split('.')[-1].lower()
        if ext == 'csv':
            df = pd.read_csv(file_path)
        elif ext in ['xlsx', 'xls']:
            df = pd.read_excel(file_path)
        else:
            raise ValueError(f"Unsupported format: {ext}")
        
        # Load into SQLite
        conn = sqlite3.connect(self.db_path)
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        conn.close()
        
        return {
            "database": self.db_path,
            "table": table_name,
            "rows": len(df),
            "columns": list(df.columns)
        }
    
    def get_tables(self):
        """List all tables in user's SQLite database"""
        if not os.path.exists(self.db_path):
            return []
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()
        return tables
```

**Metabase Connection**:
- Add SQLite database connection in Metabase
- Point to `uploads/user_{id}/data.db`
- Auto-sync schema
- Users can create visualizations immediately

### Phase 4: Enhanced Dashboard Creation Flow

**New User Flow**:

1. **User uploads file** → Saved to `uploads/user_{id}/`
2. **User clicks "Visualize"** → File loaded into SQLite
3. **Auto-connect to Metabase** → SQLite database added to Metabase
4. **Redirect to Metabase** → User sees their data ready to visualize
5. **Create dashboard** → No database setup needed!

## Implementation Priority

### Immediate (Fix Current Issue)
1. ✅ Fix MySQL connection for Metabase metadata
2. ✅ Ensure Metabase initializes properly

### Short Term (1-2 weeks)
1. Implement SQLite-based file storage
2. Auto-load uploaded files to SQLite
3. Auto-connect SQLite to Metabase

### Medium Term (2-4 weeks)
1. Implement JWT SSO
2. Auto-redirect with authentication
3. User-specific Metabase databases

### Long Term (Future)
1. Database support (MySQL, PostgreSQL)
2. Real-time data sync
3. Advanced analytics features

## File Structure

```
dataengineeringapp/
├── app/
│   ├── services/
│   │   ├── file_to_database.py  # NEW: Convert files to SQLite
│   │   ├── metabase_service.py  # UPDATE: Add SQLite connection
│   │   └── auth.py              # UPDATE: Add JWT for SSO
│   ├── routers/
│   │   ├── ingestion.py        # UPDATE: Auto-load to SQLite
│   │   ├── dashboards.py       # UPDATE: File-based visualization
│   │   └── web_pages.py        # UPDATE: SSO redirect
│   └── ...
├── uploads/
│   ├── user_1/
│   │   ├── data.csv
│   │   └── data.db             # SQLite database
│   └── user_2/
│       ├── sales.xlsx
│       └── data.db
└── ...
```

## Benefits

1. **Single Login**: User logs in once, everything works
2. **No Database Setup**: Files automatically become visualizable
3. **Fast**: SQLite is fast for most use cases
4. **Isolated**: Each user has their own database
5. **Simple**: No complex database management
6. **Scalable**: Can migrate to MySQL/PostgreSQL later

## Next Steps

1. Fix MySQL connection (structural fix)
2. Implement SQLite file storage
3. Test file-based visualization
4. Implement SSO
5. Deploy and test end-to-end
