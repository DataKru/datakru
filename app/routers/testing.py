"""
Testing Platform API Router

Provides endpoints for managing test suites, tests, executions, and results.
"""

from fastapi import APIRouter, HTTPException, Depends, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional
from datetime import datetime

from app.database import get_db
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User
from app.models.testing import TestSuite, Test, TestResult, TestExecution, TestSchedule
from app.schemas.testing import (
    TestSuiteCreate, TestSuiteUpdate, TestSuiteResponse,
    TestCreate, TestUpdate, TestResponse,
    TestExecutionRequest, TestExecutionResponse,
    TestResultResponse, TestResultSummary,
    TestScheduleCreate, TestScheduleUpdate, TestScheduleResponse,
    BulkTestCreate, TestSuiteWithTests, TestExecutionWithResults
)
from app.services.test_executor import TestExecutor

router = APIRouter()


# ============================================================================
# Test Suite Endpoints
# ============================================================================

@router.post("/suites", response_model=TestSuiteResponse, status_code=status.HTTP_201_CREATED)
async def create_test_suite(
    suite: TestSuiteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Create a new test suite"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    db_suite = TestSuite(
        name=suite.name,
        description=suite.description,
        user_id=current_user.id,
        is_active=suite.is_active if suite.is_active is not None else True
    )
    db.add(db_suite)
    db.commit()
    db.refresh(db_suite)
    
    # Get test count
    test_count = db.query(func.count(Test.id)).filter(Test.suite_id == db_suite.id).scalar()
    db_suite.test_count = test_count
    
    return db_suite


