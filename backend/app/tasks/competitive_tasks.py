"""
Celery tasks for competitive problem generation pipeline.

This module implements the 3-stage pipeline:
1. Generation: Generate problems in parallel using multiple AI models
2. Ranking: Rank problems using Borda Count + Bradley-Terry
3. Validation: Validate winner against multiple solver models
"""

import asyncio
import logging
from celery import shared_task
from typing import Dict, Any

from app.services.parallel_generator import ParallelProblemGenerator, ProblemType
from app.services.problem_ranker import ProblemRanker
from app.services.multi_model_validator import MultiModelValidator
from app.services.problem_service import ProblemService
from app.models import ProblemStatus


logger = logging.getLogger(__name__)


@shared_task(bind=True, name="competitive_tasks.generate_competitive_problem")
def generate_competitive_problem_task(
    self, problem_type: str, count_per_model: int = 1
) -> Dict[str, Any]:
    """
    Complete competitive problem generation pipeline.

    Stages:
    1. Generate problems in parallel (Gemini + Claude Opus)
    2. Rank using Borda Count + Bradley-Terry
    3. Validate winner against multiple models

    Args:
        problem_type: "code-generation" or "self-repair"
        count_per_model: Number of problems to generate per model

    Returns:
        Dictionary with task results including winner and validation

    Raises:
        ValueError: If invalid problem type
        RuntimeError: If generation or validation fails
    """
    try:
        # Validate problem type
        try:
            prob_type = ProblemType(problem_type)
        except ValueError:
            raise ValueError(
                f"Invalid problem type: {problem_type}. "
                f"Must be 'code-generation' or 'self-repair'"
            )

        logger.info(
            f"Starting competitive generation: type={problem_type}, "
            f"count_per_model={count_per_model}"
        )

        # ===== STAGE 1: GENERATION =====
        self.update_state(
            state="STAGE_1_GENERATION",
            meta={
                "stage": "generation",
                "stage_number": 1,
                "progress": 0,
                "message": "Generating problems in parallel...",
            },
        )

        generator = ParallelProblemGenerator()

        try:
            problems = asyncio.run(
                generator.generate_parallel(prob_type, count_per_model)
            )
        finally:
            generator.shutdown()

        if not problems:
            raise RuntimeError("No problems generated successfully")

        logger.info(f"Stage 1 complete: {len(problems)} problems generated")

        self.update_state(
            state="STAGE_1_COMPLETE",
            meta={
                "stage": "generation",
                "stage_number": 1,
                "progress": 33,
                "message": f"Generated {len(problems)} problems",
                "problems_generated": len(problems),
            },
        )

        # ===== STAGE 2: RANKING =====
        self.update_state(
            state="STAGE_2_RANKING",
            meta={
                "stage": "ranking",
                "stage_number": 2,
                "progress": 33,
                "message": "Ranking problems using Borda Count + Bradley-Terry...",
            },
        )

        ranker = ProblemRanker()
        winner, ranking_details = ranker.rank_and_select(problems)

        logger.info(
            f"Stage 2 complete: Winner is {winner.get('generator', 'unknown')}"
        )

        self.update_state(
            state="STAGE_2_COMPLETE",
            meta={
                "stage": "ranking",
                "stage_number": 2,
                "progress": 66,
                "message": f"Winner: {winner.get('generator', 'unknown')}",
                "winner_generator": winner.get("generator"),
                "winner_score": ranking_details["winner"]["combined_score"],
            },
        )

        # ===== STAGE 3: VALIDATION =====
        self.update_state(
            state="STAGE_3_VALIDATION",
            meta={
                "stage": "validation",
                "stage_number": 3,
                "progress": 66,
                "message": "Validating winner against multiple models...",
            },
        )

        validator = MultiModelValidator()

        try:
            validation_result = asyncio.run(validator.validate_parallel(winner))
        finally:
            validator.shutdown()

        logger.info(
            f"Stage 3 complete: {validation_result['failed_models']}/{validation_result['total_models']} models failed"
        )

        # Determine final status
        if validation_result["passed"]:
            status = ProblemStatus.ACCEPTED
            message = (
                f"✅ Problem stumped {validation_result['failed_models']}/"
                f"{validation_result['total_models']} models!"
            )
        else:
            status = ProblemStatus.REJECTED
            message = "❌ Problem too easy - all models passed"

        self.update_state(
            state="STAGE_3_COMPLETE",
            meta={
                "stage": "validation",
                "stage_number": 3,
                "progress": 90,
                "message": message,
                "failed_models": validation_result["failed_models"],
                "total_models": validation_result["total_models"],
            },
        )

        # ===== SAVE TO DATABASE =====
        self.update_state(
            state="SAVING",
            meta={
                "stage": "saving",
                "stage_number": 4,
                "progress": 90,
                "message": "Saving problem to database...",
            },
        )

        problem_service = ProblemService()
        problem_id = problem_service.save_competitive_problem(
            winner=winner,
            ranking_details=ranking_details,
            validation_result=validation_result,
            status=status,
        )

        logger.info(f"Problem saved with ID: {problem_id}")

        # ===== COMPLETE =====
        result = {
            "status": "SUCCESS",
            "problem_id": problem_id,
            "problem_type": problem_type,
            "winner_generator": winner.get("generator"),
            "ranking_details": ranking_details,
            "validation_result": validation_result,
            "final_status": status.value,
            "message": message,
        }

        self.update_state(
            state="SUCCESS", meta={"progress": 100, "message": message, **result}
        )

        return result

    except ValueError as e:
        logger.error(f"Validation error: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e), "error_type": "ValueError", "progress": 0},
        )
        raise

    except RuntimeError as e:
        logger.error(f"Runtime error: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e), "error_type": "RuntimeError", "progress": 0},
        )
        raise

    except Exception as e:
        logger.error(f"Unexpected error in competitive generation: {e}", exc_info=True)
        self.update_state(
            state="FAILURE",
            meta={
                "error": str(e),
                "error_type": type(e).__name__,
                "progress": 0,
            },
        )
        raise


@shared_task(bind=True, name="competitive_tasks.batch_generate_competitive_problems")
def batch_generate_competitive_problems_task(
    self, problem_type: str, batch_size: int = 5, count_per_model: int = 1
) -> Dict[str, Any]:
    """
    Generate multiple competitive problems in batch.

    Args:
        problem_type: "code-generation" or "self-repair"
        batch_size: Number of problems to generate
        count_per_model: Problems per model per batch

    Returns:
        Dictionary with batch results
    """
    results = []
    successful = 0
    failed = 0

    for i in range(batch_size):
        self.update_state(
            state="BATCH_PROGRESS",
            meta={
                "batch_progress": i / batch_size * 100,
                "current": i + 1,
                "total": batch_size,
                "successful": successful,
                "failed": failed,
            },
        )

        try:
            result = generate_competitive_problem_task(problem_type, count_per_model)
            results.append(result)
            successful += 1
        except Exception as e:
            logger.error(f"Batch item {i+1} failed: {e}")
            results.append({"status": "FAILED", "error": str(e)})
            failed += 1

    return {
        "status": "COMPLETE",
        "batch_size": batch_size,
        "successful": successful,
        "failed": failed,
        "results": results,
    }

