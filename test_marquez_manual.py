#!/usr/bin/env python3
"""
Manual Marquez Test Script
This script manually tests Marquez functionality to verify it's working correctly
"""

import sys
import os
sys.path.append('/opt/datakru/datakru')

from app.utils.marquez_client import DataKruLineageTracker, MarquezClient
import logging
import uuid
from datetime import datetime

# Enable debug logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_marquez_manually():
    """Test Marquez functionality manually"""
    print("🧪 MANUAL MARQUEZ TEST")
    print("======================")
    
    try:
        # Test 1: Basic Marquez Client
        print("\n1️⃣ Testing basic Marquez client...")
        client = MarquezClient("http://206.189.130.253:5000")
        
        # Test namespaces
        namespaces = client._make_request("GET", "namespaces")
        print(f"   Namespaces: {namespaces}")
        
        # Test 2: Create test namespace
        print("\n2️⃣ Creating test namespace...")
        test_namespace = f"test_namespace_{uuid.uuid4().hex[:8]}"
        namespace_result = client._make_request("POST", f"namespaces/{test_namespace}", {
            "name": test_namespace,
            "ownerName": "test_user",
            "description": "Test namespace for manual testing"
        })
        print(f"   Namespace creation: {namespace_result}")
        
        # Test 3: Create test dataset
        print("\n3️⃣ Creating test dataset...")
        test_dataset = f"test_dataset_{uuid.uuid4().hex[:8]}"
        dataset_result = client.create_dataset(
            namespace=test_namespace,
            dataset_name=test_dataset,
            description="Test dataset for manual testing",
            fields=[{"name": "test_column", "type": "string"}]
        )
        print(f"   Dataset creation: {dataset_result}")
        
        # Test 4: Create test job
        print("\n4️⃣ Creating test job...")
        test_job = f"test_job_{uuid.uuid4().hex[:8]}"
        job_result = client.create_job(
            namespace=test_namespace,
            job_name=test_job,
            description="Test job for manual testing",
            inputs=[f"dataset:{test_namespace}:{test_dataset}"],
            outputs=[f"dataset:{test_namespace}:{test_dataset}"]
        )
        print(f"   Job creation: {job_result}")
        
        # Test 5: Start and complete a run
        print("\n5️⃣ Testing job run...")
        run_id = str(uuid.uuid4())
        
        # Start run
        start_result = client.start_run(
            namespace=test_namespace,
            job_name=test_job,
            run_id=run_id,
            run_args={"test": "manual_test"}
        )
        print(f"   Run start: {start_result}")
        
        # Complete run
        complete_result = client.complete_run(
            namespace=test_namespace,
            job_name=test_job,
            run_id=run_id,
            outputs=[{
                "name": test_dataset,
                "namespace": test_namespace,
                "type": "DB_TABLE"
            }]
        )
        print(f"   Run completion: {complete_result}")
        
        # Test 6: Lineage Tracker
        print("\n6️⃣ Testing DataKru Lineage Tracker...")
        tracker = DataKruLineageTracker()
        
        # Test ingestion tracking
        ingestion_run_id = tracker.track_data_ingestion(
            file_name="manual_test_file.csv",
            file_path="/tmp/manual_test.csv",
            file_size=1024,
            columns=["col1", "col2", "col3"],
            row_count=100,
            user_id="manual_test_user"
        )
        print(f"   Ingestion tracking run_id: {ingestion_run_id}")
        
        # Complete ingestion
        tracker.complete_data_ingestion(
            file_name="manual_test_file.csv",
            user_id="manual_test_user",
            run_id=ingestion_run_id,
            processed_columns=["col1", "col2", "col3"],
            processed_row_count=100
        )
        print(f"   Ingestion tracking completed")
        
        # Test 7: Verify data in Marquez
        print("\n7️⃣ Verifying data in Marquez...")
        
        # Check namespaces
        final_namespaces = client._make_request("GET", "namespaces")
        print(f"   Final namespaces: {final_namespaces}")
        
        # Check datasets in test namespace
        datasets = client._make_request("GET", f"namespaces/{test_namespace}/datasets")
        print(f"   Datasets in {test_namespace}: {datasets}")
        
        # Check jobs in test namespace
        jobs = client._make_request("GET", f"namespaces/{test_namespace}/jobs")
        print(f"   Jobs in {test_namespace}: {jobs}")
        
        # Check datakru namespace
        try:
            datakru_datasets = client._make_request("GET", "namespaces/datakru/datasets")
            print(f"   Datasets in datakru namespace: {datakru_datasets}")
        except:
            print("   No datakru namespace found yet")
        
        print("\n🎉 MANUAL TEST COMPLETED!")
        print("=========================")
        print(f"Test namespace: {test_namespace}")
        print(f"Test dataset: {test_dataset}")
        print(f"Test job: {test_job}")
        print(f"Test run: {run_id}")
        print(f"Ingestion run: {ingestion_run_id}")
        
        print("\n📋 CHECK MARQUEZ UI:")
        print("=====================")
        print("1. Go to: http://206.189.130.253:3000")
        print("2. Look for namespace: 'datakru'")
        print("3. Look for datasets and jobs")
        print("4. Check if counts are no longer 0")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_marquez_manually()
