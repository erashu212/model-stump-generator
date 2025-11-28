"""Pydantic schemas for API requests and responses"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from app.models import ProblemStatus, TaskStatus


# Request schemas
class GenerateProblemsRequest(BaseModel):
    """Request to generate problems"""
    count: int = Field(..., ge=1, le=100, description="Number of problems to generate")
    code_gen_ratio: float = Field(0.5, ge=0.0, le=1.0, description="Ratio of code-generation problems (0.0 to 1.0)")


# Response schemas
class TestResultResponse(BaseModel):
    """Test result response"""
    id: int
    problem_id: int
    model_name: str
    passed_tests: int
    failed_tests: int
    total_tests: int
    error_details: Optional[Dict[str, Any]] = None
    execution_output: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class ProblemResponse(BaseModel):
    """Problem response"""
    id: int
    name: str
    subdomain: str
    status: ProblemStatus
    folder_path: str
    metadata_json: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    test_results: List[TestResultResponse] = []
    
    class Config:
        from_attributes = True


class ProblemListResponse(BaseModel):
    """Problem list response"""
    id: int
    name: str
    subdomain: str
    status: ProblemStatus
    created_at: datetime
    generator_name: Optional[str] = None
    claude_passed: Optional[int] = None
    claude_failed: Optional[int] = None
    exported: bool = False
    exported_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class GenerationTaskResponse(BaseModel):
    """Generation task response"""
    id: int
    task_id: str
    status: TaskStatus
    problem_count: int
    completed_count: int
    failed_count: int
    code_gen_count: int
    self_repair_count: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class GenerateProblemsResponse(BaseModel):
    """Response when starting problem generation"""
    task_id: str
    message: str
    problem_count: int
    code_gen_count: int
    self_repair_count: int


class PaginatedProblemsResponse(BaseModel):
    """Paginated problems response with metadata"""
    items: List[ProblemListResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_prev: bool


class VerifyResponseRequest(BaseModel):
    """Request to verify external code response"""
    code: str = Field(..., description="Code to verify against problem tests")

