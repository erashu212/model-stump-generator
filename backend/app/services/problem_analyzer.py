"""
Problem quality analyzer using static code metrics.

This service analyzes generated problems using various metrics:
- Cyclomatic complexity
- Test diversity
- Edge case coverage
- Code quality (maintainability index)
- Problem clarity
"""

import ast
import logging
from typing import Dict, Any, List, Set
from radon.complexity import cc_visit
from radon.metrics import mi_visit


logger = logging.getLogger(__name__)


class ProblemAnalyzer:
    """Analyze problem quality using static metrics."""

    # Edge case keywords to detect
    EDGE_KEYWORDS = [
        "empty",
        "null",
        "none",
        "zero",
        "max",
        "min",
        "negative",
        "boundary",
        "edge",
        "corner",
        "limit",
        "overflow",
        "underflow",
    ]

    # Assertion methods to detect test diversity
    ASSERTION_METHODS = [
        "assertEqual",
        "assertNotEqual",
        "assertTrue",
        "assertFalse",
        "assertIn",
        "assertNotIn",
        "assertIsNone",
        "assertIsNotNone",
        "assertRaises",
        "assertGreater",
        "assertLess",
    ]

    def analyze(self, problem: Dict[str, Any]) -> Dict[str, float]:
        """
        Compute quality metrics for a problem.

        Args:
            problem: Problem dictionary with solution, tests, problem_statement

        Returns:
            Dictionary of metric scores (0-100 scale)
        """
        solution_code = problem.get("solution", "")
        test_code = problem.get("tests", "")
        problem_text = problem.get("problem_statement", "")

        metrics = {
            "complexity_score": self._complexity_score(solution_code),
            "test_diversity_score": self._test_diversity_score(test_code),
            "edge_case_score": self._edge_case_score(test_code),
            "code_quality_score": self._code_quality_score(solution_code),
            "clarity_score": self._clarity_score(problem_text),
        }

        # Calculate overall score (weighted average)
        metrics["overall_score"] = (
            metrics["complexity_score"] * 0.25
            + metrics["test_diversity_score"] * 0.25
            + metrics["edge_case_score"] * 0.20
            + metrics["code_quality_score"] * 0.15
            + metrics["clarity_score"] * 0.15
        )

        logger.info(
            f"Problem analysis complete: overall={metrics['overall_score']:.1f}, "
            f"complexity={metrics['complexity_score']:.1f}, "
            f"diversity={metrics['test_diversity_score']:.1f}"
        )

        return metrics

    def _complexity_score(self, code: str) -> float:
        """
        Measure cyclomatic complexity.

        Higher complexity = more challenging problem.
        Target range: 6-15 for optimal difficulty.

        Args:
            code: Source code to analyze

        Returns:
            Score from 0-100
        """
        if not code or not code.strip():
            return 0.0

        try:
            complexity_results = cc_visit(code)

            if not complexity_results:
                return 0.0

            # Calculate average complexity
            avg_complexity = sum(c.complexity for c in complexity_results) / len(
                complexity_results
            )

            # Normalize: 1-5 = easy, 6-10 = medium, 11-15 = hard, 16+ = very hard
            # Target: 6-15 range for optimal difficulty
            if 6 <= avg_complexity <= 15:
                # Perfect range
                return 100.0
            elif avg_complexity < 6:
                # Too simple - penalty
                return (avg_complexity / 6) * 70
            else:
                # Too complex - diminishing returns
                penalty = (avg_complexity - 15) * 3
                return max(0, 100 - penalty)

        except Exception as e:
            logger.warning(f"Complexity analysis failed: {e}")
            return 50.0  # Neutral score on error

    def _test_diversity_score(self, test_code: str) -> float:
        """
        Measure test case diversity.

        Analyzes:
        - Number of test methods
        - Variety of assertion types
        - Test method naming patterns

        Args:
            test_code: Test code to analyze

        Returns:
            Score from 0-100
        """
        if not test_code or not test_code.strip():
            return 0.0

        try:
            tree = ast.parse(test_code)

            # Find all test methods
            test_methods = [
                node
                for node in ast.walk(tree)
                if isinstance(node, ast.FunctionDef)
                and node.name.startswith("test_")
            ]

            if not test_methods:
                return 0.0

            # Analyze assertion patterns
            assertion_types: Set[str] = set()
            for method in test_methods:
                for node in ast.walk(method):
                    if isinstance(node, ast.Call) and hasattr(node.func, "attr"):
                        attr = node.func.attr
                        if attr in self.ASSERTION_METHODS:
                            assertion_types.add(attr)

            # Score based on test count (10-20 ideal)
            test_count = len(test_methods)
            if 10 <= test_count <= 20:
                test_count_score = 100.0
            elif test_count < 10:
                test_count_score = (test_count / 10) * 100
            else:
                # Penalty for too many tests
                test_count_score = max(0, 100 - (test_count - 20) * 2)

            # Score based on assertion variety (5+ types ideal)
            assertion_count = len(assertion_types)
            if assertion_count >= 5:
                assertion_score = 100.0
            else:
                assertion_score = (assertion_count / 5) * 100

            # Weighted combination
            return test_count_score * 0.6 + assertion_score * 0.4

        except Exception as e:
            logger.warning(f"Test diversity analysis failed: {e}")
            return 50.0

    def _edge_case_score(self, test_code: str) -> float:
        """
        Detect edge case coverage.

        Looks for keywords indicating edge case testing:
        empty, null, zero, max, min, negative, boundary, etc.

        Args:
            test_code: Test code to analyze

        Returns:
            Score from 0-100
        """
        if not test_code or not test_code.strip():
            return 0.0

        test_lower = test_code.lower()

        # Count unique edge keywords found
        found_keywords = sum(1 for kw in self.EDGE_KEYWORDS if kw in test_lower)

        # Also check for test method names with edge case indicators
        try:
            tree = ast.parse(test_code)
            test_methods = [
                node.name.lower()
                for node in ast.walk(tree)
                if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
            ]

            # Bonus points for edge case test names
            edge_test_names = sum(
                1
                for name in test_methods
                if any(kw in name for kw in self.EDGE_KEYWORDS)
            )

            found_keywords += edge_test_names

        except Exception:
            pass

        # Score: 0-5 keywords = 0-100
        # More than 5 gives bonus up to 120, capped at 100
        score = min(100, (found_keywords / 5) * 100)

        return score

    def _code_quality_score(self, code: str) -> float:
        """
        Measure code maintainability index.

        MI ranges from 0-100 (higher = better).
        We want moderate complexity, so 40-80 is ideal.

        Args:
            code: Source code to analyze

        Returns:
            Score from 0-100
        """
        if not code or not code.strip():
            return 0.0

        try:
            mi_results = mi_visit(code, multi=True)

            if not mi_results:
                return 50.0  # Neutral score

            # Calculate average MI
            avg_mi = sum(m.mi for m in mi_results) / len(mi_results)

            # Normalize: 40-80 is ideal range
            if 40 <= avg_mi <= 80:
                return 100.0
            elif avg_mi < 40:
                # Too complex/unmaintainable
                return (avg_mi / 40) * 70
            else:
                # Too simple
                penalty = (avg_mi - 80) * 1.5
                return max(0, 100 - penalty)

        except Exception as e:
            logger.warning(f"Code quality analysis failed: {e}")
            return 50.0

    def _clarity_score(self, problem_text: str) -> float:
        """
        Measure problem statement clarity.

        Checks for:
        - Adequate description length
        - Function signature present
        - Examples provided
        - Constraints specified

        Args:
            problem_text: Problem statement text

        Returns:
            Score from 0-100
        """
        if not problem_text or not problem_text.strip():
            return 0.0

        problem_lower = problem_text.lower()

        # Component checks
        has_description = len(problem_text) > 100
        has_signature = "def " in problem_text
        has_examples = (
            "example" in problem_lower
            or "input:" in problem_lower
            or "output:" in problem_lower
        )
        has_constraints = (
            "constraint" in problem_lower
            or "note:" in problem_lower
            or "assume" in problem_lower
        )

        # Calculate component score
        components = [has_description, has_signature, has_examples, has_constraints]
        component_score = (sum(components) / len(components)) * 100

        # Length penalty/bonus
        word_count = len(problem_text.split())

        if word_count < 50:
            # Too short
            length_multiplier = 0.5
        elif word_count > 500:
            # Too long
            length_multiplier = 0.8
        elif 100 <= word_count <= 300:
            # Ideal length
            length_multiplier = 1.1
        else:
            length_multiplier = 1.0

        final_score = min(100, component_score * length_multiplier)

        return final_score

    def get_metric_descriptions(self) -> Dict[str, str]:
        """
        Get human-readable descriptions of each metric.

        Returns:
            Dictionary mapping metric names to descriptions
        """
        return {
            "complexity_score": "Cyclomatic complexity (6-15 ideal)",
            "test_diversity_score": "Test variety and coverage (10-20 tests, 5+ assertion types)",
            "edge_case_score": "Edge case coverage (empty, null, boundary, etc.)",
            "code_quality_score": "Maintainability index (40-80 ideal)",
            "clarity_score": "Problem statement clarity (signature, examples, constraints)",
            "overall_score": "Weighted average of all metrics",
        }

