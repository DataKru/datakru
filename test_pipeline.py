import requests
import json
import os
import pandas as pd
import time

# Create a test CSV file
def create_test_csv():
    # Create a simple dataset
    data = {
        'id': list(range(1, 11)),
        'name': ['John Doe', 'Jane Smith', 'Bob Johnson', 'Alice Brown', 'Charlie Davis',
                'David Wilson', 'Eva Martin', 'Frank Thomas', 'Grace Lee', 'Henry Adams'],
        'age': [25, 30, 35, 40, 45, 50, 55, 60, 65, 70],
        'salary': [50000, 60000, 70000, 80000, 90000, 100000, 110000, 120000, 130000, 140000],
        'department': ['IT', 'HR', 'Finance', 'Marketing', 'Sales',
                      'IT', 'HR', 'Finance', 'Marketing', 'Sales'],
        'hire_date': ['2020-01-01', '2019-05-15', '2018-10-30', '2017-03-22', '2016-07-14',
                     '2015-11-08', '2014-02-19', '2013-09-05', '2012-12-25', '2011-06-11']
    }
    
    df = pd.DataFrame(data)
    file_path = 'uploads/test_data.csv'
    df.to_csv(file_path, index=False)
    return file_path

def test_pipeline():
    # Create test data
    file_path = create_test_csv()
    print(f"Created test file: {file_path}")
    
    # Base URL for API
    base_url = "http://localhost:8000/api"
    
    # Test server connection
    max_retries = 10
    retry_delay = 3  # seconds
    connected = False
    
    for i in range(max_retries):
        try:
            response = requests.get(f"http://localhost:8000/health")
            if response.status_code == 200:
                print(f"Server is up and running after {i+1} attempts")
                connected = True
                break
        except requests.exceptions.ConnectionError:
            print(f"Waiting for server to start (attempt {i+1}/{max_retries})...")
            time.sleep(retry_delay)
    
    if not connected:
        print("Failed to connect to server after multiple attempts. Please check if the server is running.")
        return
    
    # Step 1: Create default configurations
    print("\n1. Creating default configurations...")
    response = requests.get(f"{base_url}/pipeline/create-default-configs")
    print(f"Status: {response.status_code}")
    print(response.json())
    
    # Step 2: Run data quality checks
    print("\n2. Running data quality checks...")
    response = requests.post(
        f"{base_url}/quality/run-quality-checks",
        json={"file_path": file_path}
    )
    print(f"Status: {response.status_code}")
    quality_results = response.json()
    print(json.dumps(quality_results, indent=2))
    
    # Step 3: Run data standardization
    print("\n3. Running data standardization...")
    response = requests.post(
        f"{base_url}/standardization/run-standardization",
        json={
            "file_path": file_path,
            "checks": [
                {
                    "check_name": "case_conversion",
                    "columns": ["name"],
                    "case_type": "upper"
                },
                {
                    "check_name": "date_conversion",
                    "columns": ["hire_date"],
                    "format": "%Y-%m-%d"
                }
            ]
        }
    )
    print(f"Status: {response.status_code}")
    standardization_results = response.json()
    print(json.dumps(standardization_results, indent=2))
    standardized_file = standardization_results.get("standardized_file")
    
    # Step 4: Run data mapping
    print("\n4. Running data mapping...")
    response = requests.post(
        f"{base_url}/mapping/run-mapping",
        json={
            "file_path": standardized_file,
            "checks": [
                {
                    "check_name": "simple_field_mapping",
                    "source_columns": ["name"],
                    "target_columns": ["full_name"]
                },
                {
                    "check_name": "concatenate_columns",
                    "source_columns_list": [["department", "id"]],
                    "target_columns": ["department_id"],
                    "separators": ["-"]
                }
            ]
        }
    )
    print(f"Status: {response.status_code}")
    mapping_results = response.json()
    print(json.dumps(mapping_results, indent=2))
    mapped_file = mapping_results.get("mapped_file")
    
    # Step 5: Run data transformation
    print("\n5. Running data transformation...")
    response = requests.post(
        f"{base_url}/transformation/run-transformation",
        json={
            "file_path": mapped_file,
            "checks": [
                {
                    "check_name": "column_average",
                    "columns": ["age", "salary"]
                },
                {
                    "check_name": "expression_column",
                    "expression": "salary * 1.1",
                    "new_column": "new_salary"
                }
            ]
        }
    )
    print(f"Status: {response.status_code}")
    transformation_results = response.json()
    print(json.dumps(transformation_results, indent=2))
    transformed_file = transformation_results.get("transformed_file")
    
    # Step 6: Run the complete pipeline
    print("\n6. Running the complete pipeline...")
    response = requests.post(
        f"{base_url}/pipeline/run-pipeline",
        json={"file_path": file_path}
    )
    print(f"Status: {response.status_code}")
    pipeline_results = response.json()
    print(json.dumps(pipeline_results, indent=2))
    
    print("\nTest completed successfully!")

if __name__ == "__main__":
    # Run the test
    test_pipeline() 