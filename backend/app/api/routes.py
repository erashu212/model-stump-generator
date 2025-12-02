"""API routes"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pathlib import Path
from datetime import datetime
import zipfile
import tempfile
import shutil
import json
import asyncio

from app.database import get_db
from app.models import Problem, GenerationTask, TestResult, ProblemStatus, TaskStatus
from app.schemas import (
    GenerateProblemsRequest,
    GenerateProblemsResponse,
    GenerationTaskResponse,
    ProblemResponse,
    ProblemListResponse,
    PaginatedProblemsResponse,
)
from app.tasks.worker_tasks import generate_problems_batch
from app.tasks.competitive_tasks import generate_competitive_problem_task
from app.services.problem_service import problem_service

router = APIRouter()

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, task_id: str):
        await websocket.accept()
        if task_id not in self.active_connections:
            self.active_connections[task_id] = []
        self.active_connections[task_id].append(websocket)

    def disconnect(self, websocket: WebSocket, task_id: str):
        if task_id in self.active_connections:
            self.active_connections[task_id].remove(websocket)
            if not self.active_connections[task_id]:
                del self.active_connections[task_id]

    async def send_update(self, task_id: str, message: dict):
        if task_id in self.active_connections:
            for connection in self.active_connections[task_id]:
                try:
                    await connection.send_json(message)
                except:
                    pass

manager = ConnectionManager()


@router.post("/generate", response_model=GenerateProblemsResponse)
async def generate_problems(
    request: GenerateProblemsRequest,
    db: Session = Depends(get_db)
):
    """
    Start generating problems
    """
    # Calculate problem distribution
    code_gen_count = int(request.count * request.code_gen_ratio)
    self_repair_count = request.count - code_gen_count
    
    # Start async task
    result = generate_problems_batch.apply_async(
        args=[request.count, request.code_gen_ratio]
    )
    
    return GenerateProblemsResponse(
        task_id=result.id,
        message=f"Started generating {request.count} problems",
        problem_count=request.count,
        code_gen_count=code_gen_count,
        self_repair_count=self_repair_count
    )


@router.get("/tasks/{task_id}", response_model=GenerationTaskResponse)
async def get_task_status(
    task_id: str,
    db: Session = Depends(get_db)
):
    """
    Get status of a generation task
    """
    task = db.query(GenerationTask).filter(GenerationTask.task_id == task_id).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return task


@router.get("/problems", response_model=PaginatedProblemsResponse)
async def list_problems(
    # Filters
    subdomain: Optional[str] = Query(None, description="Filter by subdomain"),
    status: Optional[str] = Query(None, description="Filter by status (accepted, rejected, failed, validating)"),
    exported: Optional[str] = Query(None, description="Filter by export status (true, false)"),
    generator: Optional[str] = Query(None, description="Filter by generator (gemini, claude)"),
    search: Optional[str] = Query(None, description="Search by problem name"),
    
    # Pagination
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    
    # Sorting
    sort_by: str = Query("created_at", description="Sort field (created_at, name, status)"),
    sort_order: str = Query("desc", description="Sort order (asc, desc)"),
    
    db: Session = Depends(get_db)
):
    """
    List all problems with pagination, sorting, and filters
    """
    query = db.query(Problem)
    
    # Apply filters
    if subdomain:
        query = query.filter(Problem.subdomain == subdomain)
    
    if status:
        try:
            status_enum = ProblemStatus(status)
            query = query.filter(Problem.status == status_enum)
        except ValueError:
            pass  # Invalid status, ignore filter
    
    if exported is not None:
        if exported.lower() == 'true':
            query = query.filter(Problem.exported == True)
        elif exported.lower() == 'false':
            query = query.filter((Problem.exported == False) | (Problem.exported == None))
    
    if generator:
        query = query.filter(Problem.generator_name == generator)
    
    if search:
        query = query.filter(Problem.name.ilike(f"%{search}%"))
    
    # Get total count before pagination
    total = query.count()
    
    # Apply sorting
    if sort_by == "name":
        order_col = Problem.name
    elif sort_by == "status":
        order_col = Problem.status
    else:
        order_col = Problem.created_at
    
    if sort_order.lower() == "asc":
        query = query.order_by(order_col.asc())
    else:
        query = query.order_by(order_col.desc())
    
    # Apply pagination
    offset = (page - 1) * page_size
    problems = query.offset(offset).limit(page_size).all()
    
    # Calculate pagination metadata
    total_pages = (total + page_size - 1) // page_size  # Ceiling division
    has_next = page < total_pages
    has_prev = page > 1
    
    # Build response with Claude test results
    items = []
    for problem in problems:
        claude_result = db.query(TestResult).filter(
            TestResult.problem_id == problem.id,
            TestResult.model_name == "claude-sonnet-4.5"
        ).first()
        
        items.append(ProblemListResponse(
            id=problem.id,
            name=problem.name,
            subdomain=problem.subdomain,
            status=problem.status,
            created_at=problem.created_at,
            generator_name=problem.generator_name,
            claude_passed=claude_result.passed_tests if claude_result else None,
            claude_failed=claude_result.failed_tests if claude_result else None,
            exported=problem.exported if problem.exported else False,
            exported_at=problem.exported_at
        ))
    
    return PaginatedProblemsResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        has_next=has_next,
        has_prev=has_prev
    )


@router.get("/problems/{problem_id}", response_model=ProblemResponse)
async def get_problem(
    problem_id: int,
    db: Session = Depends(get_db)
):
    """
    Get detailed information about a problem
    """
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    
    return problem


@router.get("/problems/{problem_id}/files/{file_path:path}")
async def download_problem_file(
    problem_id: int,
    file_path: str,
    db: Session = Depends(get_db)
):
    """
    Download a specific file from a problem
    """
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    
    full_path = Path(problem.folder_path) / file_path
    
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    if not full_path.is_file():
        raise HTTPException(status_code=400, detail="Path is not a file")
    
    return FileResponse(
        path=str(full_path),
        filename=full_path.name,
        media_type="text/plain"
    )


@router.get("/problems/{problem_id}/files")
async def list_problem_files(
    problem_id: int,
    db: Session = Depends(get_db)
):
    """
    List all files in a problem folder
    """
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    
    files = problem_service.get_problem_files(problem.folder_path)
    
    return {"files": files}


@router.get("/stats")
async def get_stats(db: Session = Depends(get_db)):
    """
    Get overall statistics
    """
    total_problems = db.query(Problem).count()
    accepted_problems = db.query(Problem).filter(Problem.status == ProblemStatus.ACCEPTED).count()
    rejected_problems = db.query(Problem).filter(Problem.status == ProblemStatus.REJECTED).count()
    failed_problems = db.query(Problem).filter(Problem.status == ProblemStatus.FAILED).count()
    
    code_gen_problems = db.query(Problem).filter(Problem.subdomain == "code-generation").count()
    self_repair_problems = db.query(Problem).filter(Problem.subdomain == "self-repair").count()
    
    return {
        "total_problems": total_problems,
        "accepted_problems": accepted_problems,
        "rejected_problems": rejected_problems,
        "failed_problems": failed_problems,
        "code_generation_problems": code_gen_problems,
        "self_repair_problems": self_repair_problems,
        "acceptance_rate": accepted_problems / total_problems if total_problems > 0 else 0
    }


@router.get("/problems/{problem_id}/export")
async def export_problem(
    problem_id: int,
    db: Session = Depends(get_db)
):
    """
    Export all problem files as a zip archive
    
    Filename format: {YYYY-MM-DD}-ashutosh-{problem_name}.zip
    Example: 2025-11-26-ashutosh-quantum-state-collapse.zip
    
    Also marks the problem as exported.
    """
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    
    folder_path = Path(problem.folder_path)
    if not folder_path.exists():
        raise HTTPException(status_code=404, detail="Problem folder not found")
    
    # Mark as exported
    from datetime import datetime
    problem.exported = True
    problem.exported_at = datetime.utcnow()
    db.commit()
    
    # Generate filename: {YYYY-MM-DD}-ashutosh-{problem_name}
    date_str = problem.created_at.strftime("%Y-%m-%d")
    export_name = f"{date_str}-ashutosh-{problem.name}"
    
    # Create a temporary zip file
    temp_dir = tempfile.mkdtemp()
    zip_path = Path(temp_dir) / f"{export_name}.zip"
    
    try:
        # Create zip with folder structure: {export_name}/files...
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Add all files from the problem folder
            for file_path in folder_path.rglob('*'):
                if file_path.is_file():
                    # Get relative path from problem folder, put inside named folder
                    arcname = Path(export_name) / file_path.relative_to(folder_path)
                    zipf.write(file_path, arcname)
        
        return FileResponse(
            path=str(zip_path),
            filename=f"{export_name}.zip",
            media_type="application/zip",
            background=lambda: shutil.rmtree(temp_dir, ignore_errors=True)
        )
    except Exception as e:
        # Clean up on error
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Failed to create zip file: {str(e)}")


@router.patch("/problems/{problem_id}/exported")
async def toggle_exported(
    problem_id: int,
    exported: bool = Query(..., description="Set exported status"),
    db: Session = Depends(get_db)
):
    """
    Toggle the exported status of a problem.
    """
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    
    from datetime import datetime
    problem.exported = exported
    problem.exported_at = datetime.utcnow() if exported else None
    db.commit()
    
    return {"success": True, "exported": problem.exported}


@router.post("/generate-competitive", response_model=dict)
async def generate_competitive_problem(
    problem_type: str = Query(..., description="Problem type: code-generation or self-repair"),
    count_per_model: int = Query(1, ge=1, le=5, description="Problems to generate per model"),
    db: Session = Depends(get_db)
):
    """
    Generate a problem competitively using multiple AI models.
    
    Pipeline:
    1. Generate problems in parallel (Gemini + Claude Opus)
    2. Rank using Borda Count + Bradley-Terry
    3. Validate winner against multiple models
    
    Args:
        problem_type: Type of problem (code-generation or self-repair)
        count_per_model: Number of problems per model (1-5)
    
    Returns:
        Task information including task_id for status polling
    """
    # Validate problem type
    if problem_type not in ["code-generation", "self-repair"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid problem_type. Must be 'code-generation' or 'self-repair'"
        )
    
    # Start competitive generation task
    result = generate_competitive_problem_task.apply_async(
        args=[problem_type, count_per_model]
    )
    
    return {
        "task_id": result.id,
        "status": "PENDING",
        "message": f"Competitive generation started for {problem_type}",
        "problem_type": problem_type,
        "count_per_model": count_per_model,
    }


@router.get("/competitive-status/{task_id}", response_model=dict)
async def get_competitive_task_status(task_id: str):
    """
    Get status of a competitive generation task.
    
    Returns detailed progress information including:
    - Current stage (generation, ranking, validation)
    - Progress percentage
    - Intermediate results
    
    Args:
        task_id: Celery task ID
    
    Returns:
        Task status and progress information
    """
    from celery.result import AsyncResult
    
    result = AsyncResult(task_id)
    
    if result.state == "PENDING":
        return {
            "task_id": task_id,
            "state": "PENDING",
            "status": "Task is waiting to start",
            "progress": 0,
        }
    
    elif result.state == "FAILURE":
        return {
            "task_id": task_id,
            "state": "FAILURE",
            "status": "Task failed",
            "error": str(result.info),
            "progress": 0,
        }
    
    elif result.state == "SUCCESS":
        return {
            "task_id": task_id,
            "state": "SUCCESS",
            "status": "Task completed",
            "result": result.result,
            "progress": 100,
        }
    
    else:
        # Task is in progress - return meta information
        meta = result.info or {}
        return {
            "task_id": task_id,
            "state": result.state,
            "status": meta.get("message", "Processing..."),
            "progress": meta.get("progress", 0),
            "stage": meta.get("stage"),
            "stage_number": meta.get("stage_number"),
            **{k: v for k, v in meta.items() if k not in ["message", "progress", "stage", "stage_number"]},
        }


@router.get("/competitive-problems", response_model=List[dict])
async def list_competitive_problems(
    status: Optional[str] = Query(None, description="Filter by status"),
    generator: Optional[str] = Query(None, description="Filter by generator"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """
    List competitive problems with filtering and pagination.
    
    Args:
        status: Filter by status (accepted, rejected, etc.)
        generator: Filter by generator name
        limit: Maximum number of results
        offset: Pagination offset
    
    Returns:
        List of competitive problems with details
    """
    query = db.query(Problem).filter(Problem.generator_name.isnot(None))
    
    if status:
        try:
            status_enum = ProblemStatus(status)
            query = query.filter(Problem.status == status_enum)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}")
    
    if generator:
        query = query.filter(Problem.generator_name.contains(generator))
    
    query = query.order_by(Problem.created_at.desc())
    problems = query.offset(offset).limit(limit).all()
    
    return [
        {
            "id": p.id,
            "name": p.name,
            "problem_type": p.subdomain,
            "status": p.status.value,
            "generator_name": p.generator_name,
            "ranking_score": p.ranking_score,
            "models_failed": p.models_failed,
            "models_total": p.models_total,
            "created_at": p.created_at.isoformat(),
            "folder_path": p.folder_path,
        }
        for p in problems
    ]


@router.get("/competitive-problems/{problem_id}", response_model=dict)
async def get_competitive_problem_details(
    problem_id: int,
    db: Session = Depends(get_db)
):
    """
    Get detailed information about a competitive problem.
    
    Includes:
    - Problem metadata
    - Ranking details (Borda, Bradley-Terry scores)
    - Validation results from all models
    - Test results
    
    Args:
        problem_id: Problem ID
    
    Returns:
        Complete problem details
    """
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    
    if not problem.generator_name:
        raise HTTPException(
            status_code=400,
            detail="This is not a competitive problem"
        )
    
    # Get test results
    test_results = db.query(TestResult).filter(
        TestResult.problem_id == problem_id
    ).all()
    
    return {
        "id": problem.id,
        "name": problem.name,
        "problem_type": problem.subdomain,
        "status": problem.status.value,
        "generator_name": problem.generator_name,
        "ranking_score": problem.ranking_score,
        "ranking_details": problem.ranking_details,
        "validation_results": problem.validation_results,
        "models_failed": problem.models_failed,
        "models_total": problem.models_total,
        "folder_path": problem.folder_path,
        "metadata": problem.metadata_json,
        "error_message": problem.error_message,
        "created_at": problem.created_at.isoformat(),
        "test_results": [
            {
                "id": tr.id,
                "model_name": tr.model_name,
                "passed_tests": tr.passed_tests,
                "failed_tests": tr.failed_tests,
                "total_tests": tr.total_tests,
                "execution_output": tr.execution_output,
                "error_details": tr.error_details,
                "created_at": tr.created_at.isoformat(),
            }
            for tr in test_results
        ],
    }


@router.post("/problems/{problem_id}/retry")
async def retry_problem_validation(problem_id: int, db: Session = Depends(get_db)):
    """
    Retry validation for an existing problem (re-test golden solution and validator model).
    If folder_path exists, re-runs tests only. Otherwise, regenerates the problem.
    """
    # Get the problem
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    
    # Check if problem has files to retry with
    if not problem.folder_path:
        raise HTTPException(
            status_code=400, 
            detail="Problem has no folder path. Cannot retry validation without files. Please regenerate instead."
        )
    
    # Create a new task for retry
    from app.tasks.worker_tasks import generate_and_validate_problem
    
    # Trigger retry with existing folder path and problem_id
    # Note: We'll use the actual Celery task ID, not a custom one
    task = generate_and_validate_problem.apply_async(
        kwargs={
            "subdomain": problem.subdomain,
            "task_id": None,  # Will be set to actual task ID in worker
            "index": 0,
            "generator_name": problem.generator_name or "gemini",
            "retry_folder_path": problem.folder_path,
            "retry_problem_id": problem.id
        }
    )
    
    # Create task record with actual Celery task ID
    task_record = GenerationTask(
        task_id=task.id,  # Use actual Celery task ID
        status=TaskStatus.IN_PROGRESS,
        problem_count=1,
        completed_count=0,
        failed_count=0,
        code_gen_count=1 if problem.subdomain == "code-generation" else 0,
        self_repair_count=0 if problem.subdomain == "code-generation" else 1,
        progress_percentage=0,
        current_step="🔄 Retrying validation...",
        activity_log=[{
            "timestamp": datetime.utcnow().isoformat(),
            "message": f"Retrying validation for problem: {problem.name}"
        }]
    )
    db.add(task_record)
    db.commit()
    
    return {
        "task_id": task.id,
        "message": f"Retry started for problem: {problem.name}",
        "problem_id": problem_id
    }


@router.post("/problems/{problem_id}/verify")
async def verify_response(
    problem_id: int,
    code: str = None,
    db: Session = Depends(get_db)
):
    """
    Verify an external model response against a problem's test cases.
    
    Use this to test Claude's response from the GitHub pipeline against
    the problem's tests to confirm it truly fails.
    
    Args:
        problem_id: The problem to test against
        code: The code to test (e.g., Claude's response from pipeline)
    
    Returns:
        Test results showing passed/failed tests
    """
    from app.services.test_runner import test_runner
    
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    
    if not problem.folder_path:
        raise HTTPException(status_code=400, detail="Problem has no folder path")
    
    if not code:
        raise HTTPException(status_code=400, detail="No code provided to verify")
    
    # Run tests with the provided code
    passed, failed, total, output, error_details = test_runner.run_with_custom_code(
        problem.folder_path, code
    )
    
    # Check for superficial failures (import errors, syntax errors, timeouts, etc.)
    is_superficial, superficial_reason = test_runner.is_superficial_failure(output, error_details)
    
    # Extract individual test results
    test_results = test_runner.extract_all_test_results(output)
    
    # Determine success - only count genuine logic failures, not superficial ones
    if is_superficial:
        success = False
        message = f"⚠️ SUPERFICIAL FAILURE - {superficial_reason}. This doesn't count as stumping the model."
    elif failed > 0:
        success = True
        message = f"✅ Claude FAILED {failed}/{total} tests - Problem is valid!"
    else:
        success = False
        message = f"❌ Claude PASSED all tests - Problem too easy!"
    
    return {
        "problem_id": problem_id,
        "problem_name": problem.name,
        "passed": passed,
        "failed": failed,
        "total": total,
        "success": success,
        "is_superficial_failure": is_superficial,
        "superficial_reason": superficial_reason if is_superficial else None,
        "message": message,
        "test_results": test_results,
        "output": output,
        "error_details": error_details
    }


@router.get("/problems/{problem_id}/failure-explanation")
async def get_failure_explanation(
    problem_id: int,
    db: Session = Depends(get_db)
):
    """
    Get the failure explanation file for an accepted problem.
    
    This file explains WHY Claude failed the tests - the specific logic
    errors or algorithmic mistakes in Claude's approach.
    
    Only available for problems with status 'accepted'.
    
    Args:
        problem_id: The problem ID
    
    Returns:
        The failure explanation file content or download
    """
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    
    if problem.status != ProblemStatus.ACCEPTED:
        raise HTTPException(
            status_code=400, 
            detail=f"Failure explanation only available for accepted problems. Current status: {problem.status.value}"
        )
    
    if not problem.folder_path:
        raise HTTPException(status_code=400, detail="Problem has no folder path")
    
    explanation_path = Path(problem.folder_path) / "code_generation_fail_explanation.txt"
    
    if not explanation_path.exists():
        raise HTTPException(
            status_code=404, 
            detail="Failure explanation file not found. It may not have been generated yet."
        )
    
    return FileResponse(
        path=str(explanation_path),
        filename="code_generation_fail_explanation.txt",
        media_type="text/plain"
    )


@router.post("/problems/{problem_id}/generate-failure-explanation")
async def generate_failure_explanation(
    problem_id: int,
    claude_code: str = None,
    db: Session = Depends(get_db)
):
    """
    Generate a failure explanation for an accepted problem.
    
    Analyzes Claude's code to explain WHY it failed the tests.
    
    Args:
        problem_id: The problem ID
        claude_code: Claude's code that failed (optional - uses stored result if not provided)
    
    Returns:
        The generated failure explanation
    """
    from app.services.test_runner import test_runner
    
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    
    if problem.status != ProblemStatus.ACCEPTED:
        raise HTTPException(
            status_code=400, 
            detail=f"Failure explanation only for accepted problems. Status: {problem.status.value}"
        )
    
    if not problem.folder_path:
        raise HTTPException(status_code=400, detail="Problem has no folder path")
    
    folder_path = Path(problem.folder_path)
    
    # Get test result for Claude
    claude_result = db.query(TestResult).filter(
        TestResult.problem_id == problem_id,
        TestResult.model_name == "claude-sonnet-4.5"
    ).first()
    
    if not claude_result:
        raise HTTPException(status_code=404, detail="No Claude test result found")
    
    # Read problem files
    problem_txt = (folder_path / "problem.txt").read_text() if (folder_path / "problem.txt").exists() else ""
    golden_solution = (folder_path / "src" / "main.py").read_text() if (folder_path / "src" / "main.py").exists() else ""
    test_py = (folder_path / "test.py").read_text() if (folder_path / "test.py").exists() else ""
    
    # If claude_code provided, run tests to get fresh output
    if claude_code:
        passed, failed, total, test_output, error_details = test_runner.run_with_custom_code(
            str(folder_path), claude_code
        )
        test_results = test_runner.extract_all_test_results(test_output)
    else:
        # Use stored execution output
        test_output = claude_result.execution_output or ""
        error_details = claude_result.error_details or {}
        passed = claude_result.passed_tests
        failed = claude_result.failed_tests
        total = claude_result.total_tests
        test_results = []
    
    # Generate explanation
    explanation = _generate_failure_explanation(
        problem_name=problem.name,
        problem_txt=problem_txt,
        golden_solution=golden_solution,
        claude_code=claude_code or "Code not available - see test output",
        test_output=test_output,
        passed=passed,
        failed=failed,
        total=total,
        error_details=error_details
    )
    
    # Save to file
    explanation_path = folder_path / "code_generation_fail_explanation.txt"
    explanation_path.write_text(explanation)
    
    return {
        "success": True,
        "problem_id": problem_id,
        "explanation": explanation,
        "file_path": str(explanation_path)
    }


def _generate_failure_explanation(
    problem_name: str,
    problem_txt: str,
    golden_solution: str,
    claude_code: str,
    test_output: str,
    passed: int,
    failed: int,
    total: int,
    error_details: dict
) -> str:
    """
    Generate a detailed failure explanation using LLM.
    
    Analyzes the test output and code to explain WHY Claude failed.
    Written in a human-like, professional style.
    """
    try:
        from app.services.gemini_service import GeminiService
        gemini = GeminiService()
        
        # Extract key error info
        error_snippet = ""
        if error_details and isinstance(error_details, dict):
            errors = error_details.get('errors', [])
            if errors:
                error_snippet = '\n'.join(str(e) for e in errors[:10])
        
        if not error_snippet and test_output:
            # Extract failure lines from test output
            lines = test_output.split('\n')
            fail_lines = [l for l in lines if 'FAIL' in l or 'Error' in l or 'AssertionError' in l or 'expected' in l.lower()]
            error_snippet = '\n'.join(fail_lines[:20])
        
        prompt = f"""You are a senior software engineer writing a failure analysis report.

Claude Sonnet 4.5 attempted to solve this coding problem but FAILED {failed} out of {total} tests.

PROBLEM STATEMENT:
{problem_txt[:2500]}

GOLDEN SOLUTION (correct):
{golden_solution[:1500]}

TEST FAILURES:
{error_snippet[:2000] if error_snippet else test_output[:2000]}

Write a professional failure explanation. Be SPECIFIC and TECHNICAL.
Analyze the actual errors. Compare with the golden solution to identify what's different.

Write in plain text (no markdown). Format EXACTLY like this:

The model failed to correctly solve "{problem_name}".

Test Results: {passed} passed, {failed} failed out of {total} total tests.

Failure Analysis:
[2-3 sentences explaining specifically what went wrong. Mention actual test cases, expected vs actual values if visible. Be concrete.]

Root Cause:
[2-3 sentences identifying the algorithmic or logical flaw. Compare with golden solution - what approach did the correct solution use that the model likely missed? Was it a wrong algorithm choice, edge case handling, off-by-one, overflow, etc.?]

Why This Problem Is Challenging:
[2-3 sentences explaining what makes this problem hard. What non-obvious insight is required?]

Key Insight Missed:
[1-2 sentences about the critical insight or technique needed. Be specific - e.g., "The problem requires using a monotonic stack to track..." not generic phrases.]

Write naturally like a human engineer would. No bullet points, no headers with ##."""

        response = gemini.model.generate_content(prompt)
        explanation = response.text.strip()
        
        return explanation
        
    except Exception as e:
        # Fallback to basic template if LLM fails
        print(f"LLM explanation generation failed: {e}")
        return f"""The model failed to correctly solve "{problem_name}".

Test Results: {passed} passed, {failed} failed out of {total} total tests.

Failure Analysis:
The model's solution did not handle all test cases correctly. Based on the test output, the implementation contains logical errors that cause incorrect results for certain inputs.

Root Cause:
Unable to automatically determine the exact root cause. Manual review of the model's code against the golden solution is required to identify the specific algorithmic flaw.

Why This Problem Is Challenging:
This problem requires careful algorithmic thinking and attention to edge cases. The model likely used a naive approach that fails on specific input patterns or edge cases.

Key Insight Missed:
Review the golden solution to identify the key algorithmic insight that the model failed to implement correctly.

---
Test Output:
{test_output[:2500] if test_output else 'No test output available'}
"""


@router.post("/problems/{problem_id}/increase-complexity")
async def increase_complexity(
    problem_id: int,
    claude_code: str = None,
    db: Session = Depends(get_db)
):
    """
    Increase the complexity of an existing problem.
    
    Use this when Claude passes all tests (problem too easy).
    Creates a new, harder version of the problem while keeping the core concept.
    
    The generator will:
    1. Analyze the original problem
    2. Identify why Claude could solve it
    3. Add complexity: tighter constraints, more edge cases, require advanced algorithms
    4. Generate a new harder version
    
    Args:
        problem_id: The original problem ID
        claude_code: Claude's successful code (helps identify what to make harder)
    
    Returns:
        Task ID for the new problem generation
    """
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    
    if not problem.folder_path:
        raise HTTPException(status_code=400, detail="Problem has no folder path")
    
    folder_path = Path(problem.folder_path)
    
    # Read original problem files
    problem_txt = ""
    if (folder_path / "problem.txt").exists():
        problem_txt = (folder_path / "problem.txt").read_text()
    
    test_py = ""
    if (folder_path / "test.py").exists():
        test_py = (folder_path / "test.py").read_text()
    
    golden_solution = ""
    if (folder_path / "src" / "main.py").exists():
        golden_solution = (folder_path / "src" / "main.py").read_text()
    
    # Start a new generation task with complexity increase context
    from app.tasks.worker_tasks import generate_and_validate_problem
    
    # Create complexity feedback for the generator
    complexity_feedback = f"""🔴 PROBLEM TOO EASY - INCREASE COMPLEXITY!

The previous version of this problem was solved by Claude Sonnet 4.5.
You must create a HARDER version that will stump Claude.

ORIGINAL PROBLEM:
{problem_txt[:2000]}

WHAT CLAUDE DID (if available):
{claude_code[:1500] if claude_code else "Claude's solution not provided"}

REQUIREMENTS FOR HARDER VERSION:
1. Keep the SAME core concept/theme
2. Add MORE edge cases that break naive solutions
3. Tighten constraints (larger inputs, stricter time limits)
4. Require a more advanced algorithm or technique
5. Add tricky cases that require careful analysis
6. Include overflow traps, off-by-one traps, etc.

SPECIFIC WAYS TO INCREASE DIFFICULTY:
- If it was O(n²), require O(n log n) or O(n)
- If it had simple edge cases, add adversarial inputs
- If the algorithm was straightforward, require combining 2-3 techniques
- Add modular arithmetic, large number handling, or precision issues
- Require handling of degenerate cases

Generate a NEW problem name (e.g., "{problem.name}-v2" or a creative harder name).
"""
    
    # Trigger new generation with complexity context
    task = generate_and_validate_problem.apply_async(
        kwargs={
            "subdomain": problem.subdomain,
            "task_id": None,
            "index": 0,
            "generator_name": problem.generator_name or "gemini",
            "retry_folder_path": None,
            "retry_problem_id": None,
            # Pass complexity feedback through validation_feedback mechanism
        }
    )
    
    # Store the complexity feedback for the worker to pick up
    # We'll use the activity log to pass this context
    task_record = GenerationTask(
        task_id=task.id,
        status=TaskStatus.IN_PROGRESS,
        problem_count=1,
        completed_count=0,
        failed_count=0,
        code_gen_count=1 if problem.subdomain == "code-generation" else 0,
        self_repair_count=0 if problem.subdomain == "code-generation" else 1,
        progress_percentage=0,
        current_step="🔥 Generating harder version...",
        activity_log=[{
            "timestamp": datetime.utcnow().isoformat(),
            "message": f"Increasing complexity of: {problem.name}",
            "complexity_feedback": complexity_feedback
        }]
    )
    db.add(task_record)
    db.commit()
    
    return {
        "task_id": task.id,
        "message": f"Generating harder version of: {problem.name}",
        "original_problem_id": problem_id,
        "original_problem_name": problem.name
    }


@router.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    """
    WebSocket endpoint for real-time task progress updates
    """
    await manager.connect(websocket, task_id)
    try:
        # Send initial connection confirmation
        await websocket.send_json({
            "type": "connected",
            "task_id": task_id,
            "message": "Connected to task updates"
        })
        
        # Keep connection alive and send periodic updates
        while True:
            # Get task status from database
            from app.database import SessionLocal
            db = SessionLocal()
            try:
                task = db.query(GenerationTask).filter(GenerationTask.task_id == task_id).first()
                if task:
                    await websocket.send_json({
                        "type": "progress",
                        "task_id": task_id,
                        "status": task.status.value,
                        "progress_percentage": task.progress_percentage or 0,
                        "current_step": task.current_step,
                        "activity_log": task.activity_log or [],
                        "estimated_time_remaining": task.estimated_time_remaining,
                        "completed_count": task.completed_count,
                        "failed_count": task.failed_count,
                        "problem_count": task.problem_count
                    })
                    
                    # If task is completed or failed, send final message
                    if task.status.value in ["completed", "failed"]:
                        await websocket.send_json({
                            "type": "complete",
                            "task_id": task_id,
                            "status": task.status.value
                        })
                        break
            finally:
                db.close()
            
            # Wait before next update
            await asyncio.sleep(1)
            
    except WebSocketDisconnect:
        manager.disconnect(websocket, task_id)
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(websocket, task_id)

