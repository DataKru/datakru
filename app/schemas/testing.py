from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime

# ============================================================================
# Test Suite Schemas
# ============================================================================

class TestSuiteCreate(BaseModel):
    """Schema for creating a test suite"""
    name: str = Field(..., min_length=1, max_length=255, description="Test suite name")
    description: Optional[str] = Field(None, description="Test suite description")
    is_active: Optional[bool] = Field(True, description="Whether the suite is active")


class TestSuiteUpdate(BaseModel):
    """Schema for updating a test suite"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    is_active: Optional[bool] = None


class TestSuiteResponse(BaseModel):
    """Schema for test suite response"""
    id: int
    name: str
    description: Optional[str]
    user_id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    test_count: Optional[int] = Field(0, description="Number of tests in this suite")
    
    class Config:
        from_attributes = True


# ============================================================================
# Test Schemas
# ============================================================================

class TestCreate(BaseModel):
    """Schema for creating a test"""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    test_type: str = Field(..., description="Type of test: schema, freshness, row_count, duplicates, completeness, uniqueness, range, format")
    suite_id: int = Field(..., description="ID of the test suite this test belongs to")
    config: Dict[str, Any] = Field(..., description="Test-specific configuration parameters")
    data_source_type: str = Field(..., description="Type of data source: file, database, api")
    data_source_config: Dict[str, Any] = Field(..., description="Data source connection details")
    severity: str = Field("error", description="Test severity: error, warning, info")
    enabled: Optional[bool] = Field(True, description="Whether the test is enabled")


class TestUpdate(BaseModel):
    """Schema for updating a test"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    test_type: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    data_source_type: Optional[str] = None
    data_source_config: Optional[Dict[str, Any]] = None
    enabled: Optional[bool] = None
    severity: Optional[str] = None


class TestResponse(BaseModel):
    """Schema for test response"""
    id: int
    name: str
    description: Optional[str]
    test_type: str
    suite_id: int
    user_id: int
    config: Dict[str, Any]
    data_source_type: Optional[str]
    data_source_config: Optional[Dict[str, Any]]
    severity: str
    enabled: bool
    created_at: datetime
    updated_at: datetime
    last_result_status: Optional[str] = Field(None, description="Status of last execution: passed, failed, error")
    last_executed_at: Optional[datetime] = Field(None, description="When the test was last executed")
    
    class Config:
        from_attributes = True


# ============================================================================
# Test Result Schemas
# ============================================================================

class TestResultResponse(BaseModel):
    """Schema for test result response"""
    id: int
    test_id: int
    execution_id: str
    status: str = Field(..., description="Test status: passed, failed, error, skipped")
    message: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    execution_time: Optional[float] = Field(None, description="Execution time in seconds")
    executed_at: datetime
    executed_by: Optional[int] = None
    test_name: Optional[str] = Field(None, description="Name of the test (from relationship)")
    
    class Config:
        from_attributes = True


class TestResultSummary(BaseModel):
    """Summary of test results for a suite execution"""
    total_tests: int
    passed: int
    failed: int
    error: int
    skipped: int
    execution_time: Optional[float] = None
    results: List[TestResultResponse] = []


# ============================================================================
# Test Execution Schemas
# ============================================================================

class TestExecutionRequest(BaseModel):
    """Schema for requesting test execution"""
    suite_id: Optional[int] = Field(None, description="Execute all tests in this suite")
    test_ids: Optional[List[int]] = Field(None, description="Execute specific tests by ID")
    async_execution: bool = Field(False, description="Run tests asynchronously")


class TestExecutionResponse(BaseModel):
    """Schema for test execution response"""
    id: int
    execution_id: str
    suite_id: Optional[int]
    status: str = Field(..., description="Execution status: running, completed, failed")
    total_tests: int
    passed_tests: int
    failed_tests: int
    error_tests: int
    started_at: datetime
    completed_at: Optional[datetime] = None
    execution_time: Optional[float] = Field(None, description="Total execution time in seconds")
    triggered_by: Optional[str] = Field(None, description="How execution was triggered: manual, schedule, api, webhook")
    triggered_by_user: Optional[int] = None
    suite_name: Optional[str] = Field(None, description="Name of the test suite (from relationship)")
    
    class Config:
        from_attributes = True


# ============================================================================
# Test Schedule Schemas
# ============================================================================

class TestScheduleCreate(BaseModel):
    """Schema for creating a test schedule"""
    suite_id: int = Field(..., description="ID of the test suite to schedule")
    name: str = Field(..., min_length=1, max_length=255)
    schedule_type: str = Field(..., description="Schedule type: cron, interval, once")
    schedule_config: Dict[str, Any] = Field(..., description="Schedule configuration (cron expression or interval)")
    enabled: Optional[bool] = Field(True, description="Whether the schedule is enabled")
    timezone: Optional[str] = Field("UTC", description="Timezone for schedule")
    notify_on_failure: Optional[bool] = Field(True, description="Send notification on test failure")
    notify_on_success: Optional[bool] = Field(False, description="Send notification on test success")
    notification_channels: Optional[Dict[str, Any]] = Field(None, description="Notification channel configuration")


class TestScheduleUpdate(BaseModel):
    """Schema for updating a test schedule"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    schedule_type: Optional[str] = None
    schedule_config: Optional[Dict[str, Any]] = None
    enabled: Optional[bool] = None
    timezone: Optional[str] = None
    notify_on_failure: Optional[bool] = None
    notify_on_success: Optional[bool] = None
    notification_channels: Optional[Dict[str, Any]] = None


class TestScheduleResponse(BaseModel):
    """Schema for test schedule response"""
    id: int
    suite_id: int
    name: str
    schedule_type: str
    schedule_config: Dict[str, Any]
    enabled: bool
    timezone: str
    next_run_at: Optional[datetime] = None
    last_run_at: Optional[datetime] = None
    notify_on_failure: bool
    notify_on_success: bool
    notification_channels: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime
    suite_name: Optional[str] = Field(None, description="Name of the test suite (from relationship)")
    
    class Config:
        from_attributes = True


# ============================================================================
# Bulk Operations Schemas
# ============================================================================

class BulkTestCreate(BaseModel):
    """Schema for creating multiple tests at once"""
    suite_id: int
    tests: List[TestCreate] = Field(..., min_items=1, description="List of tests to create")


class TestSuiteWithTests(TestSuiteResponse):
    """Test suite with its tests included"""
    tests: List[TestResponse] = []


class TestExecutionWithResults(TestExecutionResponse):
    """Test execution with its results included"""
    results: List[TestResultResponse] = []