@router.get("/suites", response_model=List[TestSuiteResponse])
async def list_test_suites(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """List all test suites for current user"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    query = db.query(TestSuite).filter(TestSuite.user_id == current_user.id)
    
    if is_active is not None:
        query = query.filter(TestSuite.is_active == is_active)
    
    suites = query.order_by(desc(TestSuite.created_at)).offset(skip).limit(limit).all()
    
    # Add test counts
    for suite in suites:
        suite.test_count = db.query(func.count(Test.id)).filter(Test.suite_id == suite.id).scalar()
    
    return suites


@router.get("/suites/{suite_id}", response_model=TestSuiteWithTests)
async def get_test_suite(
    suite_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Get a test suite with its tests"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    suite = db.query(TestSuite).filter(
        TestSuite.id == suite_id,
        TestSuite.user_id == current_user.id
    ).first()
    
    if not suite:
        raise HTTPException(status_code=404, detail="Test suite not found")
    
    # Get tests
    tests = db.query(Test).filter(Test.suite_id == suite_id).all()
    suite.tests = tests
    suite.test_count = len(tests)
    
    return suite


@router.put("/suites/{suite_id}", response_model=TestSuiteResponse)
async def update_test_suite(
    suite_id: int,
    suite_update: TestSuiteUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Update a test suite"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    suite = db.query(TestSuite).filter(
        TestSuite.id == suite_id,
        TestSuite.user_id == current_user.id
    ).first()
    
    if not suite:
        raise HTTPException(status_code=404, detail="Test suite not found")
    
    # Update fields
    if suite_update.name is not None:
        suite.name = suite_update.name
    if suite_update.description is not None:
        suite.description = suite_update.description
    if suite_update.is_active is not None:
        suite.is_active = suite_update.is_active
    
    suite.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(suite)
    
    suite.test_count = db.query(func.count(Test.id)).filter(Test.suite_id == suite.id).scalar()
    
    return suite


@router.delete("/suites/{suite_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_test_suite(
    suite_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Delete a test suite (cascades to tests)"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    suite = db.query(TestSuite).filter(
        TestSuite.id == suite_id,
        TestSuite.user_id == current_user.id
    ).first()
    
    if not suite:
        raise HTTPException(status_code=404, detail="Test suite not found")
    
    db.delete(suite)
    db.commit()
    
    return None


# ============================================================================
# Test Endpoints
# ============================================================================

@router.post("/tests", response_model=TestResponse, status_code=status.HTTP_201_CREATED)
async def create_test(
    test: TestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Create a new test"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    # Verify suite belongs to user
    suite = db.query(TestSuite).filter(
        TestSuite.id == test.suite_id,
        TestSuite.user_id == current_user.id
    ).first()
    
    if not suite:
        raise HTTPException(status_code=404, detail="Test suite not found")
    
    db_test = Test(
        name=test.name,
        description=test.description,
        test_type=test.test_type,
        suite_id=test.suite_id,
        user_id=current_user.id,
        config=test.config,
        data_source_type=test.data_source_type,
        data_source_config=test.data_source_config,
        severity=test.severity,
        enabled=test.enabled if test.enabled is not None else True
    )
    db.add(db_test)
    db.commit()
    db.refresh(db_test)
    
    return db_test


@router.post("/tests/bulk", response_model=List[TestResponse], status_code=status.HTTP_201_CREATED)
async def create_tests_bulk(
    bulk_create: BulkTestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Create multiple tests at once"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    # Verify suite belongs to user
    suite = db.query(TestSuite).filter(
        TestSuite.id == bulk_create.suite_id,
        TestSuite.user_id == current_user.id
    ).first()
    
    if not suite:
        raise HTTPException(status_code=404, detail="Test suite not found")
    
    created_tests = []
    for test_data in bulk_create.tests:
        db_test = Test(
            name=test_data.name,
            description=test_data.description,
            test_type=test_data.test_type,
            suite_id=bulk_create.suite_id,
            user_id=current_user.id,
            config=test_data.config,
            data_source_type=test_data.data_source_type,
            data_source_config=test_data.data_source_config,
            severity=test_data.severity,
            enabled=test_data.enabled if test_data.enabled is not None else True
        )
        db.add(db_test)
        created_tests.append(db_test)
    
    db.commit()
    
    for test in created_tests:
        db.refresh(test)
    
    return created_tests


@router.get("/tests", response_model=List[TestResponse])
async def list_tests(
    suite_id: Optional[int] = Query(None),
    test_type: Optional[str] = None,
    enabled: Optional[bool] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """List tests for current user"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    query = db.query(Test).filter(Test.user_id == current_user.id)
    
    if suite_id is not None:
        query = query.filter(Test.suite_id == suite_id)
    if test_type is not None:
        query = query.filter(Test.test_type == test_type)
    if enabled is not None:
        query = query.filter(Test.enabled == enabled)
    
    tests = query.order_by(desc(Test.created_at)).offset(skip).limit(limit).all()
    
    # Add last result info
    for test in tests:
        last_result = db.query(TestResult).filter(
            TestResult.test_id == test.id
        ).order_by(desc(TestResult.executed_at)).first()
        
        if last_result:
            test.last_result_status = last_result.status
            test.last_executed_at = last_result.executed_at
        else:
            test.last_result_status = None
            test.last_executed_at = None
    
    return tests


@router.get("/tests/{test_id}", response_model=TestResponse)
async def get_test(
    test_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Get a test by ID"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    test = db.query(Test).filter(
        Test.id == test_id,
        Test.user_id == current_user.id
    ).first()
    
    if not test:
        raise HTTPException(status_code=404, detail="Test not found")
    
    # Add last result info
    last_result = db.query(TestResult).filter(
        TestResult.test_id == test.id
    ).order_by(desc(TestResult.executed_at)).first()
    
    if last_result:
        test.last_result_status = last_result.status
        test.last_executed_at = last_result.executed_at
    else:
        test.last_result_status = None
        test.last_executed_at = None
    
    return test


@router.put("/tests/{test_id}", response_model=TestResponse)
async def update_test(
    test_id: int,
    test_update: TestUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Update a test"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    test = db.query(Test).filter(
        Test.id == test_id,
        Test.user_id == current_user.id
    ).first()
    
    if not test:
        raise HTTPException(status_code=404, detail="Test not found")
    
    # Update fields
    if test_update.name is not None:
        test.name = test_update.name
    if test_update.description is not None:
        test.description = test_update.description
    if test_update.test_type is not None:
        test.test_type = test_update.test_type
    if test_update.config is not None:
        test.config = test_update.config
    if test_update.data_source_type is not None:
        test.data_source_type = test_update.data_source_type
    if test_update.data_source_config is not None:
        test.data_source_config = test_update.data_source_config
    if test_update.enabled is not None:
        test.enabled = test_update.enabled
    if test_update.severity is not None:
        test.severity = test_update.severity
    
    test.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(test)
    
    return test


@router.delete("/tests/{test_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_test(
    test_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Delete a test"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    test = db.query(Test).filter(
        Test.id == test_id,
        Test.user_id == current_user.id
    ).first()
    
    if not test:
        raise HTTPException(status_code=404, detail="Test not found")
    
    db.delete(test)
    db.commit()
    
    return None


# ============================================================================
# Test Execution Endpoints
# ============================================================================

@router.post("/execute", response_model=TestExecutionResponse)
async def execute_tests(
    execution: TestExecutionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Execute tests (suite or specific tests)"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    executor = TestExecutor(db)
    
    try:
        if execution.suite_id:
            # Execute entire suite
            result = executor.execute_suite(execution.suite_id, current_user.id, "manual")
        elif execution.test_ids:
            # Execute specific tests
            result = executor.execute_tests(execution.test_ids, current_user.id, "manual")
        else:
            raise HTTPException(
                status_code=400,
                detail="Either suite_id or test_ids must be provided"
            )
        
        # Add suite name if available
        if result.suite_id:
            suite = db.query(TestSuite).filter(TestSuite.id == result.suite_id).first()
            if suite:
                result.suite_name = suite.name
        
        return result
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Execution error: {str(e)}")


@router.get("/executions", response_model=List[TestExecutionResponse])
async def list_executions(
    suite_id: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """List test executions"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    query = db.query(TestExecution).filter(
        TestExecution.triggered_by_user == current_user.id
    )
    
    if suite_id is not None:
        query = query.filter(TestExecution.suite_id == suite_id)
    
    executions = query.order_by(desc(TestExecution.started_at)).offset(skip).limit(limit).all()
    
    # Add suite names
    for execution in executions:
        if execution.suite_id:
            suite = db.query(TestSuite).filter(TestSuite.id == execution.suite_id).first()
            if suite:
                execution.suite_name = suite.name
    
    return executions


@router.get("/executions/{execution_id}", response_model=TestExecutionWithResults)
async def get_execution(
    execution_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Get execution details with results"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    execution = db.query(TestExecution).filter(
        TestExecution.execution_id == execution_id,
        TestExecution.triggered_by_user == current_user.id
    ).first()
    
    if not execution:
        raise HTTPException(status_code=404, detail="Execution not found")
    
    # Get results
    results = db.query(TestResult).filter(
        TestResult.execution_id == execution_id
    ).order_by(TestResult.executed_at).all()
    
    execution.results = results
    
    # Add suite name
    if execution.suite_id:
        suite = db.query(TestSuite).filter(TestSuite.id == execution.suite_id).first()
        if suite:
            execution.suite_name = suite.name
    
    return execution


# ============================================================================
# Test Results Endpoints
# ============================================================================

@router.get("/results", response_model=List[TestResultResponse])
async def list_results(
    test_id: Optional[int] = Query(None),
    execution_id: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """List test results"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    # Build query - only show results for user's tests
    query = db.query(TestResult).join(Test).filter(Test.user_id == current_user.id)
    
    if test_id is not None:
        query = query.filter(TestResult.test_id == test_id)
    if execution_id is not None:
        query = query.filter(TestResult.execution_id == execution_id)
    if status_filter is not None:
        query = query.filter(TestResult.status == status_filter)
    
    results = query.order_by(desc(TestResult.executed_at)).offset(skip).limit(limit).all()
    
    # Add test names
    for result in results:
        test = db.query(Test).filter(Test.id == result.test_id).first()
        if test:
            result.test_name = test.name
    
    return results


@router.get("/results/{result_id}", response_model=TestResultResponse)
async def get_result(
    result_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Get a test result by ID"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    result = db.query(TestResult).join(Test).filter(
        TestResult.id == result_id,
        Test.user_id == current_user.id
    ).first()
    
    if not result:
        raise HTTPException(status_code=404, detail="Test result not found")
    
    # Add test name
    test = db.query(Test).filter(Test.id == result.test_id).first()
    if test:
        result.test_name = test.name
    
    return result


@router.get("/suites/{suite_id}/summary", response_model=TestResultSummary)
async def get_suite_summary(
    suite_id: int,
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Get summary of latest test results for a suite"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    # Verify suite belongs to user
    suite = db.query(TestSuite).filter(
        TestSuite.id == suite_id,
        TestSuite.user_id == current_user.id
    ).first()
    
    if not suite:
        raise HTTPException(status_code=404, detail="Test suite not found")
    
    # Get latest execution
    latest_execution = db.query(TestExecution).filter(
        TestExecution.suite_id == suite_id
    ).order_by(desc(TestExecution.started_at)).first()
    
    if not latest_execution:
        return TestResultSummary(
            total_tests=0,
            passed=0,
            failed=0,
            error=0,
            skipped=0,
            results=[]
        )
    
    # Get results
    results = db.query(TestResult).filter(
        TestResult.execution_id == latest_execution.execution_id
    ).order_by(desc(TestResult.executed_at)).limit(limit).all()
    
    # Count by status
    passed = sum(1 for r in results if r.status == "passed")
    failed = sum(1 for r in results if r.status == "failed")
    error = sum(1 for r in results if r.status == "error")
    skipped = sum(1 for r in results if r.status == "skipped")
    
    # Add test names
    for result in results:
        test = db.query(Test).filter(Test.id == result.test_id).first()
        if test:
            result.test_name = test.name
    
    return TestResultSummary(
        total_tests=len(results),
        passed=passed,
        failed=failed,
        error=error,
        skipped=skipped,
        execution_time=latest_execution.execution_time,
        results=results
    )


# ============================================================================
# Test Schedule Endpoints (Basic - Full implementation in future)
# ============================================================================

@router.post("/schedules", response_model=TestScheduleResponse, status_code=status.HTTP_201_CREATED)
async def create_schedule(
    schedule: TestScheduleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Create a test schedule (scheduling logic to be implemented)"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    # Verify suite belongs to user
    suite = db.query(TestSuite).filter(
        TestSuite.id == schedule.suite_id,
        TestSuite.user_id == current_user.id
    ).first()
    
    if not suite:
        raise HTTPException(status_code=404, detail="Test suite not found")
    
    db_schedule = TestSchedule(
        suite_id=schedule.suite_id,
        name=schedule.name,
        schedule_type=schedule.schedule_type,
        schedule_config=schedule.schedule_config,
        enabled=schedule.enabled if schedule.enabled is not None else True,
        timezone=schedule.timezone or "UTC",
        notify_on_failure=schedule.notify_on_failure if schedule.notify_on_failure is not None else True,
        notify_on_success=schedule.notify_on_success if schedule.notify_on_success is not None else False,
        notification_channels=schedule.notification_channels
    )
    db.add(db_schedule)
    db.commit()
    db.refresh(db_schedule)
    
    # Add suite name
    db_schedule.suite_name = suite.name
    
    return db_schedule


@router.get("/schedules", response_model=List[TestScheduleResponse])
async def list_schedules(
    suite_id: Optional[int] = Query(None),
    enabled: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """List test schedules"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    # Get user's suites
    suite_ids = db.query(TestSuite.id).filter(TestSuite.user_id == current_user.id).subquery()
    
    query = db.query(TestSchedule).filter(TestSchedule.suite_id.in_(suite_ids))
    
    if suite_id is not None:
        query = query.filter(TestSchedule.suite_id == suite_id)
    if enabled is not None:
        query = query.filter(TestSchedule.enabled == enabled)
    
    schedules = query.order_by(desc(TestSchedule.created_at)).all()
    
    # Add suite names
    for schedule in schedules:
        suite = db.query(TestSuite).filter(TestSuite.id == schedule.suite_id).first()
        if suite:
            schedule.suite_name = suite.name
    
    return schedules
