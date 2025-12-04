"""
LLM-based semantic validator for deep problem quality analysis.

This validator uses Gemini to perform semantic analysis similar to the
rainforest-livecode-bench requirements validation pipeline.

It checks:
1. PROMPT_CLARITY_AND_AMBIGUITY - Is the problem statement clear?
2. SOLUTION_COMPLETENESS - Is the algorithm correct?
3. TEST_COVERAGE - Do tests cover all edge cases?
4. ALGORITHMIC_SOUNDNESS - Is the approach valid?
"""

import json
import logging
from typing import Dict, Any, List, Tuple, Optional
import google.generativeai as genai
from app.config import settings

logger = logging.getLogger(__name__)


class SemanticValidator:
    """LLM-based semantic validator for deep problem analysis."""
    
    def __init__(self):
        genai.configure(api_key=settings.gemini_api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
    
    async def validate_problem_semantically(
        self,
        problem_txt: str,
        main_py: str,
        test_py: str
    ) -> Tuple[bool, List[Dict[str, Any]], str]:
        """
        Perform deep semantic validation using LLM.
        
        Returns:
            Tuple of (is_valid, issues, detailed_report)
        """
        issues = []
        
        # Run all semantic checks
        clarity_issues = await self._check_prompt_clarity(problem_txt)
        issues.extend(clarity_issues)
        
        solution_issues = await self._check_solution_correctness(problem_txt, main_py)
        issues.extend(solution_issues)
        
        test_issues = await self._check_test_completeness(problem_txt, test_py)
        issues.extend(test_issues)
        
        # Generate detailed report
        report = self._format_semantic_report(issues)
        
        # Determine if valid (no critical issues)
        critical_issues = [i for i in issues if i.get('severity') == 'critical']
        is_valid = len(critical_issues) == 0
        
        return is_valid, issues, report
    
    async def _check_prompt_clarity(self, problem_txt: str) -> List[Dict[str, Any]]:
        """Check for ambiguity and clarity issues in problem statement."""
        issues = []
        
        prompt = f"""Analyze this competitive programming problem for CLARITY and AMBIGUITY issues.

PROBLEM STATEMENT:
{problem_txt}

=== REQUIRED SPECIFICATIONS (LiveCodeBench) ===

Check that the problem EXPLICITLY specifies:

1. **CLEAR OBJECTIVE** - Does it state EXACTLY what to return?
   - Avoid vague words: "minimum", "optimal", "best" without clear definition
   - Must say exactly WHAT is being minimized/maximized/counted

2. **INPUT CONSTRAINTS** - Are ALL parameter ranges specified?
   - n ≤ ?, array length ≤ ?, value ranges?
   - Missing constraints = CRITICAL issue

3. **DATA STRUCTURE GUARANTEES** - For graphs/arrays/etc:
   - Self-loops? Parallel edges? Duplicates?
   - Sorted? Distinct? Connected?

4. **EDGE CASE BEHAVIORS** - What happens when:
   - Input is empty?
   - No valid solution exists?
   - Multiple valid answers?

5. **OPERATION SEMANTICS** (if applicable):
   - What if adding existing element?
   - What if querying non-existent element?
   - Are queries on valid indices only?

6. **TIE-BREAKING RULES** - If multiple answers possible:
   - How to break ties?
   - Any valid? Lexicographically smallest? Sum-minimal?

=== COMMON AMBIGUITIES ===

- "Per trip" vs "per passenger" vs "total"
- Bidirectional vs unidirectional
- Inclusive vs exclusive ranges
- 0-indexed vs 1-indexed
- "minimum cost" (of what exactly?)

Respond in JSON format:
{{
    "is_clear": true/false,
    "has_constraints": true/false,
    "has_edge_case_specs": true/false,
    "issues": [
        {{
            "type": "ambiguity" | "missing_constraint" | "missing_edge_case" | "unclear_objective" | "missing_guarantee",
            "severity": "critical" | "warning",
            "description": "Specific issue description",
            "suggestion": "How to fix it"
        }}
    ]
}}

BE VERY STRICT:
- Missing constraints = CRITICAL
- Unclear objective = CRITICAL
- Missing edge case behavior = WARNING
- Missing data structure guarantees = WARNING"""

        try:
            response = self.model.generate_content(prompt)
            text = response.text.strip()
            
            # Extract JSON from response
            if '```json' in text:
                text = text.split('```json')[1].split('```')[0]
            elif '```' in text:
                text = text.split('```')[1].split('```')[0]
            
            result = json.loads(text)
            
            # Check for missing constraints (CRITICAL for LiveCodeBench)
            if not result.get('has_constraints', True):
                issues.append({
                    'category': 'PROMPT_CLARITY_AND_AMBIGUITY',
                    'severity': 'critical',
                    'message': 'Missing input constraints. Must specify ranges for all parameters (n ≤ ?, array length ≤ ?, value ranges).',
                    'suggestion': 'Add Constraints section with explicit bounds',
                    'type': 'missing_constraint'
                })
            
            # Check for missing edge case specs
            if not result.get('has_edge_case_specs', True):
                issues.append({
                    'category': 'PROMPT_CLARITY_AND_AMBIGUITY',
                    'severity': 'warning',
                    'message': 'Missing edge case specifications. Should clarify behavior for empty input, no solution, multiple answers.',
                    'suggestion': 'Add explicit edge case handling rules',
                    'type': 'missing_edge_case'
                })
            
            for issue in result.get('issues', []):
                issues.append({
                    'category': 'PROMPT_CLARITY_AND_AMBIGUITY',
                    'severity': issue.get('severity', 'warning'),
                    'message': issue.get('description', 'Clarity issue detected'),
                    'suggestion': issue.get('suggestion', ''),
                    'type': issue.get('type', 'ambiguity')
                })
                
        except Exception as e:
            logger.warning(f"Clarity check failed: {e}")
        
        return issues
    
    async def _check_solution_correctness(self, problem_txt: str, main_py: str) -> List[Dict[str, Any]]:
        """Check if the solution algorithm is correct, complete, and efficient."""
        issues = []
        
        prompt = f"""Analyze this solution for ALGORITHMIC CORRECTNESS, COMPLETENESS, and EFFICIENCY.

PROBLEM:
{problem_txt}

SOLUTION:
```python
{main_py}
```

Check for these CRITICAL issues:

=== CORRECTNESS ===
1. Logic bugs that would cause wrong answers
2. Edge cases not handled (empty input, single element, max values)
3. Off-by-one errors
4. Integer overflow potential
5. Incorrect algorithm choice
6. Missing base cases
7. Incorrect data structure usage
8. For graph/flow problems: cross-flow mixing, capacity violations
9. For DP: incorrect state transitions, missing states

=== COMPLETENESS (LiveCodeBench Critical) ===
10. Does solution handle ALL valid inputs? (not just special cases like adjacent pairs)
11. Does solution consider ALL valid combinations/pairs? (not just a subset)
12. Missing problem space coverage (e.g., only handling adjacent elements when non-adjacent are valid)

=== EFFICIENCY (LiveCodeBench Critical) ===
13. Time complexity: Is it polynomial O(n^k)? Or exponential O(2^n)?
14. If using recursion/backtracking: Is there memoization?
15. Will solution timeout on n=1000? (Must complete in <30 seconds)
16. Using brute force when DP/greedy/efficient algorithm exists?

Respond in JSON format:
{{
    "is_correct": true/false,
    "time_complexity": "O(n)", "O(n^2)", "O(n log n)", "O(2^n)", etc.,
    "is_polynomial": true/false,
    "completeness_score": 0-100,
    "issues": [
        {{
            "type": "logic_bug" | "edge_case" | "overflow" | "algorithm_error" | "exponential_complexity" | "incomplete_coverage" | "missing_memoization",
            "severity": "critical" | "warning",
            "description": "Specific issue description",
            "location": "Which part of code",
            "fix": "How to fix it"
        }}
    ]
}}

BE VERY STRICT:
- Exponential complexity without justification = CRITICAL
- Incomplete input coverage = CRITICAL  
- Missing valid cases (e.g., only adjacent pairs) = CRITICAL
- Backtracking without memoization on large input = CRITICAL"""

        try:
            response = self.model.generate_content(prompt)
            text = response.text.strip()
            
            if '```json' in text:
                text = text.split('```json')[1].split('```')[0]
            elif '```' in text:
                text = text.split('```')[1].split('```')[0]
            
            result = json.loads(text)
            
            # Check for exponential complexity (CRITICAL for LiveCodeBench)
            if not result.get('is_polynomial', True):
                complexity = result.get('time_complexity', 'unknown')
                issues.append({
                    'category': 'SOLUTION_COMPLETENESS',
                    'severity': 'critical',
                    'message': f'Exponential time complexity detected: {complexity}. Must be polynomial.',
                    'location': 'Algorithm',
                    'fix': 'Use DP, memoization, or polynomial algorithm instead of brute force.',
                    'type': 'exponential_complexity'
                })
            
            # Check completeness score
            completeness = result.get('completeness_score', 100)
            if completeness < 80:
                issues.append({
                    'category': 'SOLUTION_COMPLETENESS',
                    'severity': 'critical' if completeness < 60 else 'warning',
                    'message': f'Solution completeness: {completeness}/100. May not cover all valid inputs.',
                    'location': 'Algorithm',
                    'fix': 'Ensure solution handles ALL valid inputs, not just special cases.',
                    'type': 'incomplete_coverage'
                })
            
            # Add specific issues
            if not result.get('is_correct', True):
                for issue in result.get('issues', []):
                    issues.append({
                        'category': 'SOLUTION_COMPLETENESS',
                        'severity': issue.get('severity', 'critical'),
                        'message': issue.get('description', 'Solution correctness issue'),
                        'location': issue.get('location', ''),
                        'fix': issue.get('fix', ''),
                        'type': issue.get('type', 'logic_bug')
                    })
                    
        except Exception as e:
            logger.warning(f"Solution check failed: {e}")
        
        return issues
    
    async def _check_test_completeness(self, problem_txt: str, test_py: str) -> List[Dict[str, Any]]:
        """Check if tests cover all important cases."""
        issues = []
        
        prompt = f"""Analyze these test cases for COMPLETENESS.

PROBLEM:
{problem_txt}

TESTS:
```python
{test_py}
```

Check for:
1. Missing edge cases (empty, single, max size)
2. Missing boundary tests (min/max values)
3. Missing negative number tests (if applicable)
4. Missing duplicate handling tests
5. Missing stress tests (large inputs)
6. Tests that don't actually test the core algorithm
7. Redundant tests (testing same thing multiple times)
8. Missing tests for each constraint mentioned in problem

Respond in JSON format:
{{
    "is_complete": true/false,
    "coverage_score": 0-100,
    "issues": [
        {{
            "type": "missing_edge_case" | "missing_boundary" | "missing_stress" | "redundant",
            "severity": "critical" | "warning",
            "description": "What's missing",
            "suggestion": "Test case to add"
        }}
    ]
}}

Tests should be diverse and cover all problem aspects."""

        try:
            response = self.model.generate_content(prompt)
            text = response.text.strip()
            
            if '```json' in text:
                text = text.split('```json')[1].split('```')[0]
            elif '```' in text:
                text = text.split('```')[1].split('```')[0]
            
            result = json.loads(text)
            
            coverage = result.get('coverage_score', 100)
            if coverage < 80:
                issues.append({
                    'category': 'TEST_COVERAGE',
                    'severity': 'warning' if coverage >= 60 else 'critical',
                    'message': f'Test coverage score: {coverage}/100. Tests may not cover all cases.',
                    'type': 'coverage'
                })
            
            for issue in result.get('issues', []):
                issues.append({
                    'category': 'TEST_COVERAGE',
                    'severity': issue.get('severity', 'warning'),
                    'message': issue.get('description', 'Test coverage issue'),
                    'suggestion': issue.get('suggestion', ''),
                    'type': issue.get('type', 'missing_edge_case')
                })
                    
        except Exception as e:
            logger.warning(f"Test check failed: {e}")
        
        return issues
    
    def _format_semantic_report(self, issues: List[Dict[str, Any]]) -> str:
        """Format semantic validation issues into a detailed report."""
        if not issues:
            return "✅ Semantic validation passed - no issues found."
        
        report = ["🔍 SEMANTIC VALIDATION REPORT\n"]
        report.append("=" * 50)
        
        # Group by category
        categories = {}
        for issue in issues:
            cat = issue.get('category', 'OTHER')
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(issue)
        
        for category, cat_issues in categories.items():
            critical = [i for i in cat_issues if i.get('severity') == 'critical']
            warnings = [i for i in cat_issues if i.get('severity') == 'warning']
            
            status = "❌" if critical else "⚠️" if warnings else "✅"
            report.append(f"\n{status} {category}:")
            
            for issue in cat_issues:
                severity_icon = "🔴" if issue.get('severity') == 'critical' else "🟡"
                report.append(f"  {severity_icon} {issue.get('message', 'Issue detected')}")
                
                if issue.get('suggestion'):
                    report.append(f"     💡 Suggestion: {issue['suggestion']}")
                if issue.get('fix'):
                    report.append(f"     🔧 Fix: {issue['fix']}")
                if issue.get('location'):
                    report.append(f"     📍 Location: {issue['location']}")
        
        report.append("\n" + "=" * 50)
        
        critical_count = len([i for i in issues if i.get('severity') == 'critical'])
        warning_count = len([i for i in issues if i.get('severity') == 'warning'])
        
        if critical_count > 0:
            report.append(f"\n❌ FAILED: {critical_count} critical issue(s), {warning_count} warning(s)")
        else:
            report.append(f"\n⚠️ PASSED with {warning_count} warning(s)")
        
        return "\n".join(report)


# Singleton instance
semantic_validator = SemanticValidator()

