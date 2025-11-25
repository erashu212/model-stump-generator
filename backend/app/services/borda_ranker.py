"""
Borda Count ranking method for problem selection.

The Borda Count is a voting system where each voter ranks candidates,
and points are assigned based on position (1st = n points, 2nd = n-1, etc.).

We use it to aggregate rankings across multiple quality metrics.
"""

import logging
from typing import List, Dict, Any, Tuple


logger = logging.getLogger(__name__)


class BordaRanker:
    """Rank problems using Borda Count method."""

    def rank(
        self, problems: List[Dict[str, Any]], metrics: List[Dict[str, float]]
    ) -> List[Tuple[Dict[str, Any], float]]:
        """
        Rank problems using Borda Count aggregation.

        For each metric, problems are ranked and assigned points:
        - 1st place: n points
        - 2nd place: n-1 points
        - ...
        - Last place: 1 point

        Total Borda score is the sum across all metrics.

        Args:
            problems: List of problem dictionaries
            metrics: List of metric dictionaries (same order as problems)

        Returns:
            List of (problem, borda_score) tuples, sorted by score descending

        Raises:
            ValueError: If problems and metrics have different lengths
        """
        if len(problems) != len(metrics):
            raise ValueError(
                f"Problems ({len(problems)}) and metrics ({len(metrics)}) "
                "must have the same length"
            )

        if not problems:
            return []

        n = len(problems)

        logger.info(f"Borda ranking {n} problems across multiple metrics")

        # Get all metric names (excluding overall_score to avoid double-counting)
        metric_names = [
            name for name in metrics[0].keys() if name != "overall_score"
        ]

        logger.info(f"Using metrics: {metric_names}")

        # Initialize Borda scores
        borda_scores = [0.0] * n

        # For each metric, rank problems and assign points
        for metric_name in metric_names:
            # Create list of (problem_index, metric_value)
            metric_values = [(i, metrics[i][metric_name]) for i in range(n)]

            # Sort by metric value (descending - higher is better)
            metric_values.sort(key=lambda x: x[1], reverse=True)

            # Assign Borda points based on rank
            for rank, (problem_idx, metric_value) in enumerate(metric_values):
                points = n - rank  # 1st = n, 2nd = n-1, ..., last = 1
                borda_scores[problem_idx] += points

                logger.debug(
                    f"Metric {metric_name}: Problem {problem_idx} "
                    f"ranked #{rank+1} with value {metric_value:.2f}, "
                    f"awarded {points} points"
                )

        # Combine problems with their Borda scores
        ranked = [(problems[i], borda_scores[i]) for i in range(n)]

        # Sort by Borda score (descending)
        ranked.sort(key=lambda x: x[1], reverse=True)

        logger.info(
            f"Borda ranking complete. Winner: {ranked[0][0].get('generator', 'unknown')} "
            f"with score {ranked[0][1]}"
        )

        # Log full ranking
        for i, (problem, score) in enumerate(ranked):
            logger.info(
                f"  #{i+1}: {problem.get('generator', 'unknown')} "
                f"(Borda score: {score})"
            )

        return ranked

    def get_detailed_ranking(
        self, problems: List[Dict[str, Any]], metrics: List[Dict[str, float]]
    ) -> Dict[str, Any]:
        """
        Get detailed ranking information including per-metric rankings.

        Args:
            problems: List of problem dictionaries
            metrics: List of metric dictionaries

        Returns:
            Dictionary with detailed ranking information
        """
        if len(problems) != len(metrics):
            raise ValueError("Problems and metrics must have the same length")

        if not problems:
            return {"rankings": [], "metric_rankings": {}}

        n = len(problems)
        metric_names = [
            name for name in metrics[0].keys() if name != "overall_score"
        ]

        # Get overall Borda ranking
        ranked = self.rank(problems, metrics)

        # Get per-metric rankings
        metric_rankings = {}

        for metric_name in metric_names:
            # Sort by this metric
            metric_values = [(i, metrics[i][metric_name]) for i in range(n)]
            metric_values.sort(key=lambda x: x[1], reverse=True)

            metric_rankings[metric_name] = [
                {
                    "generator": problems[idx].get("generator", "unknown"),
                    "value": value,
                    "rank": rank + 1,
                }
                for rank, (idx, value) in enumerate(metric_values)
            ]

        return {
            "rankings": [
                {
                    "generator": problem.get("generator", "unknown"),
                    "borda_score": score,
                    "rank": i + 1,
                    "metrics": metrics[problems.index(problem)],
                }
                for i, (problem, score) in enumerate(ranked)
            ],
            "metric_rankings": metric_rankings,
        }

