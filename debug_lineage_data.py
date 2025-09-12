#!/usr/bin/env python3
"""
Debug script to check what's actually stored in the lineage database
"""

import sqlite3
import json
from pathlib import Path

def debug_lineage_data():
    """Debug the lineage database to see what's actually stored"""
    
    # Connect to the lineage database
    db_path = Path("lineage_data/lineage.db")
    if not db_path.exists():
        print("❌ Lineage database not found!")
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("🔍 DEBUGGING LINEAGE DATABASE")
    print("=" * 50)
    
    # Check namespaces
    print("\n📁 NAMESPACES:")
    cursor.execute("SELECT * FROM namespaces")
    namespaces = cursor.fetchall()
    for ns in namespaces:
        print(f"  - ID: {ns[0]}, Name: {ns[1]}, Created: {ns[2]}")
    
    # Check datasets
    print("\n📊 DATASETS:")
    cursor.execute("SELECT * FROM datasets")
    datasets = cursor.fetchall()
    for ds in datasets:
        print(f"  - ID: {ds[0]}, Namespace ID: {ds[1]}, Name: '{ds[2]}', Type: {ds[3]}")
        print(f"    Description: {ds[4]}")
        print(f"    Fields: {ds[5]}")
        print(f"    Created: {ds[6]}")
        print()
    
    # Check jobs
    print("\n⚙️ JOBS:")
    cursor.execute("SELECT * FROM jobs")
    jobs = cursor.fetchall()
    for job in jobs:
        print(f"  - ID: {job[0]}, Namespace ID: {job[1]}, Name: '{job[2]}', Type: {job[3]}")
        print(f"    Description: {job[4]}")
        print(f"    Inputs: {job[5]}")
        print(f"    Outputs: {job[6]}")
        print(f"    Created: {job[7]}")
        print()
    
    # Check runs
    print("\n🏃 RUNS:")
    cursor.execute("SELECT * FROM runs")
    runs = cursor.fetchall()
    for run in runs:
        print(f"  - ID: {run[0]}, Job ID: {run[1]}, State: {run[2]}")
        print(f"    Start: {run[3]}, End: {run[4]}")
        print(f"    Inputs: {run[7]}, Outputs: {run[6]}")
        print(f"    Created: {run[8]}")
        print()
    
    conn.close()
    
    print("\n✅ Debug complete!")

if __name__ == "__main__":
    debug_lineage_data()
