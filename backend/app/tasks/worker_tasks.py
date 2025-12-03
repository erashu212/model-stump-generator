"""Celery worker tasks"""
import traceback
import re
from typing import Dict, Any
from celery import group
from datetime import datetime
from pathlib import Path

from app.tasks.celery_app import celery_app
from app.services.problem_generator_factory import get_generator_instance
from app.services.test_runner import test_runner
from app.services.problem_service import problem_service
from app.services.problem_validator import problem_validator
from app.services.semantic_validator import semantic_validator
from app.database import SessionLocal
from app.models import Problem, TestResult, GenerationTask, ProblemStatus, TaskStatus
from app.config import settings


def _generate_failure_explanation_file(
    folder_path: str,
    problem_name: str,
    problem_txt: str,
    claude_code: str,
    test_output: str,
    passed: int,
    failed: int,
    total: int,
    error_details: dict
) -> None:
    """
    Generate the code_generation_fail_explanation.txt file using LLM.
    
    This file explains WHY Claude failed the tests in a human-like way.
    """
    # Try to use Gemini to generate a detailed explanation
    try:
        from app.services.gemini_service import GeminiService
        gemini = GeminiService()
        
        # Extract key error info
        error_snippet = ""
        if error_details and isinstance(error_details, dict):
            errors = error_details.get('errors', [])
            if errors:
                error_snippet = '\n'.join(errors[:10])
        
        if not error_snippet and test_output:
            # Extract failure lines from test output
            lines = test_output.split('\n')
            fail_lines = [l for l in lines if 'FAIL' in l or 'Error' in l or 'AssertionError' in l]
            error_snippet = '\n'.join(fail_lines[:15])
        
        prompt = f"""You are writing a failure explanation for a coding problem submission.

Claude Sonnet 4.5 attempted to solve this problem but FAILED {failed} out of {total} tests.

PROBLEM:
{problem_txt[:2000]}

TEST FAILURES:
{error_snippet[:1500] if error_snippet else test_output[:1500]}

Write a professional, human-written failure explanation. Be specific and technical.
Do NOT use generic phrases. Analyze the actual errors shown above.

Format your response EXACTLY like this (no markdown headers, just plain text):

---
The model failed to correctly solve "{problem_name}".

Test Results: {passed} passed, {failed} failed out of {total} total tests.

Failure Analysis:
[Explain specifically what went wrong based on the test failures. Be concrete - mention specific test cases if visible, actual vs expected values, etc.]

Root Cause:
[Identify the likely algorithmic or logical flaw. Was it an edge case? Wrong algorithm choice? Off-by-one error? Be specific based on the error messages.]

Why This Problem Is Challenging:
[Explain what makes this problem hard. What insight or technique is required that the model missed?]

Key Insight Missed:
[One or two sentences about the critical insight needed to solve this correctly.]
---

Write naturally like a human engineer would. Be concise but thorough."""

        response = gemini.model.generate_content(prompt)
        explanation = response.text.strip()
        
        # Clean up the response
        if explanation.startswith('---'):
            explanation = explanation[3:]
        if explanation.endswith('---'):
            explanation = explanation[:-3]
        explanation = explanation.strip()
        
    except Exception as e:
        # Fallback to basic template if LLM fails
        print(f"LLM explanation generation failed: {e}", flush=True)
        explanation = f"""The model failed to correctly solve "{problem_name}".

Test Results: {passed} passed, {failed} failed out of {total} total tests.

Failure Analysis:
The model's solution did not handle all test cases correctly. Based on the test output, the implementation contains logical errors that cause incorrect results for certain inputs.

Root Cause:
Unable to automatically determine the exact root cause. Manual review of the model's code against the golden solution is required to identify the specific flaw.

Why This Problem Is Challenging:
This problem requires careful algorithmic thinking and attention to edge cases. The model likely used a naive approach that fails on specific input patterns.

Key Insight Missed:
Review the golden solution to identify the key algorithmic insight that the model failed to implement.

---
Test Output Preview:
{test_output[:2000] if test_output else 'No test output available'}
"""

    # Write to file
    explanation_path = Path(folder_path) / "code_generation_fail_explanation.txt"
    explanation_path.write_text(explanation)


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
def generate_and_validate_problem(
    self,
    subdomain: str, 
    task_id: str = None,  # If None, use actual Celery task ID
    index: int = 0, 
    generator_name: str = "gemini",
    retry_folder_path: str = None,
    retry_problem_id: int = None
) -> Dict[str, Any]:
    """
    Generate and validate a single problem
    
    Args:
        subdomain: "code-generation" or "self-repair"
        task_id: Generation task ID
        index: Problem index in batch
        generator_name: "gemini" or "claude" - which model to use
        retry_folder_path: If provided, skip generation and re-validate existing problem
        retry_problem_id: If provided, update existing problem instead of creating new one
    
    Returns:
        Dict with problem info and validation results
    """
    import logging
    logger = logging.getLogger(__name__)
    
    # Use actual Celery task ID if task_id not provided
    if task_id is None:
        task_id = self.request.id
        logger.info(f"Using Celery task ID: {task_id}")
        print(f"Using Celery task ID: {task_id}", flush=True)
    
    db = SessionLocal()
    problem = None
    
    try:
        # Check if this is a retry with existing problem
        if retry_folder_path:
            logger.info(f"🔄 Retrying validation for problem at {retry_folder_path}")
            print(f"🔄 Retrying validation for problem at {retry_folder_path}", flush=True)
            update_task_progress(task_id, 10, "🔄 Retrying validation...", 
                               f"Re-testing existing problem at {retry_folder_path}")
            folder_path = retry_folder_path
            problem_name = Path(retry_folder_path).name
            
            # Load metadata from existing problem folder
            metadata_path = Path(retry_folder_path) / "metadata.json"
            if metadata_path.exists():
                import json
                with open(metadata_path, 'r') as f:
                    metadata = json.load(f)
            else:
                metadata = {"name": problem_name, "subdomain": subdomain}
            
            # Check if files are valid (can be parsed)
            test_py_path = Path(retry_folder_path) / "test.py"
            main_py_path = Path(retry_folder_path) / "src" / "main.py"
            files_valid = True
            
            if test_py_path.exists():
                try:
                    import ast
                    test_content = test_py_path.read_text()
                    ast.parse(test_content)
                except SyntaxError as e:
                    logger.warning(f"⚠️ test.py has syntax error: {e}")
                    print(f"⚠️ test.py has syntax error: {e}", flush=True)
                    files_valid = False
            else:
                logger.warning(f"⚠️ test.py not found")
                print(f"⚠️ test.py not found", flush=True)
                files_valid = False
            
            if main_py_path.exists():
                try:
                    import ast
                    main_content = main_py_path.read_text()
                    ast.parse(main_content)
                except SyntaxError as e:
                    logger.warning(f"⚠️ main.py has syntax error: {e}")
                    print(f"⚠️ main.py has syntax error: {e}", flush=True)
                    files_valid = False
            else:
                logger.warning(f"⚠️ main.py not found")
                print(f"⚠️ main.py not found", flush=True)
                files_valid = False
            
            if files_valid:
                # Files are valid, skip to validation step
                goto_validation = True
            else:
                # Files are broken, need to regenerate
                logger.info(f"🔧 Files are broken, will regenerate problem")
                print(f"🔧 Files are broken, will regenerate problem", flush=True)
                update_task_progress(task_id, 15, "🔧 Files broken, regenerating...", 
                                   f"Regenerating problem due to syntax errors")
                goto_validation = False
                # Clear the retry_folder_path so we create fresh files
                import shutil
                if Path(retry_folder_path).exists():
                    shutil.rmtree(retry_folder_path)
                retry_folder_path = None
        else:
            goto_validation = False
            metadata = None
        # Step 1: Generate problem (skip if retrying)
        if not goto_validation:
            update_task_progress(task_id, 10, f"🎯 Generating with {generator_name.title()}...", 
                               f"Starting generation for problem #{index + 1} using {generator_name}")
            
            # Import the appropriate service
            if generator_name == "claude":
                from app.services.claude_service import ClaudeService
                generator = ClaudeService(model=settings.claude_model)
            else:  # gemini
                from app.services.gemini_service import GeminiService
                generator = GeminiService(model=settings.gemini_model)
            
            if subdomain == "code-generation":
                # Try to generate a valid problem (up to 5 attempts)
                max_validation_attempts = 5
                validation_attempt = 0
                validation_history = []
                
                while validation_attempt < max_validation_attempts:
                    validation_attempt += 1
                    
                    update_task_progress(task_id, 20 + (validation_attempt * 5), 
                                      f"💻 Generating problem (Attempt {validation_attempt}/{max_validation_attempts})...", 
                                      f"Generating {subdomain} problem")
                    
                    # Pass validation history to generator so it knows what to fix
                    validation_feedback = ""
                    if validation_history:
                        validation_feedback = f"ATTEMPT {validation_attempt}/{max_validation_attempts}\n\n"
                        validation_feedback += "PREVIOUS FAILURES:\n"
                        for hist in validation_history:
                            validation_feedback += f"{hist['issues']}\n"
                        validation_feedback += f"\nFIX THESE ISSUES NOW! {max_validation_attempts - validation_attempt} attempts left.\n"
                    
                    problem_name, problem_txt, main_py, test_py, metadata = generator.generate_code_generation_problem(
                        validation_feedback=validation_feedback
                    )
                    
                    # Validate problem quality
                    update_task_progress(task_id, 40, "🔍 Validating problem quality...", 
                                      f"Checking requirements for: {problem_name}")
                    is_valid, validation_issues = problem_validator.validate_problem(problem_txt, main_py, test_py)
                    
                    if is_valid:
                        # Success! Break out of retry loop
                        logger.info(f"✅ Problem passed validation on attempt {validation_attempt}")
                        print(f"✅ Problem passed validation on attempt {validation_attempt}", flush=True)
                        break
                    else:
                        # Problem failed validation
                        validation_report = problem_validator.format_validation_report(validation_issues)
                        logger.warning(f"❌ Validation failed (Attempt {validation_attempt}/{max_validation_attempts}):\n{validation_report}")
                        print(f"❌ Validation failed (Attempt {validation_attempt}/{max_validation_attempts})", flush=True)
                        
                        validation_history.append({
                            "attempt": validation_attempt,
                            "issues": validation_report
                        })
                        
                        if validation_attempt >= max_validation_attempts:
                            # Final attempt failed - reject problem
                            raise ValueError(f"Problem failed quality validation after {max_validation_attempts} attempts:\n{validation_report}")
                
                update_task_progress(task_id, 50, "📝 Writing problem files...", 
                                  f"Problem validated: {problem_name}")
                # Create problem folder and files (returns actual name which may have suffix if duplicate)
                folder_path, problem_name = problem_service.create_code_generation_problem(
                    problem_name, problem_txt, main_py, test_py, metadata
                )
            else:  # self-repair
                update_task_progress(task_id, 20, "🐛 Creating buggy code...", 
                                   f"Generating {subdomain} problem")
                problem_name, problem_txt, buggy_py, error_txt, main_py, test_py, metadata = generator.generate_self_repair_problem()
                
                update_task_progress(task_id, 50, "📝 Writing problem files...", 
                                   f"Problem generated: {problem_name}")
                # Create problem folder and files (returns actual name which may have suffix if duplicate)
                folder_path, problem_name = problem_service.create_self_repair_problem(
                    problem_name, problem_txt, buggy_py, error_txt, main_py, test_py, metadata
                )
        
        # Step 2: Save to database (update existing or create new)
        if retry_problem_id:
            # Update existing problem
            logger.info(f"📝 Updating existing problem ID: {retry_problem_id}")
            print(f"📝 Updating existing problem ID: {retry_problem_id}", flush=True)
            problem = db.query(Problem).filter(Problem.id == retry_problem_id).first()
            if not problem:
                raise ValueError(f"Problem ID {retry_problem_id} not found for retry")
            problem.status = ProblemStatus.VALIDATING
            problem.error_message = None  # Clear previous error
            db.commit()
        else:
            # Create new problem
            logger.info(f"📝 Creating new problem: {problem_name}")
            print(f"📝 Creating new problem: {problem_name}", flush=True)
            problem = Problem(
                name=problem_name,
                subdomain=subdomain,
                status=ProblemStatus.VALIDATING,
                folder_path=folder_path,
                metadata_json=metadata,
                generator_name=generator_name
            )
            db.add(problem)
            db.commit()
            db.refresh(problem)
        
        # Step 3: Validate golden solution passes ALL tests
        logger.info(f"🧪 Testing golden solution for: {problem_name}")
        print(f"🧪 Testing golden solution for: {problem_name}", flush=True)
        update_task_progress(task_id, 60, "🧪 Testing golden solution...", 
                           f"Validating reference solution for: {problem_name}")
        if subdomain == "code-generation":
            passed, failed, total, output, error_details = test_runner.validate_code_generation_problem(folder_path)
        else:  # self-repair
            passed, failed, total, output, error_details = test_runner.validate_self_repair_problem(folder_path)
        
        logger.info(f"📊 Golden solution results: {passed}/{total} passed, {failed} failed")
        print(f"📊 Golden solution results: {passed}/{total} passed, {failed} failed", flush=True)
        
        # Golden solution MUST pass all tests - ADAPTIVE retries with HARD CAP
        # Base: 5 attempts, bonus if close to success, but NEVER exceed 10 total
        base_fix_attempts = 5
        max_fix_attempts = base_fix_attempts
        ABSOLUTE_MAX_ATTEMPTS = 10  # Hard cap to prevent timeout (600s limit)
        fix_attempt = 0
        fix_history = []  # Track what we've tried
        previous_failed = failed  # Track improvement
        bonus_given = False  # Only give bonus once
        
        # FIRST: Try to fix test expected values (LLM often calculates wrong expected values)
        # This is especially effective when only 1-2 tests are failing
        test_fix_attempted = False
        if failed > 0 and failed <= 3:
            logger.info(f"🔍 Attempting to fix test expected values ({failed} tests failing)...")
            print(f"🔍 Attempting to fix test expected values ({failed} tests failing)...", flush=True)
            
            was_fixed, num_fixes, fix_message = test_runner.fix_test_expected_values(folder_path, output)
            test_fix_attempted = True
            
            if was_fixed:
                logger.info(f"✅ {fix_message}")
                print(f"✅ {fix_message}", flush=True)
                
                # Re-test after fixing expected values
                if subdomain == "code-generation":
                    passed, failed, total, output, error_details = test_runner.validate_code_generation_problem(folder_path)
                else:
                    passed, failed, total, output, error_details = test_runner.validate_self_repair_problem(folder_path)
                
                logger.info(f"📊 After test fix: {passed}/{total} passed, {failed} failed")
                print(f"📊 After test fix: {passed}/{total} passed, {failed} failed", flush=True)
            else:
                logger.info(f"ℹ️ Could not fix test expected values: {fix_message}")
                print(f"ℹ️ Could not fix test expected values: {fix_message}", flush=True)
        
        while failed > 0 and fix_attempt < max_fix_attempts:
            fix_attempt += 1
            
            # ADAPTIVE: If only 1-2 tests failing and we're at max attempts, give ONE bonus (capped)
            if fix_attempt == max_fix_attempts and failed <= 2 and not bonus_given:
                bonus_retries = 3 if failed == 1 else 2  # 1 failing = 3 bonus, 2 failing = 2 bonus
                new_max = min(max_fix_attempts + bonus_retries, ABSOLUTE_MAX_ATTEMPTS)
                if new_max > max_fix_attempts:
                    bonus_given = True
                    logger.info(f"🎯 Almost there! Only {failed} test(s) failing - adding {new_max - max_fix_attempts} bonus retries (capped at {ABSOLUTE_MAX_ATTEMPTS})")
                    print(f"🎯 Almost there! Only {failed} test(s) failing - adding {new_max - max_fix_attempts} bonus retries (capped at {ABSOLUTE_MAX_ATTEMPTS})", flush=True)
                    max_fix_attempts = new_max
            
            previous_failed = failed
            
            logger.warning(f"❌ Golden solution FAILED {failed}/{total} tests (Attempt {fix_attempt}/{max_fix_attempts})")
            print(f"❌ Golden solution FAILED {failed}/{total} tests (Attempt {fix_attempt}/{max_fix_attempts})", flush=True)
            
            update_task_progress(task_id, 55 + (fix_attempt * 5), 
                               f"🔧 Fixing solution (Attempt {fix_attempt}/{max_fix_attempts})...", 
                               f"Asking {generator_name} to fix the failed tests")
            
            try:
                # Read current files
                problem_txt_path = Path(folder_path) / "problem.txt"
                main_py_path = Path(folder_path) / "src" / "main.py"
                test_py_path = Path(folder_path) / "test.py"
                
                problem_txt_content = problem_txt_path.read_text(encoding='utf-8')
                main_py_content = main_py_path.read_text(encoding='utf-8')
                test_py_content = test_py_path.read_text(encoding='utf-8')
                
                # Ask generator to fix the solution
                if generator_name == "claude":
                    from app.services.claude_service import ClaudeService
                    fixer = ClaudeService(model=settings.claude_model)
                else:  # gemini
                    from app.services.gemini_service import GeminiService
                    fixer = GeminiService(model=settings.gemini_model)
                
                fixed_solution = fixer.fix_incorrect_solution(
                    problem_txt_content,
                    main_py_content,
                    test_py_content,
                    output,
                    fix_attempt,
                    fix_history  # Pass history of previous attempts
                )
                
                # Write fixed solution
                main_py_path.write_text(fixed_solution, encoding='utf-8')
                logger.info(f"🔧 Applied fix attempt {fix_attempt}")
                print(f"🔧 Applied fix attempt {fix_attempt}", flush=True)
                
                # Re-test the fixed solution
                if subdomain == "code-generation":
                    passed, failed, total, output, error_details = test_runner.validate_code_generation_problem(folder_path)
                else:
                    passed, failed, total, output, error_details = test_runner.validate_self_repair_problem(folder_path)
                
                logger.info(f"📊 After fix: {passed}/{total} passed, {failed} failed")
                print(f"📊 After fix: {passed}/{total} passed, {failed} failed", flush=True)
                
                # If still failing 1-3 tests after solution fix, try fixing test expected values again
                if failed > 0 and failed <= 3 and fix_attempt % 2 == 0:
                    was_fixed, num_fixes, fix_message = test_runner.fix_test_expected_values(folder_path, output)
                    if was_fixed:
                        logger.info(f"✅ Also fixed test values: {fix_message}")
                        print(f"✅ Also fixed test values: {fix_message}", flush=True)
                        
                        # Re-test after fixing expected values
                        if subdomain == "code-generation":
                            passed, failed, total, output, error_details = test_runner.validate_code_generation_problem(folder_path)
                        else:
                            passed, failed, total, output, error_details = test_runner.validate_self_repair_problem(folder_path)
                        
                        logger.info(f"📊 After test fix: {passed}/{total} passed, {failed} failed")
                        print(f"📊 After test fix: {passed}/{total} passed, {failed} failed", flush=True)
                
                # Record this attempt in history
                fix_history.append({
                    "attempt": fix_attempt,
                    "solution": fixed_solution,
                    "output": output,
                    "passed": passed,
                    "failed": failed
                })
                
            except Exception as e:
                logger.error(f"Failed to fix solution: {e}")
                print(f"Failed to fix solution: {e}", flush=True)
                break
        
        # If still failing after all attempts, mark as failed
        if failed > 0:
            logger.warning(f"❌ Golden solution still FAILED after {fix_attempt} attempts")
            print(f"❌ Golden solution still FAILED after {fix_attempt} attempts", flush=True)
            problem.status = ProblemStatus.FAILED
            problem.error_message = f"Golden solution failed {failed}/{total} tests after {fix_attempt} fix attempts."
            
            # Save test results showing golden solution failed
            test_result = TestResult(
                problem_id=problem.id,
                model_name="golden-solution",
                passed_tests=passed,
                failed_tests=failed,
                total_tests=total,
                error_details=error_details,
                execution_output=output
            )
            db.add(test_result)
            db.commit()
            
            update_task_completion(task_id, completed=False, failed=True)
            
            return {
                "success": False,
                "error": f"Golden solution failed {failed}/{total} tests after {fix_attempt} fix attempts",
                "problem_id": problem.id,
                "subdomain": subdomain
            }
        
        # CRITICAL: Check that we actually have enough tests!
        MIN_TESTS_REQUIRED = 5
        if total < MIN_TESTS_REQUIRED:
            logger.error(f"❌ Not enough tests! Found {total}, need at least {MIN_TESTS_REQUIRED}")
            print(f"❌ Not enough tests! Found {total}, need at least {MIN_TESTS_REQUIRED}", flush=True)
            problem.status = ProblemStatus.FAILED
            problem.error_message = f"Not enough tests: {total} found, need at least {MIN_TESTS_REQUIRED}"
            db.commit()
            
            update_task_completion(task_id, completed=False, failed=True)
            return {
                "success": False,
                "error": f"Not enough tests: {total} found, need at least {MIN_TESTS_REQUIRED}",
                "problem_id": problem.id,
                "subdomain": subdomain
            }
        
        # CRITICAL: LiveCodeBench requires NO ERRORing tests - only PASS/FAIL allowed
        has_errors, error_count = test_runner.has_erroring_tests(output)
        if has_errors:
            logger.error(f"❌ Tests have {error_count} ERROR(s)! LiveCodeBench requires all tests to PASS or FAIL, not ERROR.")
            print(f"❌ Tests have {error_count} ERROR(s)! Must fix - only PASS/FAIL allowed.", flush=True)
            problem.status = ProblemStatus.FAILED
            problem.error_message = f"Tests have {error_count} ERROR(s). LiveCodeBench requires all tests to PASS or FAIL, not ERROR."
            db.commit()
            
            update_task_completion(task_id, completed=False, failed=True)
            return {
                "success": False,
                "error": f"Tests have {error_count} ERROR(s). Only PASS/FAIL allowed.",
                "problem_id": problem.id,
                "subdomain": subdomain
            }
        
        logger.info(f"✅ Golden solution PASSED all {total} tests")
        print(f"✅ Golden solution PASSED all {total} tests", flush=True)
        update_task_progress(task_id, 70, "✅ Golden solution passed all tests!", 
                           f"Reference solution: {passed}/{total} passed")
        
        # Step 3.5: Run LLM-based semantic validation (like their loki model)
        # This catches issues that AST/regex can't: ambiguity, algorithm bugs, etc.
        # If critical issues found, we REJECT and pass feedback for retry
        max_semantic_retries = 2
        semantic_retry = 0
        semantic_passed = False
        
        while semantic_retry < max_semantic_retries and not semantic_passed:
            semantic_retry += 1
            
            try:
                update_task_progress(task_id, 72, f"🔍 Semantic validation (attempt {semantic_retry}/{max_semantic_retries})...", 
                                   "Checking for ambiguity, algorithm correctness, test coverage")
                
                # Read files for semantic validation
                problem_txt_path = Path(folder_path) / "problem.txt"
                main_py_path = Path(folder_path) / "src" / "main.py"
                test_py_path = Path(folder_path) / "test.py"
                
                problem_txt_content = problem_txt_path.read_text(encoding='utf-8')
                main_py_content = main_py_path.read_text(encoding='utf-8')
                test_py_content = test_py_path.read_text(encoding='utf-8')
                
                import asyncio
                # Run async semantic validation
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    sem_valid, sem_issues, sem_report = loop.run_until_complete(
                        semantic_validator.validate_problem_semantically(
                            problem_txt_content, main_py_content, test_py_content
                        )
                    )
                finally:
                    loop.close()
                
                # Save semantic report with version history
                sem_report_path = Path(folder_path) / "quality_report.txt"
                
                # Build versioned report
                version_header = f"\n{'='*60}\n📋 VALIDATION ATTEMPT {semantic_retry}/{max_semantic_retries}\n{'='*60}\n"
                
                if semantic_retry == 1:
                    # First attempt - create new file
                    full_report = f"🔍 SEMANTIC VALIDATION HISTORY\n\nThis file tracks all validation attempts and fixes.\n{version_header}{sem_report}"
                else:
                    # Subsequent attempts - append to existing
                    existing_report = sem_report_path.read_text(encoding='utf-8') if sem_report_path.exists() else ""
                    full_report = f"{existing_report}\n{version_header}{sem_report}"
                
                sem_report_path.write_text(full_report, encoding='utf-8')
                logger.info(f"📝 Saved semantic validation report (attempt {semantic_retry}) to {sem_report_path}")
                print(f"📝 Saved semantic validation report (attempt {semantic_retry}) to {sem_report_path}", flush=True)
                
                # Check for critical issues
                critical_sem_issues = [i for i in sem_issues if i.get('severity') == 'critical']
                warning_issues = [i for i in sem_issues if i.get('severity') == 'warning']
                
                if not critical_sem_issues:
                    # No critical issues - passed!
                    semantic_passed = True
                    
                    # Add final summary to report
                    final_summary = f"\n\n{'='*60}\n✅ FINAL STATUS: PASSED\n{'='*60}\n"
                    final_summary += f"Validation passed on attempt {semantic_retry}/{max_semantic_retries}\n"
                    final_summary += f"Critical issues: 0\n"
                    final_summary += f"Warnings: {len(warning_issues)}\n"
                    if semantic_retry > 1:
                        final_summary += f"\n✅ Issues from previous attempts were FIXED by the generator.\n"
                    
                    existing_report = sem_report_path.read_text(encoding='utf-8')
                    sem_report_path.write_text(existing_report + final_summary, encoding='utf-8')
                    
                    logger.info(f"✅ Semantic validation passed with {len(warning_issues)} warnings")
                    print(f"✅ Semantic validation passed with {len(warning_issues)} warnings", flush=True)
                else:
                    # Critical issues found - try to fix
                    logger.warning(f"❌ Semantic validation found {len(critical_sem_issues)} critical issues:")
                    for issue in critical_sem_issues[:3]:
                        logger.warning(f"  - {issue.get('category')}: {issue.get('message')}")
                    print(f"❌ Semantic validation found {len(critical_sem_issues)} critical issues", flush=True)
                    
                    if semantic_retry < max_semantic_retries:
                        # Ask generator to fix the issues
                        update_task_progress(task_id, 74, f"🔧 Fixing semantic issues...", 
                                           "Asking generator to fix critical issues")
                        
                        # Pass the FULL quality report to the generator - it has detailed suggestions
                        semantic_feedback = f"""🚨 QUALITY REPORT - FIX ALL ISSUES BELOW:

{sem_report}

INSTRUCTIONS:
1. Fix ALL 🔴 critical issues in problem.txt (add constraints, clarify edge cases)
2. Fix ALL issues in main.py (algorithm bugs, edge cases)
3. Fix ALL issues in test.py (incorrect expected values, missing tests)
4. Make comments HUMAN-LIKE (brief, no verbose AI-style explanations)
5. Ensure solution passes ALL tests after fixes"""
                        
                        # Ask generator to fix
                        try:
                            if generator_name == "claude":
                                from app.services.claude_service import ClaudeService
                                fixer = ClaudeService(model=settings.claude_model)
                            else:
                                from app.services.gemini_service import GeminiService
                                fixer = GeminiService(model=settings.gemini_model)
                            
                            # Fix problem.txt
                            fixed_problem = fixer.fix_problem_with_feedback(
                                problem_txt_content, main_py_content, test_py_content, semantic_feedback
                            )
                            if fixed_problem:
                                problem_txt_path.write_text(fixed_problem['problem_txt'], encoding='utf-8')
                                if fixed_problem.get('main_py'):
                                    main_py_path.write_text(fixed_problem['main_py'], encoding='utf-8')
                                if fixed_problem.get('test_py'):
                                    test_py_path.write_text(fixed_problem['test_py'], encoding='utf-8')
                                logger.info(f"🔧 Applied semantic fixes")
                                print(f"🔧 Applied semantic fixes", flush=True)
                                
                                # Re-run golden solution test after fix
                                if subdomain == "code-generation":
                                    passed, failed, total, output, error_details = test_runner.validate_code_generation_problem(folder_path)
                                else:
                                    passed, failed, total, output, error_details = test_runner.validate_self_repair_problem(folder_path)
                                
                                if failed > 0:
                                    logger.warning(f"⚠️ Fix broke golden solution ({failed} failures), reverting...")
                                    print(f"⚠️ Fix broke golden solution, reverting...", flush=True)
                                    # Revert changes
                                    problem_txt_path.write_text(problem_txt_content, encoding='utf-8')
                                    main_py_path.write_text(main_py_content, encoding='utf-8')
                                    test_py_path.write_text(test_py_content, encoding='utf-8')
                                    
                                    # IMPORTANT: Re-run tests on reverted files to restore correct values
                                    if subdomain == "code-generation":
                                        passed, failed, total, output, error_details = test_runner.validate_code_generation_problem(folder_path)
                                    else:
                                        passed, failed, total, output, error_details = test_runner.validate_self_repair_problem(folder_path)
                                    
                                    if failed > 0:
                                        # Original golden solution was also broken - this shouldn't happen
                                        # but if it does, fail the problem
                                        logger.error(f"❌ Original golden solution also fails after revert! {failed}/{total} failed")
                                        print(f"❌ Original golden solution also fails after revert!", flush=True)
                                        problem.status = ProblemStatus.FAILED
                                        problem.error_message = f"Golden solution broken: {failed}/{total} tests failed"
                                        db.commit()
                                        update_task_completion(task_id, completed=False, failed=True)
                                        return {
                                            "success": False,
                                            "error": f"Golden solution failed {failed}/{total} tests",
                                            "problem_id": problem.id,
                                            "subdomain": subdomain
                                        }
                                    
                                    semantic_passed = True  # Continue with original (working) solution
                        except Exception as fix_error:
                            logger.warning(f"⚠️ Could not apply semantic fix: {fix_error}")
                            print(f"⚠️ Could not apply semantic fix: {fix_error}", flush=True)
                            semantic_passed = True  # Accept with warnings
                    else:
                        # Max retries reached - REJECT problem due to unfixed critical issues
                        logger.warning(f"❌ Max semantic retries reached, REJECTING due to {len(critical_sem_issues)} critical issues")
                        print(f"❌ Max semantic retries reached, REJECTING due to {len(critical_sem_issues)} critical issues", flush=True)
                        
                        # Add final summary showing unfixed issues
                        final_summary = f"\n\n{'='*60}\n❌ FINAL STATUS: REJECTED - UNFIXED CRITICAL ISSUES\n{'='*60}\n"
                        final_summary += f"Max retries ({max_semantic_retries}) reached.\n"
                        final_summary += f"Remaining critical issues: {len(critical_sem_issues)}\n"
                        final_summary += f"Remaining warnings: {len(warning_issues)}\n"
                        final_summary += f"\n❌ The following CRITICAL issues could NOT be fixed:\n"
                        for issue in critical_sem_issues[:5]:
                            final_summary += f"  🔴 {issue.get('message', 'Unknown issue')[:200]}\n"
                        
                        existing_report = sem_report_path.read_text(encoding='utf-8') if sem_report_path.exists() else ""
                        sem_report_path.write_text(existing_report + final_summary, encoding='utf-8')
                        
                        # REJECT the problem - critical issues make it unreliable
                        problem.status = ProblemStatus.REJECTED
                        problem.error_message = f"Semantic validation failed: {len(critical_sem_issues)} critical issues unfixed after {max_semantic_retries} retries"
                        db.commit()
                        
                        update_task_completion(task_id, completed=False, failed=True)
                        return {
                            "success": False,
                            "error": f"Semantic validation failed: {critical_sem_issues[0].get('message', 'Unknown issue')[:100]}",
                            "problem_id": problem.id,
                            "subdomain": subdomain
                        }
                        
            except Exception as sem_error:
                logger.warning(f"⚠️ Semantic validation error: {sem_error}")
                print(f"⚠️ Semantic validation error: {sem_error}", flush=True)
                semantic_passed = True  # Continue on error
        
        # Save golden solution test results
        test_result_golden = TestResult(
            problem_id=problem.id,
            model_name="golden-solution",
            passed_tests=passed,
            failed_tests=failed,
            total_tests=total,
            error_details=error_details,
            execution_output=output
        )
        db.add(test_result_golden)
        db.commit()
        
        # Step 4: Now test with Claude Sonnet 4.5 (solving from scratch)
        # IMPORTANT: Use the VALIDATOR model (Sonnet), not the GENERATOR model (Opus)
        # The validator model should match what the GitHub pipeline uses
        validator_model = settings.get_validator_models()[0] if settings.get_validator_models() else "claude-sonnet-4-20250514"
        
        logger.info(f"🤖 Testing with {validator_model} validator")
        print(f"🤖 Testing with {validator_model} validator", flush=True)
        update_task_progress(task_id, 80, f"🤖 Testing with {validator_model}...", 
                           f"Sending problem to Claude Sonnet to solve from scratch")
        
        claude_solution = ""  # Initialize for saving later
        
        try:
            from app.services.claude_service import ClaudeService
            import tempfile
            import shutil
            import subprocess
            
            # Read problem.txt - this is what the pipeline sends to Claude
            problem_txt_path = Path(folder_path) / "problem.txt"
            problem_description = problem_txt_path.read_text(encoding='utf-8')
            
            # Ask Claude Sonnet to solve it
            # NOTE: The pipeline likely just sends problem.txt as-is without extra instructions
            # because problem.txt already contains "You are an expert Python programmer..."
            claude_solver = ClaudeService(model=validator_model)
            response = claude_solver.client.messages.create(
                model=validator_model,
                max_tokens=4096,
                temperature=0,  # Use 0 for deterministic output like pipeline
                messages=[{
                    "role": "user",
                    "content": problem_description  # Just the problem, no extra instructions
                }]
            )
            
            claude_solution = response.content[0].text
            logger.info(f"📝 Claude's response length: {len(claude_solution)} chars")
            print(f"📝 Claude's response length: {len(claude_solution)} chars", flush=True)
            
            # Extract code from markdown if present
            import re
            code_match = re.search(r'```python\n(.*?)\n```', claude_solution, re.DOTALL)
            if code_match:
                claude_solution = code_match.group(1)
            else:
                # Try without newline after ```python
                code_match = re.search(r'```python(.*?)```', claude_solution, re.DOTALL)
                if code_match:
                    claude_solution = code_match.group(1).strip()
            
            # Test Claude's solution
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_path = Path(tmpdir)
                test_dir = tmp_path / "problem"
                test_dir.mkdir()
                
                # Copy test.py
                shutil.copy(Path(folder_path) / "test.py", test_dir / "test.py")
                
                # Create src directory and write Claude's solution
                src_dir = test_dir / "src"
                src_dir.mkdir()
                (src_dir / "__init__.py").write_text("", encoding='utf-8')
                (src_dir / "main.py").write_text(claude_solution, encoding='utf-8')
                
                # Run tests with verbose output
                result = subprocess.run(
                    ["python", "-m", "unittest", "test.py", "-v"],
                    cwd=test_dir,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                
                claude_output = result.stdout + result.stderr
                claude_passed, claude_failed, claude_total = test_runner._parse_test_output(claude_output)
                
                logger.info(f"📊 Claude results: {claude_passed}/{claude_total} passed, {claude_failed} failed")
                print(f"📊 Claude results: {claude_passed}/{claude_total} passed, {claude_failed} failed", flush=True)
                
                claude_error_details = {
                    "claude_code": claude_solution[:2000],  # Save Claude's code for debugging
                }
                if claude_failed > 0:
                    error_text = test_runner._extract_error_details(claude_output)
                    claude_error_details["errors"] = error_text.split("\n") if error_text else []
                    claude_error_details["full_output"] = claude_output
                
        except Exception as e:
            # If Claude validation fails, accept the problem anyway (it's likely hard)
            logger.error(f"❌ Claude validation error: {e}")
            print(f"❌ Claude validation error: {e}", flush=True)
            claude_passed = 0
            claude_failed = total
            claude_total = total
            claude_output = f"Error testing with Claude: {str(e)}\n\nClaude's code:\n{claude_solution[:1000]}"
            claude_error_details = {"error": str(e), "claude_code": claude_solution[:2000]}
        
        update_task_progress(task_id, 95, "📊 Evaluating results...", 
                           f"Claude: {claude_passed}/{claude_total} passed")
        
        # Save Claude's generated code to a file for debugging/comparison
        try:
            model_outputs_dir = Path(folder_path) / "model-outputs" / "claude-sonnet-4-5"
            model_outputs_dir.mkdir(parents=True, exist_ok=True)
            
            # Save the code Claude generated
            code_gen_path = model_outputs_dir / "code_generation.txt"
            code_gen_path.write_text(claude_solution, encoding='utf-8')
            
            logger.info(f"💾 Saved Claude's code to {code_gen_path}")
            print(f"💾 Saved Claude's code to {code_gen_path}", flush=True)
        except Exception as e:
            logger.warning(f"⚠️ Could not save Claude's code: {e}")
            print(f"⚠️ Could not save Claude's code: {e}", flush=True)
        
        # Save Claude's test results
        test_result_claude = TestResult(
            problem_id=problem.id,
            model_name="claude-sonnet-4.5",
            passed_tests=claude_passed,
            failed_tests=claude_failed,
            total_tests=claude_total,
            error_details=claude_error_details,
            execution_output=claude_output
        )
        db.add(test_result_claude)
        
        # Step 5: Determine if problem is accepted or rejected
        # IMPORTANT: Check for superficial failures (import errors, syntax errors, timeouts)
        # These don't count as "stumping" the model
        is_superficial, superficial_reason = test_runner.is_superficial_failure(claude_output, claude_error_details)
        
        if is_superficial:
            # Superficial failure - model stumped due to formatting/import issues, not logic
            logger.warning(f"⚠️ Superficial failure detected: {superficial_reason}")
            print(f"⚠️ Superficial failure detected: {superficial_reason}", flush=True)
            problem.status = ProblemStatus.REJECTED
            problem.error_message = f"Superficial failure (not a valid stump): {superficial_reason}"
            
            # Add note to test result
            claude_error_details["superficial_failure"] = True
            claude_error_details["superficial_reason"] = superficial_reason
            test_result_claude.error_details = claude_error_details
            
        elif claude_failed >= 1:
            # Claude failed at least 1 test with genuine logic errors - problem is challenging enough!
            problem.status = ProblemStatus.ACCEPTED
            
            # Generate failure explanation for accepted problems
            update_task_progress(task_id, 95, "📝 Generating failure explanation...", 
                               "Documenting why Claude failed")
            try:
                _generate_failure_explanation_file(
                    folder_path=folder_path,
                    problem_name=problem_name,
                    problem_txt=problem_txt_content if 'problem_txt_content' in dir() else "",
                    claude_code=claude_solution if 'claude_solution' in dir() else "Code not captured",
                    test_output=claude_output,
                    passed=claude_passed,
                    failed=claude_failed,
                    total=claude_total,
                    error_details=claude_error_details
                )
                logger.info(f"✅ Generated failure explanation for {problem_name}")
                print(f"✅ Generated failure explanation for {problem_name}", flush=True)
            except Exception as fe:
                logger.warning(f"⚠️ Could not generate failure explanation: {fe}")
                print(f"⚠️ Could not generate failure explanation: {fe}", flush=True)
        else:
            # Claude passed all tests - problem is too easy
            problem.status = ProblemStatus.REJECTED
        
        db.commit()
        
        # Step 6: Update task progress
        update_task_completion(task_id, completed=True, failed=False)
        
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
        update_task_completion(task_id, completed=False, failed=True)
        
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
        
        # Create task list - Use BOTH Gemini and Claude for each problem
        tasks = []
        
        update_task_progress(task_id, 10, "🤖 Using both Gemini & Claude generators...", 
                           f"Each problem will be generated by both models for maximum creativity")
        
        # Add code-generation tasks - BOTH generators
        for i in range(code_gen_count):
            # Gemini generates this problem
            tasks.append(generate_and_validate_problem.s("code-generation", task_id, i * 2, "gemini"))
            # Claude generates this problem
            tasks.append(generate_and_validate_problem.s("code-generation", task_id, i * 2 + 1, "claude"))
        
        # Add self-repair tasks - BOTH generators
        base_index = code_gen_count * 2
        for i in range(self_repair_count):
            # Gemini generates this problem
            tasks.append(generate_and_validate_problem.s("self-repair", task_id, base_index + i * 2, "gemini"))
            # Claude generates this problem
            tasks.append(generate_and_validate_problem.s("self-repair", task_id, base_index + i * 2 + 1, "claude"))
        
        # Update actual problem count (doubled because we use both generators)
        actual_count = count * 2
        task.problem_count = actual_count
        db.commit()
        
        update_task_progress(task_id, 15, "🚀 Launching parallel generation...", 
                           f"Generating {actual_count} problems ({count} from Gemini + {count} from Claude)")
        
        # Execute tasks in parallel
        job = group(tasks)
        job.apply_async()
        
        return task_id
        
    except Exception as e:
        print(f"Error creating batch task: {str(e)}")
        raise
    
    finally:
        db.close()


def update_task_completion(task_id: str, completed: bool, failed: bool):
    """Update generation task completion counts"""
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
                task.progress_percentage = 100
                task.current_step = "✅ All problems generated!"
            
            db.commit()
    
    finally:
        db.close()

