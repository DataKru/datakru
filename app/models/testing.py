from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, JSON, Float
from sqlalchemy.orm import relationship
from app.database import Base
from datetime import datetime

class TestSuite(Base):
    """Collection of related tests"""
    __tablename__ = "test_suites"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    
    # Relationships
    user = relationship("User", back_populates="test_suites")
    tests = relationship("Test", back_populates="suite", cascade="all, delete-orphan")
    schedules = relationship("TestSchedule", back_populates="suite")

class Test(Base):
    """Individual test definition"""
    __tablename__ = "tests"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    test_type = Column(String(50), nullable=False)  # schema, freshness, row_count, etc.
    suite_id = Column(Integer, ForeignKey("test_suites.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Test configuration (stored as JSON)
    config = Column(JSON, nullable=False)  # Test-specific parameters
    
    # Data source configuration
    data_source_type = Column(String(50))  # file, database, api
    data_source_config = Column(JSON)  # Connection details, file path, etc.
    
    # Test execution settings
    severity = Column(String(20), default="error")  # error, warning, info
    enabled = Column(Boolean, default=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    suite = relationship("TestSuite", back_populates="tests")
    user = relationship("User", back_populates="tests")
    results = relationship("TestResult", back_populates="test", cascade="all, delete-orphan")

class TestResult(Base):
    """Test execution results"""
    __tablename__ = "test_results"
    
    id = Column(Integer, primary_key=True, index=True)
    test_id = Column(Integer, ForeignKey("tests.id"), nullable=False)
    execution_id = Column(String(100), index=True)  # Group results from same run
    
    # Result details
    status = Column(String(20), nullable=False)  # passed, failed, error, skipped
    message = Column(Text)
    details = Column(JSON)  # Detailed results (metrics, samples, etc.)
    
    # Execution metadata
    execution_time = Column(Float)  # Seconds
    executed_at = Column(DateTime, default=datetime.utcnow, index=True)
    executed_by = Column(Integer, ForeignKey("users.id"))
    
    # Relationships
    test = relationship("Test", back_populates="results")
    # Execution relationship - one-way to avoid FK issues with String execution_id
    execution = relationship("TestExecution", viewonly=True, primaryjoin="TestResult.execution_id == TestExecution.execution_id")

class TestExecution(Base):
    """Track test suite executions"""
    __tablename__ = "test_executions"
    
    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(String(100), unique=True, index=True)
    suite_id = Column(Integer, ForeignKey("test_suites.id"))
    
    # Execution metadata
    status = Column(String(20))  # running, completed, failed
    total_tests = Column(Integer, default=0)
    passed_tests = Column(Integer, default=0)
    failed_tests = Column(Integer, default=0)
    error_tests = Column(Integer, default=0)
    
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)
    execution_time = Column(Float)
    
    triggered_by = Column(String(50))  # manual, schedule, api, webhook
    triggered_by_user = Column(Integer, ForeignKey("users.id"))
    
    # Relationships
    suite = relationship("TestSuite")
    # Results relationship - one-way to avoid FK issues with String execution_id
    results = relationship("TestResult", viewonly=True, primaryjoin="TestExecution.execution_id == TestResult.execution_id")

class TestSchedule(Base):
    """Schedule test suite executions"""
    __tablename__ = "test_schedules"
    
    id = Column(Integer, primary_key=True, index=True)
    suite_id = Column(Integer, ForeignKey("test_suites.id"), nullable=False)
    name = Column(String(255), nullable=False)
    
    # Schedule configuration
    schedule_type = Column(String(20), nullable=False)  # cron, interval, once
    schedule_config = Column(JSON, nullable=False)  # Cron expression or interval
    
    # Schedule settings
    enabled = Column(Boolean, default=True)
    timezone = Column(String(50), default="UTC")
    next_run_at = Column(DateTime, index=True)
    last_run_at = Column(DateTime)
    
    # Notification settings
    notify_on_failure = Column(Boolean, default=True)
    notify_on_success = Column(Boolean, default=False)
    notification_channels = Column(JSON)  # email, webhook, slack
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    suite = relationship("TestSuite", back_populates="schedules")
