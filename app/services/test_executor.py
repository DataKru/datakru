"""
Test Executor Service

This module handles test execution, data loading, and result storage.
"""

import pandas as pd
import os
import uuid
import requests
from datetime import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import create_engine

from app.models.testing import Test, TestResult, TestExecution
from app.services.test_validator import TestValidator


class TestExecutor:
    """Execute tests and store results"""
    
    def __init__(self, db: Session):
        self.db = db
        self.validator = TestValidator()
    
    def load_data(self, data_source_type: str, data_source_config: Dict[str, Any]) -> pd.DataFrame:
        """
        Load data from various sources.
        
        Args:
            data_source_type: Type of data source (file, database, api)
            data_source_config: Configuration dictionary for the data source
            
        Returns:
            pandas DataFrame with loaded data
            
        Raises:
            ValueError: If data source type is unknown or config is invalid
            FileNotFoundError: If file path doesn't exist
            Exception: For database/API connection errors
        """
        if data_source_type == "file":
            return self._load_from_file(data_source_config)
        elif data_source_type == "database":
            return self._load_from_database(data_source_config)
        elif data_source_type == "api":
            return self._load_from_api(data_source_config)
        else:
            raise ValueError(f"Unknown data source type: {data_source_type}. Supported: file, database, api")
    
    def _load_from_file(self, config: Dict[str, Any]) -> pd.DataFrame:
        """Load data from a file"""
        # Support file_path, path (UI), and filePath (camelCase)
        file_path = (
            config.get("file_path")
            or config.get("path")
            or config.get("filePath")
        )
        if not file_path:
            raise ValueError(
                "file_path or path is required in data_source_config for file data source. "
                "Use e.g. {\"file_path\": \"/path/to/file.csv\"} or {\"path\": \"/path/to/file.csv\"}."
            )
        
        # Check if file exists
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Determine file type from extension
        file_extension = file_path.split(".")[-1].lower()
        
        try:
            if file_extension == "csv":
                # Try to detect encoding
                encoding = config.get("encoding", "utf-8")
                try:
                    df = pd.read_csv(file_path, encoding=encoding)
                except UnicodeDecodeError:
                    # Fallback to latin-1
                    df = pd.read_csv(file_path, encoding='latin-1')
            elif file_extension in ["xlsx", "xls"]:
                sheet_name = config.get("sheet_name", 0)
                df = pd.read_excel(file_path, sheet_name=sheet_name)
            elif file_extension == "parquet":
                df = pd.read_parquet(file_path)
            elif file_extension == "json":
                orient = config.get("orient", "records")
                df = pd.read_json(file_path, orient=orient)
            else:
                raise ValueError(f"Unsupported file format: {file_extension}. Supported: csv, xlsx, xls, parquet, json")
            
            return df
            
        except Exception as e:
            raise Exception(f"Error loading file {file_path}: {str(e)}")
    
    def _load_from_database(self, config: Dict[str, Any]) -> pd.DataFrame:
        """Load data from a database"""
        # Support both connection_string (from UI) and separate parameters
        connection_string = config.get("connection_string")
        table_or_query = config.get("table_or_query") or config.get("query")
        
        # If connection_string is provided (from UI), use it directly
        if connection_string and table_or_query:
            try:
                # Create engine from connection string
                engine = create_engine(connection_string)
                with engine.connect() as connection:
                    # If table_or_query looks like a table name (no SELECT), make it a query
                    if table_or_query.upper().strip().startswith("SELECT"):
                        query = table_or_query
                    else:
                        # Assume it's a table name
                        query = f"SELECT * FROM {table_or_query}"
                    
                    df = pd.read_sql(query, connection)
                return df
            except Exception as e:
                raise Exception(f"Error loading data from database: {str(e)}")
        
        # Fallback to original format (separate parameters)
        db_type = config.get("db_type")
        query = config.get("query")
        
        if not db_type:
            raise ValueError("db_type or connection_string is required in data_source_config for database data source")
        if not query:
            raise ValueError("query or table_or_query is required in data_source_config for database data source")
        
        # Get connection parameters
        host = config.get("host")
        port = config.get("port", 3306)  # Default MySQL port
        database = config.get("database")
        username = config.get("username")
        password = config.get("password")
        
        if not all([host, database, username, password]):
            raise ValueError("host, database, username, and password are required for database connection")
        
        try:
            # Create connection string based on database type
            if db_type == "postgresql":
                conn_str = f"postgresql://{username}:{password}@{host}:{port}/{database}"
            elif db_type == "mysql":
                conn_str = f"mysql+pymysql://{username}:{password}@{host}:{port}/{database}"
            elif db_type == "mssql":
                conn_str = f"mssql+pymssql://{username}:{password}@{host}:{port}/{database}"
            elif db_type == "sqlite":
                conn_str = f"sqlite:///{database}"
            else:
                raise ValueError(f"Unsupported database type: {db_type}. Supported: postgresql, mysql, mssql, sqlite")
            
            # Create engine and execute query
            engine = create_engine(conn_str)
            with engine.connect() as connection:
                df = pd.read_sql(query, connection)
            
            return df
            
        except Exception as e:
            raise Exception(f"Error loading data from database: {str(e)}")
    
    def _load_from_api(self, config: Dict[str, Any]) -> pd.DataFrame:
        """Load data from an API endpoint"""
        url = config.get("url")
        
        if not url:
            raise ValueError("url is required in data_source_config for api data source")
        
        try:
            # Get request parameters
            method = config.get("method", "GET").upper()
            headers = config.get("headers", {})
            params = config.get("params", {})
            data = config.get("data")
            json_data = config.get("json")
            
            # Make request
            if method == "GET":
                response = requests.get(url, headers=headers, params=params, timeout=30)
            elif method == "POST":
                response = requests.post(url, headers=headers, params=params, data=data, json=json_data, timeout=30)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}. Supported: GET, POST")
            
            response.raise_for_status()
            
            # Parse response based on content type
            content_type = response.headers.get("content-type", "").lower()
            
            if "json" in content_type:
                data = response.json()
                # Handle different JSON structures
                if isinstance(data, list):
                    df = pd.DataFrame(data)
                elif isinstance(data, dict):
                    # Try common keys
                    if "data" in data:
                        df = pd.DataFrame(data["data"])
                    elif "results" in data:
                        df = pd.DataFrame(data["results"])
                    elif "records" in data:
                        df = pd.DataFrame(data["records"])
                    else:
                        # Flatten dict
                        df = pd.json_normalize(data)
                else:
                    raise ValueError("Unable to parse JSON response into DataFrame")
            elif "csv" in content_type:
                df = pd.read_csv(pd.io.common.StringIO(response.text))
            else:
                # Try to parse as JSON anyway
                try:
                    data = response.json()
                    if isinstance(data, list):
                        df = pd.DataFrame(data)
                    else:
                        df = pd.json_normalize(data)
                except:
                    raise ValueError(f"Unable to parse response with content-type: {content_type}")
            
            return df
            
        except requests.exceptions.RequestException as e:
            raise Exception(f"Error loading data from API: {str(e)}")
        except Exception as e:
            raise Exception(f"Error parsing API response: {str(e)}")
    
    def execute_test(self, test: Test, execution_id: str, user_id: int) -> TestResult:
        """
        Execute a single test.
        
        Args:
            test: Test model instance
            execution_id: Unique execution ID to group results
            user_id: ID of user executing the test
            
        Returns:
            TestResult model instance
        """
        start_time = datetime.utcnow()
        
        try:
            # Check if test is enabled
            if not test.enabled:
                result = TestResult(
                    test_id=test.id,
                    execution_id=execution_id,
                    status="skipped",
                    message="Test is disabled",
                    details={"reason": "Test is disabled"},
                    execution_time=0.0,
                    executed_at=datetime.utcnow(),
                    executed_by=user_id
                )
                self.db.add(result)
                self.db.commit()
                self.db.refresh(result)
                return result
            
            # Load data
            if not test.data_source_type or not test.data_source_config:
                raise ValueError("Test must have data_source_type and data_source_config")
            
            df = self.load_data(test.data_source_type, test.data_source_config)
            
            # Validate that we have data
            if df.empty:
                raise ValueError("Data source returned empty DataFrame")
            
            # Execute validation based on test type
            result_data = self.validator.validate(test.test_type, df, test.config)
            
            # Determine status
            if result_data.get("error"):
                status = "error"
                message = result_data.get("error")
            elif result_data.get("passed"):
                status = "passed"
                message = result_data.get("message", "Test passed")
            else:
                status = "failed"
                message = result_data.get("message", "Test failed")
            
            execution_time = (datetime.utcnow() - start_time).total_seconds()
            
            # Add summary metrics to details
            result_data["data_summary"] = {
                "row_count": len(df),
                "column_count": len(df.columns),
                "columns": df.columns.tolist()
            }
            
            # Create result
            result = TestResult(
                test_id=test.id,
                execution_id=execution_id,
                status=status,
                message=message,
                details=result_data,
                execution_time=execution_time,
                executed_at=datetime.utcnow(),
                executed_by=user_id
            )
            
            self.db.add(result)
            self.db.commit()
            self.db.refresh(result)
            
            return result
        
        except Exception as e:
            execution_time = (datetime.utcnow() - start_time).total_seconds()
            
            result = TestResult(
                test_id=test.id,
                execution_id=execution_id,
                status="error",
                message=f"Execution error: {str(e)}",
                details={"error": str(e), "error_type": type(e).__name__},
                execution_time=execution_time,
                executed_at=datetime.utcnow(),
                executed_by=user_id
            )
            
            self.db.add(result)
            self.db.commit()
            self.db.refresh(result)
            
            return result
    
    def execute_suite(self, suite_id: int, user_id: int, triggered_by: str = "manual") -> TestExecution:
        """
        Execute all enabled tests in a suite.
        
        Args:
            suite_id: ID of the test suite to execute
            user_id: ID of user executing the suite
            triggered_by: How execution was triggered (manual, schedule, api, webhook)
            
        Returns:
            TestExecution model instance
        """
        execution_id = str(uuid.uuid4())
        start_time = datetime.utcnow()
        
        # Get all enabled tests in suite
        tests = self.db.query(Test).filter(
            Test.suite_id == suite_id,
            Test.enabled == True
        ).all()
        
        if not tests:
            raise ValueError(f"No enabled tests found in suite {suite_id}")
        
        # Create execution record
        execution = TestExecution(
            execution_id=execution_id,
            suite_id=suite_id,
            status="running",
            total_tests=len(tests),
            started_at=start_time,
            triggered_by=triggered_by,
            triggered_by_user=user_id
        )
        self.db.add(execution)
        self.db.commit()
        
        # Execute tests
        passed = 0
        failed = 0
        error = 0
        skipped = 0
        
        for test in tests:
            result = self.execute_test(test, execution_id, user_id)
            
            if result.status == "passed":
                passed += 1
            elif result.status == "failed":
                failed += 1
            elif result.status == "error":
                error += 1
            elif result.status == "skipped":
                skipped += 1
        
        # Update execution record
        execution_time = (datetime.utcnow() - start_time).total_seconds()
        execution.status = "completed"
        execution.passed_tests = passed
        execution.failed_tests = failed
        execution.error_tests = error
        execution.completed_at = datetime.utcnow()
        execution.execution_time = execution_time
        
        self.db.commit()
        self.db.refresh(execution)
        
        return execution
    
    def execute_tests(self, test_ids: List[int], user_id: int, triggered_by: str = "manual") -> TestExecution:
        """
        Execute specific tests by ID.
        
        Args:
            test_ids: List of test IDs to execute
            user_id: ID of user executing the tests
            triggered_by: How execution was triggered
            
        Returns:
            TestExecution model instance
        """
        execution_id = str(uuid.uuid4())
        start_time = datetime.utcnow()
        
        # Get tests
        tests = self.db.query(Test).filter(
            Test.id.in_(test_ids),
            Test.enabled == True
        ).all()
        
        if not tests:
            raise ValueError(f"No enabled tests found with IDs: {test_ids}")
        
        # Create execution record (no suite_id for ad-hoc executions)
        execution = TestExecution(
            execution_id=execution_id,
            suite_id=None,
            status="running",
            total_tests=len(tests),
            started_at=start_time,
            triggered_by=triggered_by,
            triggered_by_user=user_id
        )
        self.db.add(execution)
        self.db.commit()
        
        # Execute tests
        passed = 0
        failed = 0
        error = 0
        skipped = 0
        
        for test in tests:
            result = self.execute_test(test, execution_id, user_id)
            
            if result.status == "passed":
                passed += 1
            elif result.status == "failed":
                failed += 1
            elif result.status == "error":
                error += 1
            elif result.status == "skipped":
                skipped += 1
        
        # Update execution record
        execution_time = (datetime.utcnow() - start_time).total_seconds()
        execution.status = "completed"
        execution.passed_tests = passed
        execution.failed_tests = failed
        execution.error_tests = error
        execution.completed_at = datetime.utcnow()
        execution.execution_time = execution_time
        
        self.db.commit()
        self.db.refresh(execution)
        
        return execution
