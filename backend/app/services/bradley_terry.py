"""
Bradley-Terry model for pairwise comparisons.

The Bradley-Terry model estimates the "skill" of each problem based on
pairwise comparisons. The probability that problem i beats problem j is:

    P(i beats j) = exp(θᵢ) / (exp(θᵢ) + exp(θⱼ))

where θᵢ and θⱼ are skill parameters estimated via maximum likelihood.
"""

import logging
import numpy as np
from scipy.optimize import minimize
from typing import List, Dict, Any, Tuple, Optional


logger = logging.getLogger(__name__)


class BradleyTerryModel:
    """
    Bradley-Terry model for ranking problems via pairwise comparisons.

    The model estimates skill parameters θ for each problem such that
    the probability of problem i beating problem j is proportional to
    exp(θᵢ) / (exp(θᵢ) + exp(θⱼ)).
    """

    def __init__(self):
        """Initialize Bradley-Terry model."""
        self.theta: Optional[np.ndarray] = None
        self.n_problems: int = 0

    def fit(
        self, problems: List[Dict[str, Any]], metrics: List[Dict[str, float]]
    ) -> np.ndarray:
        """
        Fit Bradley-Terry model using maximum likelihood estimation.

        Args:
            problems: List of problem dictionaries
            metrics: List of metric dictionaries (same order as problems)

        Returns:
            Skill parameters θ for each problem

        Raises:
            ValueError: If problems and metrics have different lengths
        """
        if len(problems) != len(metrics):
            raise ValueError(
                f"Problems ({len(problems)}) and metrics ({len(metrics)}) "
                "must have the same length"
            )

        if not problems:
            raise ValueError("Cannot fit model with empty problem list")

        self.n_problems = len(problems)

        logger.info(f"Fitting Bradley-Terry model for {self.n_problems} problems")

        # Create pairwise comparison matrix
        comparisons = self._create_comparison_matrix(metrics)

        logger.debug(f"Comparison matrix:\n{comparisons}")

        # Initial guess: all problems have equal skill
        theta_init = np.zeros(self.n_problems)

        # Optimize negative log-likelihood
        try:
            result = minimize(
                fun=self._neg_log_likelihood,
                x0=theta_init,
                args=(comparisons,),
                method="BFGS",
                options={"maxiter": 1000, "disp": False},
            )

            if not result.success:
                logger.warning(f"Optimization did not converge: {result.message}")

            self.theta = result.x

            # Normalize theta to have mean 0 for interpretability
            self.theta = self.theta - np.mean(self.theta)

            logger.info(
                f"Bradley-Terry fitting complete. "
                f"Theta range: [{self.theta.min():.3f}, {self.theta.max():.3f}]"
            )

            return self.theta

        except Exception as e:
            logger.error(f"Bradley-Terry fitting failed: {e}")
            # Fallback: use uniform skill
            self.theta = np.zeros(self.n_problems)
            return self.theta

    def _create_comparison_matrix(
        self, metrics: List[Dict[str, float]]
    ) -> np.ndarray:
        """
        Create pairwise comparison matrix from metrics.

        Problem i "beats" problem j if i has a higher average metric score.

        Args:
            metrics: List of metric dictionaries

        Returns:
            n x n comparison matrix where entry [i,j] = 1 if i beats j
        """
        n = len(metrics)
        comparisons = np.zeros((n, n))

        # Compute average scores (excluding overall_score to avoid double-counting)
        avg_scores = []
        for metric_dict in metrics:
            scores = [v for k, v in metric_dict.items() if k != "overall_score"]
            avg_scores.append(np.mean(scores) if scores else 0.0)

        # Fill comparison matrix
        for i in range(n):
            for j in range(n):
                if i != j:
                    if avg_scores[i] > avg_scores[j]:
                        comparisons[i][j] = 1.0
                    elif avg_scores[i] == avg_scores[j]:
                        # Tie - each wins with probability 0.5
                        comparisons[i][j] = 0.5

        return comparisons

    def _neg_log_likelihood(
        self, theta: np.ndarray, comparisons: np.ndarray
    ) -> float:
        """
        Compute negative log-likelihood for Bradley-Terry model.

        The log-likelihood is:
            L = Σᵢⱼ wᵢⱼ * log(P(i beats j))

        where wᵢⱼ is the number of times i beat j (from comparison matrix).

        Args:
            theta: Skill parameters
            comparisons: Pairwise comparison matrix

        Returns:
            Negative log-likelihood value
        """
        n = len(theta)
        log_likelihood = 0.0

        for i in range(n):
            for j in range(n):
                if i != j and comparisons[i][j] > 0:
                    # P(i beats j) = exp(θᵢ) / (exp(θᵢ) + exp(θⱼ))
                    # Use log-sum-exp trick for numerical stability
                    log_prob = theta[i] - np.logaddexp(theta[i], theta[j])
                    log_likelihood += comparisons[i][j] * log_prob

        return -log_likelihood

    def predict_win_probability(self, i: int, j: int) -> float:
        """
        Predict probability that problem i beats problem j.

        Args:
            i: Index of first problem
            j: Index of second problem

        Returns:
            Probability that i beats j (0-1)

        Raises:
            ValueError: If model not fitted or indices out of range
        """
        if self.theta is None:
            raise ValueError("Model not fitted yet. Call fit() first.")

        if not (0 <= i < self.n_problems and 0 <= j < self.n_problems):
            raise ValueError(
                f"Indices out of range. Must be in [0, {self.n_problems})"
            )

        if i == j:
            return 0.5  # Tie probability

        # P(i beats j) = exp(θᵢ) / (exp(θᵢ) + exp(θⱼ))
        # Use log-sum-exp for numerical stability
        log_prob = self.theta[i] - np.logaddexp(self.theta[i], self.theta[j])
        return np.exp(log_prob)

    def rank(
        self, problems: List[Dict[str, Any]]
    ) -> List[Tuple[Dict[str, Any], float]]:
        """
        Rank problems by their skill parameters.

        Higher θ = stronger problem.

        Args:
            problems: List of problem dictionaries

        Returns:
            List of (problem, theta) tuples, sorted by theta descending

        Raises:
            ValueError: If model not fitted or problem count mismatch
        """
        if self.theta is None:
            raise ValueError("Model not fitted yet. Call fit() first.")

        if len(problems) != self.n_problems:
            raise ValueError(
                f"Expected {self.n_problems} problems, got {len(problems)}"
            )

        ranked = [(problems[i], self.theta[i]) for i in range(self.n_problems)]
        ranked.sort(key=lambda x: x[1], reverse=True)

        logger.info(
            f"Bradley-Terry ranking complete. "
            f"Winner: {ranked[0][0].get('generator', 'unknown')} "
            f"with θ={ranked[0][1]:.3f}"
        )

        # Log full ranking
        for i, (problem, theta_val) in enumerate(ranked):
            logger.info(
                f"  #{i+1}: {problem.get('generator', 'unknown')} (θ={theta_val:.3f})"
            )

        return ranked

    def get_pairwise_probabilities(self) -> np.ndarray:
        """
        Get matrix of all pairwise win probabilities.

        Returns:
            n x n matrix where entry [i,j] = P(i beats j)

        Raises:
            ValueError: If model not fitted
        """
        if self.theta is None:
            raise ValueError("Model not fitted yet. Call fit() first.")

        n = self.n_problems
        probs = np.zeros((n, n))

        for i in range(n):
            for j in range(n):
                if i != j:
                    probs[i][j] = self.predict_win_probability(i, j)
                else:
                    probs[i][j] = 0.5  # Tie

        return probs

