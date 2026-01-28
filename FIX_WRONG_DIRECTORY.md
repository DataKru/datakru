# Fix: Wrong Directory Issue

## Issue
You're in `/opt/datakru` but need to be in `/opt/datakru/datakru_dev`.

Also, venv and .env were created in wrong location.

## Fix

```bash
# On server - navigate to correct directory
cd /opt/datakru/datakru_dev

# Create venv in the correct location
python3 -m venv venv

# Activate venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Create directories
mkdir -p uploads static/reports config logs

# Create .env file in correct location
cat > .env << EOF
ENVIRONMENT=development
DATABASE_URL=mysql+pymysql://datakru_dev_user:DataKru2024#Dev@localhost/datakru_dev
SECRET_KEY=dev-secret-key-change-in-production
DEBUG=True
PORT=8001
GA_MEASUREMENT_ID=G-ME2H3EWKWC
EOF

# Now run migration (from correct directory)
python migrations/create_testing_tables.py
```

## Clean Up Wrong Files (Optional)

If you want to clean up the wrong venv and .env:

```bash
# Remove wrong venv and .env from parent directory
cd /opt/datakru
rm -rf venv .env
```
