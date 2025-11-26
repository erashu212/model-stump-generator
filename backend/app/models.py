"""Database models"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Text, Enum, Boolean
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class ProblemStatus(str, enum.Enum):
    """Problem status enum"""
    GENERATING = "generating"
    VALIDATING = "validating"
    ACCEPTED = "accepted"  # Claude failed at least 1 test
    REJECTED = "rejected"  # Claude passed all tests
    FAILED = "failed"  # Generation or validation error


class TaskStatus(str, enum.Enum):
    """Task status enum"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class Problem(Base):
    """Problem model"""
    __tablename__ = "problems"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, index=True)
    subdomain = Column(String, nullable=False, index=True)  # code-generation or self-repair (alias for problem_type)
    status = Column(Enum(ProblemStatus), nullable=False, default=ProblemStatus.GENERATING)
    folder_path = Column(String, nullable=True)  # Nullable for rejected problems
    metadata_json = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Export tracking
    exported = Column(Boolean, nullable=False, default=False)  # Whether problem has been exported
    exported_at = Column(DateTime, nullable=True)  # When it was exported
    
    # Competitive generation fields
    generator_name = Column(String, nullable=True, index=True)  # e.g., "gemini-2.0-flash-exp"
    ranking_score = Column(Integer, nullable=True)  # Combined Borda + BT score
    ranking_details = Column(JSON, nullable=True)  # Full ranking information
    validation_results = Column(JSON, nullable=True)  # Multi-model validation results
    models_failed = Column(Integer, nullable=True)  # Number of models that failed
    models_total = Column(Integer, nullable=True)  # Total models tested
    
    # Relationships
    test_results = relationship("TestResult", back_populates="problem", cascade="all, delete-orphan")
    
    @property
    def problem_type(self):
        """Alias for subdomain for consistency"""
        return self.subdomain
    
    @problem_type.setter
    def problem_type(self, value):
        """Alias for subdomain for consistency"""
        self.subdomain = value


class TestResult(Base):
    """Test result model"""
    __tablename__ = "test_results"
    
    id = Column(Integer, primary_key=True, index=True)
    problem_id = Column(Integer, ForeignKey("problems.id"), nullable=False)
    model_name = Column(String, nullable=False)  # e.g., "claude-sonnet-4.5"
    passed_tests = Column(Integer, nullable=False, default=0)
    failed_tests = Column(Integer, nullable=False, default=0)
    total_tests = Column(Integer, nullable=False, default=0)
    error_details = Column(JSON, nullable=True)
    execution_output = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    problem = relationship("Problem", back_populates="test_results")


class GenerationTask(Base):
    """Generation task model"""
    __tablename__ = "generation_tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String, unique=True, nullable=False, index=True)
    status = Column(Enum(TaskStatus), nullable=False, default=TaskStatus.PENDING)
    problem_count = Column(Integer, nullable=False)
    completed_count = Column(Integer, nullable=False, default=0)
    failed_count = Column(Integer, nullable=False, default=0)
    code_gen_count = Column(Integer, nullable=False, default=0)
    self_repair_count = Column(Integer, nullable=False, default=0)
    
    # Progress tracking fields
    current_step = Column(String, nullable=True)  # e.g., "Generating problem statement..."
    progress_percentage = Column(Integer, nullable=False, default=0)  # 0-100
    activity_log = Column(JSON, nullable=True, default=list)  # List of log entries
    estimated_time_remaining = Column(Integer, nullable=True)  # Seconds
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

