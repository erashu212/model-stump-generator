"""
Multi-model validator for testing problems against multiple AI models.

This service validates problems in parallel against:
- Claude Sonnet 3.7
- DeepSeek R1
- Qwen 3 235B
- Nova Premier
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional
from concurrent.futures import ThreadPoolExecutor
from enum import Enum

from app.services.claude_service import ClaudeService
from app.config import settings


logger = logging.getLogger(__name__)


class MultiModelValidator:
    """Validate problems against multiple solver models in parallel."""

    def __init__(self):
        """
        Initialize multi-model validator from config.
        
        Reads VALIDATOR_MODELS from environment and initializes
        corresponding services.
        """
        validator_models = settings.get_validator_models()
        
        if not validator_models:
            raise ValueError(
                "No validator models configured. Please set VALIDATOR_MODELS in .env"
            )
        
        self.executor = ThreadPoolExecutor(max_workers=len(validator_models))
        
        # Initialize validators
        self.validators = {}
        
        for model_name in validator_models:
            try:
                # Determine provider from model name
                if "claude" in model_name.lower():
                    if settings.anthropic_api_key:
                        self.validators[model_name] = ClaudeService(model=model_name)
                    else:
                        logger.warning(
                            f"Skipping {model_name}: ANTHROPIC_API_KEY not set"
                        )
                
                # TODO: Add other model services when APIs are available
                # elif "deepseek" in model_name.lower():
                #     if settings.deepseek_api_key:
                #         self.validators[model_name] = DeepSeekService(model=model_name)
                # elif "qwen" in model_name.lower():
                #     if settings.qwen_api_key:
                #         self.validators[model_name] = QwenService(model=model_name)
                # elif "nova" in model_name.lower():
                #     if settings.nova_api_key:
                #         self.validators[model_name] = NovaService(model=model_name)
                else:
                    logger.warning(
                        f"Unknown validator model: {model_name}. "
                        "Supported: claude, deepseek, qwen, nova"
                    )
            
            except Exception as e:
                logger.error(f"Failed to initialize validator {model_name}: {e}")
        
        if not self.validators:
            raise ValueError(
                "No validators could be initialized. "
                "Check API keys and VALIDATOR_MODELS configuration"
            )
        
        logger.info(
            f"MultiModelValidator initialized with {len(self.validators)} models: "
            f"{list(self.validators.keys())}"
        )

    async def validate_parallel(
        self, problem: Dict[str, Any], timeout: int = 300
    ) -> Dict[str, Any]:
        """
        Validate problem against all models in parallel.

        Args:
            problem: Problem dictionary with solution, tests, etc.
            timeout: Timeout in seconds for each validation

        Returns:
            Dictionary with validation results:
            {
                "passed": bool,  # True if at least 1 model failed
                "failed_models": int,  # Count of models that failed
                "total_models": int,  # Total models tested
                "results": {
                    "model_name": {
                        "passed": bool,
                        "failed_tests": int,
                        "total_tests": int,
                        "execution_time": float,
                        "output": str,
                        "error": str (optional)
                    }
                }
            }
        """
        logger.info(
            f"Starting parallel validation against {len(self.validators)} models"
        )

        tasks = []
        for model_name, validator in self.validators.items():
            tasks.append(
                self._validate_with_model(model_name, validator, problem, timeout)
            )

        # Run all validations in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Aggregate results
        model_results = {}
        failed_count = 0
        passed_count = 0

        for model_name, result in zip(self.validators.keys(), results):
            if isinstance(result, Exception):
                logger.error(f"Validation with {model_name} raised exception: {result}")
                model_results[model_name] = {
                    "passed": False,
                    "failed_tests": 0,
                    "total_tests": 0,
                    "execution_time": 0.0,
                    "output": "",
                    "error": str(result),
                }
                failed_count += 1
            else:
                model_results[model_name] = result
                if result["passed"]:
                    passed_count += 1
                else:
                    failed_count += 1

        # Success criteria: at least 1 model failed
        validation_passed = failed_count >= 1

        logger.info(
            f"Parallel validation complete: "
            f"{failed_count} failed, {passed_count} passed out of {len(self.validators)}"
        )

        return {
            "passed": validation_passed,
            "failed_models": failed_count,
            "passed_models": passed_count,
            "total_models": len(self.validators),
            "results": model_results,
            "summary": self._generate_summary(model_results),
        }

    async def _validate_with_model(
        self,
        model_name: str,
        validator: Any,
        problem: Dict[str, Any],
        timeout: int,
    ) -> Dict[str, Any]:
        """
        Validate problem with a single model.

        Args:
            model_name: Name of the model
            validator: Validator service instance
            problem: Problem dictionary
            timeout: Timeout in seconds

        Returns:
            Validation result dictionary
        """
        logger.info(f"Starting validation with {model_name}")

        try:
            loop = asyncio.get_event_loop()

            # Run validation with timeout
            result = await asyncio.wait_for(
                loop.run_in_executor(
                    self.executor, validator.validate_problem, problem
                ),
                timeout=timeout,
            )

            logger.info(
                f"Validation with {model_name} complete: "
                f"{'PASSED' if result['passed'] else 'FAILED'}"
            )

            return result

        except asyncio.TimeoutError:
            logger.error(f"Validation with {model_name} timed out after {timeout}s")
            return {
                "passed": False,
                "failed_tests": 0,
                "total_tests": 0,
                "execution_time": timeout,
                "output": "",
                "error": f"Validation timed out after {timeout} seconds",
            }

        except Exception as e:
            logger.error(f"Validation with {model_name} failed: {e}")
            return {
                "passed": False,
                "failed_tests": 0,
                "total_tests": 0,
                "execution_time": 0.0,
                "output": "",
                "error": str(e),
            }

    def _generate_summary(self, model_results: Dict[str, Dict[str, Any]]) -> str:
        """
        Generate human-readable summary of validation results.

        Args:
            model_results: Dictionary of model results

        Returns:
            Summary string
        """
        lines = []

        for model_name, result in model_results.items():
            if result.get("error"):
                lines.append(f"❌ {model_name}: ERROR - {result['error']}")
            elif result["passed"]:
                lines.append(
                    f"✅ {model_name}: PASSED "
                    f"({result['total_tests']} tests, "
                    f"{result['execution_time']:.2f}s)"
                )
            else:
                lines.append(
                    f"❌ {model_name}: FAILED "
                    f"({result['failed_tests']}/{result['total_tests']} tests failed, "
                    f"{result['execution_time']:.2f}s)"
                )

        return "\n".join(lines)

    def shutdown(self):
        """Shutdown the executor gracefully."""
        logger.info("Shutting down multi-model validator executor")
        self.executor.shutdown(wait=True)

