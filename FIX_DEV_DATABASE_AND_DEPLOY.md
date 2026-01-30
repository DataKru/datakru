# Fix: Deploy Relationship Fix + Create Dev User

## Issue 1: SQLAlchemy Relationship Error

The fix I made needs to be deployed to the server.

## Issue 2: User Doesn't Exist in Dev Database

You're trying to use production credentials, but dev uses a separate database.

## Solution

### Step 1: Deploy the Fix

```bash
# On local machine
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Check status
git status

# Add the fix
git add app/models/testing.py

# Commit
git commit -m "Fix TestResult.execution relationship - add primaryjoin"

# Push to dev
git push origin dev
```

### Step 2: Update Server and Restart

```bash
# On server
cd /opt/datakru/datakru_dev

# Pull latest changes
git pull origin dev

# Clear Python cache
rm -rf app/__pycache__ app/models/__pycache__

# Restart service
systemctl restart datakru-dev
sleep 5
systemctl status datakru-dev
```

### Step 3: Create User in Dev Database

You have two options:

**Option A: Create a new user via registration page**
- Go to: `http://dev.datakru.com/auth/register`
- Create a new account

**Option B: Copy user from production database**

```bash
# On server - connect to production database
mysql -u root -p datakru

# Find your user
SELECT id, username, email, hashed_password FROM users WHERE username='your_username';

# Copy the hashed_password value, then exit
EXIT;

# Connect to dev database
mysql -u root -p datakru_dev

# Insert user (replace values)
INSERT INTO users (username, email, hashed_password, full_name, is_active, is_admin, created_at)
SELECT username, email, hashed_password, full_name, is_active, is_admin, created_at
FROM datakru.users
WHERE username='your_username';

# Verify
SELECT * FROM users;

EXIT;
```

**Option C: Create user directly in dev database**

```bash
# On server
cd /opt/datakru/datakru_dev
source venv/bin/activate

# Use Python to create user (will hash password automatically)
python << 'EOF'
from app.database import SessionLocal
from app.models.user import User
from app.services.auth import get_password_hash

db = SessionLocal()
try:
    # Create user
    user = User(
        username="your_username",
        email="your_email@example.com",
        hashed_password=get_password_hash("your_password"),
        full_name="Your Name",
        is_active=True,
        is_admin=True
    )
    db.add(user)
    db.commit()
    print(f"✅ User created: {user.username}")
except Exception as e:
    print(f"❌ Error: {e}")
    db.rollback()
finally:
    db.close()
EOF
```

### Step 4: Test Login

After creating the user:
1. Go to: `http://dev.datakru.com/auth/login`
2. Login with your dev credentials
3. Should redirect to: `http://dev.datakru.com/tools/testing`

---

## Quick Summary

1. ✅ Deploy relationship fix (git pull)
2. ✅ Create user in dev database
3. ✅ Login and access Testing Platform
