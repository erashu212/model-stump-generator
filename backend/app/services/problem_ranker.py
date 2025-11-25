"""
Combined problem ranker using multiple ranking methods.

This service combines Borda Count and Bradley-Terry rankings to select
the best problem from a set of candidates.
"""

import logging
from typing import List, Dict, Any, Tuple

from app.services.problem_analyzer import ProblemAnalyzer
from app.services.borda_ranker import BordaRanker
from app.services.bradley_terry import BradleyTerryModel


logger = logging.getLogger(__name__)


class ProblemRanker:
    """Combine multiple ranking methods to select the best problem."""

    def __init__(
        self, borda_weight: float = 0.6, bradley_terry_weight: float = 0.4
    ):
        """
        Initialize problem ranker.

        Args:
            borda_weight: Weight for Borda Count ranking (default: 0.6)
            bradley_terry_weight: Weight for Bradley-Terry ranking (default: 0.4)
        """
        if not 0 <= borda_weight <= 1 or not 0 <= bradley_terry_weight <= 1:
            raise ValueError("Weights must be between 0 and 1")

        if abs(borda_weight + bradley_terry_weight - 1.0) > 1e-6:
            raise ValueError("Weights must sum to 1.0")

        self.borda_weight = borda_weight
        self.bradley_terry_weight = bradley_terry_weight

        self.analyzer = ProblemAnalyzer()
        self.borda = BordaRanker()
        self.bradley_terry = BradleyTerryModel()

        logger.info(
            f"ProblemRanker initialized with weights: "
            f"Borda={borda_weight}, BT={bradley_terry_weight}"
        )

    def rank_and_select(
        self, problems: List[Dict[str, Any]]
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Rank problems and select the winner.

        Process:
        1. Analyze all problems to compute quality metrics
        2. Rank using Borda Count
        3. Rank using Bradley-Terry model
        4. Combine rankings with weighted average
        5. Select winner

        Args:
            problems: List of problem dictionaries

        Returns:
            Tuple of (winner_problem, ranking_details)

        Raises:
            ValueError: If problems list is empty
        """
        if not problems:
            raise ValueError("Cannot rank empty problem list")

        logger.info(f"Starting ranking process for {len(problems)} problems")

        # Step 1: Analyze all problems
        logger.info("Step 1: Analyzing problems...")
        metrics = []
        for i, problem in enumerate(problems):
            logger.info(
                f"  Analyzing problem {i+1}/{len(problems)} "
                f"from {problem.get('generator', 'unknown')}"
            )
            metric = self.analyzer.analyze(problem)
            metrics.append(metric)

        # Step 2: Borda Count ranking
        logger.info("Step 2: Computing Borda Count rankings...")
        borda_ranked = self.borda.rank(problems, metrics)

        # Step 3: Bradley-Terry ranking
        logger.info("Step 3: Fitting Bradley-Terry model...")
        bt_theta = self.bradley_terry.fit(problems, metrics)
        bt_ranked = self.bradley_terry.rank(problems)

        # Step 4: Combine rankings
        logger.info("Step 4: Combining rankings...")
        final_scores = self._combine_rankings(
            problems, metrics, borda_ranked, bt_ranked
        )

        # Step 5: Select winner
        winner, winner_score, winner_metrics = final_scores[0]

        logger.info(
            f"Winner selected: {winner.get('generator', 'unknown')} "
            f"with combined score {winner_score:.3f}"
        )

        # Prepare detailed ranking information
        ranking_details = self._prepare_ranking_details(
            final_scores, borda_ranked, bt_ranked, metrics
        )

        return winner, ranking_details

    def _combine_rankings(
        self,
        problems: List[Dict[str, Any]],
        metrics: List[Dict[str, float]],
        borda_ranked: List[Tuple[Dict[str, Any], float]],
        bt_ranked: List[Tuple[Dict[str, Any], float]],
    ) -> List[Tuple[Dict[str, Any], float, Dict[str, float]]]:
        """
        Combine Borda and Bradley-Terry rankings.

        Args:
            problems: Original problem list
            metrics: Metrics for each problem
            borda_ranked: Borda Count rankings
            bt_ranked: Bradley-Terry rankings

        Returns:
            List of (problem, combined_score, metrics) tuples, sorted by score
        """
        # Normalize Borda scores to [0, 1]
        borda_scores = [score for _, score in borda_ranked]
        borda_max = max(borda_scores) if borda_scores else 1.0
        borda_min = min(borda_scores) if borda_scores else 0.0

        if borda_max > borda_min:
            borda_normalized = {
                id(p): (score - borda_min) / (borda_max - borda_min)
                for p, score in borda_ranked
            }
        else:
            # All scores equal
            borda_normalized = {id(p): 0.5 for p, _ in borda_ranked}

        # Normalize Bradley-Terry scores to [0, 1]
        bt_scores = [score for _, score in bt_ranked]
        bt_max = max(bt_scores) if bt_scores else 1.0
        bt_min = min(bt_scores) if bt_scores else 0.0

        if bt_max > bt_min:
            bt_normalized = {
                id(p): (score - bt_min) / (bt_max - bt_min) for p, score in bt_ranked
            }
        else:
            # All scores equal
            bt_normalized = {id(p): 0.5 for p, _ in bt_ranked}

        # Compute weighted combination
        final_scores = []
        for i, problem in enumerate(problems):
            pid = id(problem)
            combined_score = (
                self.borda_weight * borda_normalized[pid]
                + self.bradley_terry_weight * bt_normalized[pid]
            )
            final_scores.append((problem, combined_score, metrics[i]))

        # Sort by combined score (descending)
        final_scores.sort(key=lambda x: x[1], reverse=True)

        return final_scores

    def _prepare_ranking_details(
        self,
        final_scores: List[Tuple[Dict[str, Any], float, Dict[str, float]]],
        borda_ranked: List[Tuple[Dict[str, Any], float]],
        bt_ranked: List[Tuple[Dict[str, Any], float]],
        metrics: List[Dict[str, float]],
    ) -> Dict[str, Any]:
        """
        Prepare detailed ranking information for response.

        Args:
            final_scores: Combined rankings
            borda_ranked: Borda rankings
            bt_ranked: Bradley-Terry rankings
            metrics: Problem metrics

        Returns:
            Dictionary with detailed ranking information
        """
        winner, winner_score, winner_metrics = final_scores[0]

        # Create lookup dictionaries
        borda_lookup = {id(p): score for p, score in borda_ranked}
        bt_lookup = {id(p): score for p, score in bt_ranked}

        # Normalize scores for display
        borda_scores = list(borda_lookup.values())
        borda_max = max(borda_scores) if borda_scores else 1.0
        borda_min = min(borda_scores) if borda_scores else 0.0

        bt_scores = list(bt_lookup.values())
        bt_max = max(bt_scores) if bt_scores else 1.0
        bt_min = min(bt_scores) if bt_scores else 0.0

        all_rankings = []
        for i, (problem, combined_score, problem_metrics) in enumerate(final_scores):
            pid = id(problem)

            # Normalize for display
            if borda_max > borda_min:
                borda_norm = (borda_lookup[pid] - borda_min) / (borda_max - borda_min)
            else:
                borda_norm = 0.5

            if bt_max > bt_min:
                bt_norm = (bt_lookup[pid] - bt_min) / (bt_max - bt_min)
            else:
                bt_norm = 0.5

            all_rankings.append(
                {
                    "rank": i + 1,
                    "generator": problem.get("generator", "unknown"),
                    "generator_index": problem.get("generator_index", 0),
                    "combined_score": combined_score,
                    "borda_score": borda_norm,
                    "bradley_terry_score": bt_norm,
                    "metrics": problem_metrics,
                    "is_winner": i == 0,
                }
            )

        return {
            "winner": {
                "generator": winner.get("generator", "unknown"),
                "generator_index": winner.get("generator_index", 0),
                "combined_score": winner_score,
                "metrics": winner_metrics,
            },
            "ranking_method": {
                "borda_weight": self.borda_weight,
                "bradley_terry_weight": self.bradley_terry_weight,
            },
            "all_rankings": all_rankings,
            "metric_descriptions": self.analyzer.get_metric_descriptions(),
        }

    def rank_with_custom_weights(
        self,
        problems: List[Dict[str, Any]],
        borda_weight: float,
        bradley_terry_weight: float,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Rank problems with custom weights.

        Args:
            problems: List of problem dictionaries
            borda_weight: Weight for Borda Count
            bradley_terry_weight: Weight for Bradley-Terry

        Returns:
            Tuple of (winner_problem, ranking_details)
        """
        # Temporarily update weights
        original_borda = self.borda_weight
        original_bt = self.bradley_terry_weight

        self.borda_weight = borda_weight
        self.bradley_terry_weight = bradley_terry_weight

        try:
            result = self.rank_and_select(problems)
            return result
        finally:
            # Restore original weights
            self.borda_weight = original_borda
            self.bradley_terry_weight = original_bt

