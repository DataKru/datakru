#!/bin/bash
# Script to fix/recreate virtual environment

cd /Users/iamaditya010/Documents/Code/dataengineeringapp

echo "🔧 Fixing virtual environment..."

# Remove old venv if it exists
if [ -d "venv" ]; then
    echo "📦 Removing old virtual environment..."
    rm -rf venv
fi

# Create new virtual environment
echo "✨ Creating new virtual environment..."
python3 -m venv venv

# Activate venv
echo "🔌 Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "⬆️  Upgrading pip..."
pip install --upgrade pip

# Install requirements
echo "📥 Installing requirements..."
pip install -r requirements.txt

echo ""
echo "✅ Virtual environment fixed!"
echo ""
echo "Now you can run:"
echo "  source venv/bin/activate"
echo "  python migrations/create_testing_tables.py"
