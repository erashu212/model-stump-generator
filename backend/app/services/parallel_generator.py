"""
Parallel problem generator using multiple AI models.

This service generates problems using both Gemini and Claude Opus
in parallel, allowing for competitive selection of the best problem.
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor
from enum import Enum

from app.services.gemini_service import GeminiService
from app.services.claude_service import ClaudeService
from app.config import settings


logger = logging.getLogger(__name__)


class ProblemType(str, Enum):
    """Problem type enumeration."""

    CODE_GENERATION = "code-generation"
    SELF_REPAIR = "self-repair"


class ParallelProblemGenerator:
    """Generate problems using multiple AI models in parallel."""

    def __init__(self):
        """Initialize parallel generator with multiple AI services from config."""
        self.generators = {}
        self.executor = ThreadPoolExecutor(max_workers=8)
        
        # Parse generator models from config
        generator_models = settings.get_generator_models()
        
        logger.info(f"Initializing generators: {generator_models}")
        
        for provider, model_name in generator_models:
            if provider == "gemini" and settings.gemini_api_key:
                self.generators[model_name] = ("gemini", GeminiService(model=model_name))
            elif provider == "claude" and settings.anthropic_api_key:
                self.generators[model_name] = ("claude", ClaudeService(model=model_name))
            else:
                logger.warning(
                    f"Skipping generator {model_name}: missing API key for {provider}"
                )
        
        if not self.generators:
            raise ValueError(
                "No generators configured. Please set PROBLEM_GENERATOR_MODELS "
                "and corresponding API keys in .env"
            )

    async def generate_parallel(
        self,
        problem_type: ProblemType,
        count_per_model: int = 1,
    ) -> List[Dict[str, Any]]:
        """
        Generate problems from multiple models in parallel.

        Args:
            problem_type: Type of problem to generate
            count_per_model: Number of problems to generate per model

        Returns:
            List of problem dictionaries with metadata

        Raises:
            ValueError: If invalid problem type
        """
        if problem_type not in [ProblemType.CODE_GENERATION, ProblemType.SELF_REPAIR]:
            raise ValueError(f"Invalid problem type: {problem_type}")

        logger.info(
            f"Starting parallel generation: {problem_type}, "
            f"{count_per_model} per model, "
            f"generators: {list(self.generators.keys())}"
        )

        tasks = []

        # Create tasks for each configured generator
        for model_name, (provider, service) in self.generators.items():
            for i in range(count_per_model):
                tasks.append(
                    self._generate_with_service(
                        problem_type, model_name, provider, service, i
                    )
                )

        # Run all tasks in parallel
        logger.info(f"Running {len(tasks)} generation tasks in parallel")
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Filter out failures and log them
        problems = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Generation task {i} failed: {result}")
                continue

            if result and isinstance(result, dict):
                problems.append(result)
            else:
                logger.warning(f"Generation task {i} returned invalid result")

        logger.info(
            f"Parallel generation complete: {len(problems)}/{len(tasks)} successful"
        )

        if not problems:
            raise RuntimeError("All generation tasks failed")

        return problems

    async def _generate_with_service(
        self,
        problem_type: ProblemType,
        model_name: str,
        provider: str,
        service: Any,
        index: int,
    ) -> Dict[str, Any]:
        """
        Generate a problem using any AI service.

        Args:
            problem_type: Type of problem to generate
            model_name: Name of the model
            provider: Provider name (gemini, claude, openai)
            service: Service instance
            index: Index of this generation task

        Returns:
            Problem dictionary with metadata
        """
        logger.info(f"{model_name} generation {index} started: {problem_type}")

        try:
            loop = asyncio.get_event_loop()

            if problem_type == ProblemType.CODE_GENERATION:
                result = await loop.run_in_executor(
                    self.executor, service.generate_code_generation_problem
                )
            else:
                result = await loop.run_in_executor(
                    self.executor, service.generate_self_repair_problem
                )

            logger.info(f"{model_name} generation {index} completed successfully")

            return {
                "generator": model_name,
                "generator_provider": provider,
                "generator_index": index,
                "problem_type": problem_type.value,
                **result,
            }

        except Exception as e:
            logger.error(f"{model_name} generation {index} failed: {e}")
            raise RuntimeError(f"{model_name} generation failed: {e}")

    def shutdown(self):
        """Shutdown the executor gracefully."""
        logger.info("Shutting down parallel generator executor")
        self.executor.shutdown(wait=True)

