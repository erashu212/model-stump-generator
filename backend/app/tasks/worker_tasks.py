"""Celery worker tasks"""
import traceback
from typing import Dict, Any
from celery import group
from datetime import datetime

from app.tasks.celery_app import celery_app
from app.services.problem_generator_factory import get_generator_instance
from app.services.test_runner import test_runner
from app.services.problem_service import problem_service
from app.database import SessionLocal
from app.models import Problem, TestResult, GenerationTask, ProblemStatus, TaskStatus
from app.config import settings


def update_task_progress(task_id: str, progress: int, step: str, log_message: str = None):
    """Update task progress in database"""
    db = SessionLocal()
    try:
        task = db.query(GenerationTask).filter(GenerationTask.task_id == task_id).first()
        if task:
            task.progress_percentage = progress
            task.current_step = step
            
            if log_message:
                activity_log = task.activity_log or []
                activity_log.append({
                    "timestamp": datetime.utcnow().isoformat(),
                    "message": log_message
                })
                task.activity_log = activity_log
            
            db.commit()
    finally:
        db.close()


@celery_app.task(bind=True, max_retries=3)
def generate_and_validate_problem(self, subdomain: str, task_id: str, index: int) -> Dict[str, Any]:
    """
    Generate and validate a single problem
    
    Args:
        subdomain: "code-generation" or "self-repair"
        task_id: Generation task ID
        index: Problem index in batch
    
    Returns:
        Dict with problem info and validation results
    """
    db = SessionLocal()
    problem = None
    
    try:
        # Step 1: Generate problem using configured generator (Gemini or OpenAI)
        update_task_progress(task_id, 10, "🎯 Generating problem statement...", 
                           f"Starting generation for problem #{index + 1}")
        generator = get_generator_instance()
        
        if subdomain == "code-generation":
            update_task_progress(task_id, 20, "💻 Creating solution code...", 
                               f"Generating {subdomain} problem")
            problem_name, problem_txt, main_py, test_py, metadata = generator.generate_code_generation_problem()
            
            update_task_progress(task_id, 50, "📝 Writing problem files...", 
                               f"Problem generated: {problem_name}")
            # Create problem folder and files
            folder_path = problem_service.create_code_generation_problem(
                problem_name, problem_txt, main_py, test_py, metadata
            )
        else:  # self-repair
            update_task_progress(task_id, 20, "🐛 Creating buggy code...", 
                               f"Generating {subdomain} problem")
            problem_name, problem_txt, buggy_py, error_txt, main_py, test_py, metadata = generator.generate_self_repair_problem()
            
            update_task_progress(task_id, 50, "📝 Writing problem files...", 
                               f"Problem generated: {problem_name}")
            # Create problem folder and files
            folder_path = problem_service.create_self_repair_problem(
                problem_name, problem_txt, buggy_py, error_txt, main_py, test_py, metadata
            )
        
        # Step 2: Save to database
        problem = Problem(
            name=problem_name,
            subdomain=subdomain,
            status=ProblemStatus.VALIDATING,
            folder_path=folder_path,
            metadata_json=metadata
        )
        db.add(problem)
        db.commit()
        db.refresh(problem)
        
        # Step 3: Validate with test runner
        update_task_progress(task_id, 70, "🧪 Running tests...", 
                           f"Validating problem: {problem_name}")
        if subdomain == "code-generation":
            passed, failed, total, output, error_details = test_runner.validate_code_generation_problem(folder_path)
        else:  # self-repair
            passed, failed, total, output, error_details = test_runner.validate_self_repair_problem(folder_path)
        
        update_task_progress(task_id, 90, "✅ Validating with Claude Sonnet...", 
                           f"Tests: {passed}/{total} passed")
        
        # Step 4: Save test results
        test_result = TestResult(
            problem_id=problem.id,
            model_name="claude-sonnet-4.5",
            passed_tests=passed,
            failed_tests=failed,
            total_tests=total,
            error_details=error_details,
            execution_output=output
        )
        db.add(test_result)
        
        # Step 5: Determine if problem is accepted or rejected
        if failed >= 1:
            # Claude failed at least 1 test - problem is challenging enough!
            problem.status = ProblemStatus.ACCEPTED
        else:
            # Claude passed all tests - problem is too easy
            problem.status = ProblemStatus.REJECTED
        
        db.commit()
        
        # Step 6: Update task progress
        update_task_progress(task_id, completed=True, failed=False)
        
        return {
            "success": True,
            "problem_id": problem.id,
            "problem_name": problem_name,
            "status": problem.status.value,
            "passed_tests": passed,
            "failed_tests": failed,
            "total_tests": total
        }
        
    except Exception as e:
        error_msg = f"Error generating problem: {str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        
        # Mark problem as failed if it was created
        if problem:
            problem.status = ProblemStatus.FAILED
            problem.error_message = error_msg
            db.commit()
        
        # Update task progress
        update_task_progress(task_id, completed=False, failed=True)
        
        # Retry logic
        if self.request.retries < self.max_retries:
            raise self.retry(exc=e, countdown=60)
        
        return {
            "success": False,
            "error": error_msg,
            "subdomain": subdomain
        }
    
    finally:
        db.close()


@celery_app.task
def generate_problems_batch(count: int, code_gen_ratio: float = 0.5) -> str:
    """
    Orchestrate generation of multiple problems in parallel
    
    Args:
        count: Total number of problems to generate
        code_gen_ratio: Ratio of code-generation problems (0.0 to 1.0)
    
    Returns:
        Task ID for tracking
    """
    db = SessionLocal()
    
    try:
        # Calculate problem distribution
        code_gen_count = int(count * code_gen_ratio)
        self_repair_count = count - code_gen_count
        
        # Create generation task record
        task = GenerationTask(
            task_id=generate_problems_batch.request.id,
            status=TaskStatus.IN_PROGRESS,
            problem_count=count,
            code_gen_count=code_gen_count,
            self_repair_count=self_repair_count,
            progress_percentage=0,
            current_step="🚀 Starting problem generation...",
            activity_log=[{
                "timestamp": datetime.utcnow().isoformat(),
                "message": f"Starting batch generation of {count} problems"
            }]
        )
        db.add(task)
        db.commit()
        
        task_id = task.task_id
        update_task_progress(task_id, 5, "📋 Preparing generation tasks...", 
                           f"Creating {count} generation tasks")
        
        # Create task list
        tasks = []
        
        # Add code-generation tasks
        for i in range(code_gen_count):
            tasks.append(generate_and_validate_problem.s("code-generation", task_id, i))
        
        # Add self-repair tasks
        for i in range(self_repair_count):
            tasks.append(generate_and_validate_problem.s("self-repair", task_id, code_gen_count + i))
        
        # Execute tasks in parallel
        job = group(tasks)
        job.apply_async()
        
        return task_id
        
    except Exception as e:
        print(f"Error creating batch task: {str(e)}")
        raise
    
    finally:
        db.close()


def update_task_progress(task_id: str, completed: bool, failed: bool):
    """Update generation task progress"""
    db = SessionLocal()
    
    try:
        task = db.query(GenerationTask).filter(GenerationTask.task_id == task_id).first()
        if task:
            if completed:
                task.completed_count += 1
            if failed:
                task.failed_count += 1
            
            # Update status
            if task.completed_count + task.failed_count >= task.problem_count:
                task.status = TaskStatus.COMPLETED
            
            db.commit()
    
    finally:
        db.close()

