"""
Problem quality validator service.

Validates generated problems against LiveCodeBench requirements before acceptance.
"""

import re
from typing import Dict, Any, List, Tuple
from pathlib import Path


class ProblemValidator:
    """Validates problem quality against requirements."""
    
    def __init__(self):
        self.validation_results = []
    
    def validate_problem(self, problem_txt: str, main_py: str, test_py: str) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Validate a problem against all quality requirements.
        
        Args:
            problem_txt: Problem statement
            main_py: Solution code
            test_py: Test code
            
        Returns:
            Tuple of (is_valid, validation_issues)
        """
        issues = []
        
        # 1. Check for type annotations in function signature
        issues.extend(self._check_type_annotations(problem_txt, main_py))
        
        # 2. Check for example test cases in problem statement
        issues.extend(self._check_example_test_cases(problem_txt))
        
        # 3. Check for ambiguity issues
        issues.extend(self._check_ambiguity(problem_txt))
        
        # 4. Check for artificial complexity
        issues.extend(self._check_artificial_complexity(problem_txt))
        
        # 5. Check test case count
        issues.extend(self._check_test_count(test_py))
        
        # 6. Check for named parameters
        issues.extend(self._check_named_parameters(main_py))
        
        # 7. Check for empty/placeholder test cases
        issues.extend(self._check_empty_tests(test_py))
        
        # 8. Check for module-level side effects (sys.setrecursionlimit, etc.)
        issues.extend(self._check_side_effects(main_py))
        
        # 9. Check for function signature in problem statement
        issues.extend(self._check_function_signature_in_problem(problem_txt))
        
        # Determine if valid (no critical issues)
        critical_issues = [i for i in issues if i['severity'] == 'critical']
        is_valid = len(critical_issues) == 0
        
        return is_valid, issues
    
    def _check_type_annotations(self, problem_txt: str, main_py: str) -> List[Dict[str, Any]]:
        """Check if function has proper type annotations."""
        issues = []
        
        # Check for type hints in solution
        if not re.search(r'def\s+solve\s*\([^)]*:\s*\w+', main_py):
            issues.append({
                'severity': 'critical',
                'category': 'FUNCTION_SIGNATURE_CLARITY',
                'message': 'Function signature missing type annotations. Must use: def solve(*, param: Type) -> ReturnType:'
            })
        
        # Check for named parameters (*)
        if not re.search(r'def\s+solve\s*\(\s*\*\s*,', main_py):
            issues.append({
                'severity': 'critical',
                'category': 'NAMED_PARAMETERS',
                'message': 'Function must use named parameters only: def solve(*, ...)'
            })
        
        return issues
    
    def _check_example_test_cases(self, problem_txt: str) -> List[Dict[str, Any]]:
        """Check if problem statement includes example test cases."""
        issues = []
        
        # Look for assert statements or example sections
        has_examples = (
            'assert solve(' in problem_txt.lower() or
            'example' in problem_txt.lower() or
            '>>>' in problem_txt
        )
        
        if not has_examples:
            issues.append({
                'severity': 'warning',
                'category': 'SUBSET_TEST_CASES_ONLY',
                'message': 'Problem statement should include 2-3 example test cases with expected outputs'
            })
        
        # Count examples
        example_count = len(re.findall(r'assert\s+solve\(', problem_txt, re.IGNORECASE))
        if example_count < 2:
            issues.append({
                'severity': 'warning',
                'category': 'SUBSET_TEST_CASES_ONLY',
                'message': f'Found {example_count} example(s), should have at least 2-3 examples'
            })
        
        return issues
    
    def _check_ambiguity(self, problem_txt: str) -> List[Dict[str, Any]]:
        """Check for ambiguous problem statements."""
        issues = []
        
        # Check for common ambiguity keywords
        ambiguous_phrases = [
            'may or may not',
            'could be',
            'might be',
            'possibly',
            'optionally'
        ]
        
        for phrase in ambiguous_phrases:
            if phrase in problem_txt.lower():
                issues.append({
                    'severity': 'warning',
                    'category': 'PROMPT_CLARITY_AND_AMBIGUITY',
                    'message': f'Potentially ambiguous phrase found: "{phrase}". Clarify the requirement.'
                })
        
        # Check for edge case clarifications
        edge_case_keywords = ['empty', 'zero', 'null', 'negative', 'duplicate']
        clarifications_found = sum(1 for keyword in edge_case_keywords if keyword in problem_txt.lower())
        
        if clarifications_found < 2:
            issues.append({
                'severity': 'warning',
                'category': 'PROMPT_CLARITY_AND_AMBIGUITY',
                'message': 'Problem should explicitly clarify edge cases (empty inputs, zeros, negatives, etc.)'
            })
        
        return issues
    
    def _check_artificial_complexity(self, problem_txt: str) -> List[Dict[str, Any]]:
        """Check if complexity is artificial (layered unrelated constraints)."""
        issues = []
        
        # Look for multiple unrelated mathematical operations
        math_operations = {
            'sum': r'\bsum\b',
            'product': r'\bproduct\b',
            'xor': r'\bxor\b',
            'and': r'\band\b.*bitwise',
            'or': r'\bor\b.*bitwise',
            'gcd': r'\bgcd\b',
            'lcm': r'\blcm\b',
            'prime': r'\bprime\b'
        }
        
        operations_found = []
        for op_name, pattern in math_operations.items():
            if re.search(pattern, problem_txt, re.IGNORECASE):
                operations_found.append(op_name)
        
        # If combining 3+ unrelated operations, flag as potentially artificial
        if len(operations_found) >= 3:
            issues.append({
                'severity': 'warning',
                'category': 'ALGORITHMIC_COMPLEXITY_SOURCE',
                'message': f'Problem combines multiple unrelated operations ({", ".join(operations_found)}). Ensure complexity is inherent, not artificial.'
            })
        
        return issues
    
    def _check_test_count(self, test_py: str) -> List[Dict[str, Any]]:
        """Check if there are 10-15 diverse test cases."""
        issues = []
        
        # Count test methods
        test_methods = re.findall(r'def\s+(test_\w+)\s*\(', test_py)
        test_count = len(test_methods)
        
        if test_count < 10:
            issues.append({
                'severity': 'critical',
                'category': 'TEST_COVERAGE',
                'message': f'Only {test_count} test cases found. Must have 10-15 diverse test cases.'
            })
        elif test_count > 15:
            issues.append({
                'severity': 'warning',
                'category': 'TEST_COVERAGE',
                'message': f'{test_count} test cases found. Recommended: 10-15 test cases.'
            })
        
        # Check for test diversity (different test names suggest different scenarios)
        unique_prefixes = set()
        for test_name in test_methods:
            # Extract prefix (e.g., "test_edge" from "test_edge_case_1")
            prefix = '_'.join(test_name.split('_')[:3])
            unique_prefixes.add(prefix)
        
        if len(unique_prefixes) < 5:
            issues.append({
                'severity': 'warning',
                'category': 'TEST_DIVERSITY',
                'message': f'Tests may not be diverse enough. Found {len(unique_prefixes)} unique test categories.'
            })
        
        return issues
    
    def _check_named_parameters(self, main_py: str) -> List[Dict[str, Any]]:
        """Check if function uses named parameters only."""
        issues = []
        
        # Extract function signature
        func_match = re.search(r'def\s+solve\s*\(([^)]+)\)', main_py)
        if func_match:
            params = func_match.group(1)
            
            # Check for * at the beginning
            if not params.strip().startswith('*'):
                issues.append({
                    'severity': 'critical',
                    'category': 'NAMED_PARAMETERS',
                    'message': 'Function must use named parameters only: def solve(*, param1: Type, ...)'
                })
            
            # Check for *args or **kwargs
            if '*args' in params or '**kwargs' in params:
                issues.append({
                    'severity': 'critical',
                    'category': 'NAMED_PARAMETERS',
                    'message': 'Function must not use *args or **kwargs. Use explicit named parameters only.'
                })
        
        return issues
    
    def format_validation_report(self, issues: List[Dict[str, Any]]) -> str:
        """Format validation issues into a readable report."""
        if not issues:
            return "✅ All validation checks passed!"
        
        report = ["⚠️  Validation Issues Found:\n"]
        
        # Group by severity
        critical = [i for i in issues if i['severity'] == 'critical']
        warnings = [i for i in issues if i['severity'] == 'warning']
        
        if critical:
            report.append("🔴 CRITICAL ISSUES (must fix):")
            for issue in critical:
                report.append(f"  - [{issue['category']}] {issue['message']}")
            report.append("")
        
        if warnings:
            report.append("⚠️  WARNINGS (should fix):")
            for issue in warnings:
                report.append(f"  - [{issue['category']}] {issue['message']}")
        
        return "\n".join(report)
    
    def _check_empty_tests(self, test_py: str) -> List[Dict[str, Any]]:
        """Check for empty or placeholder test cases."""
        issues = []
        
        # Find all test methods
        test_methods = re.findall(r'def (test_\w+)\(self\):(.*?)(?=def\s|\Z)', test_py, re.DOTALL)
        
        empty_tests = []
        for test_name, test_body in test_methods:
            # Check if test body only contains pass, comments, or whitespace
            # Remove comments and whitespace
            body_cleaned = re.sub(r'#.*', '', test_body)  # Remove comments
            body_cleaned = re.sub(r'\s+', '', body_cleaned)  # Remove whitespace
            
            # If only 'pass' remains, it's an empty test
            if body_cleaned == 'pass' or body_cleaned == '':
                empty_tests.append(test_name)
        
        if empty_tests:
            issues.append({
                "category": "Empty Test Cases",
                "severity": "critical",
                "message": f"Found {len(empty_tests)} empty test case(s) with only 'pass': {', '.join(empty_tests)}. All test cases must have actual assertions.",
                "requirement": "Test cases must contain actual assertions, not just 'pass' statements"
            })
        
        return issues
    
    def _check_side_effects(self, main_py: str) -> List[Dict[str, Any]]:
        """Check for module-level side effects that shouldn't be in solutions."""
        issues = []
        
        # Check for sys.setrecursionlimit at module level
        if re.search(r'^sys\.setrecursionlimit', main_py, re.MULTILINE):
            issues.append({
                "category": "Module-Level Side Effects",
                "severity": "critical",
                "message": "Found sys.setrecursionlimit() at module level. This causes side effects and should not be in the solution. If needed, it should be inside the function.",
                "requirement": "Solutions must not have module-level side effects"
            })
        
        # Check for other common side effects
        side_effect_patterns = [
            (r'^print\(', "print() statements at module level"),
            (r'^import\s+sys\s*\n\s*sys\.setrecursionlimit', "sys.setrecursionlimit at module level"),
        ]
        
        for pattern, desc in side_effect_patterns:
            if re.search(pattern, main_py, re.MULTILINE):
                issues.append({
                    "category": "Module-Level Side Effects",
                    "severity": "warning",
                    "message": f"Found {desc}. Solutions should be self-contained without side effects.",
                    "requirement": "Solutions must not have module-level side effects"
                })
        
        return issues
    
    def _check_function_signature_in_problem(self, problem_txt: str) -> List[Dict[str, Any]]:
        """Check if problem statement includes the function signature."""
        issues = []
        
        # Look for function signature pattern: def function_name(...):
        has_signature = bool(re.search(r'def\s+\w+\s*\([^)]*\)\s*:', problem_txt))
        
        if not has_signature:
            issues.append({
                "category": "Function Signature Missing",
                "severity": "critical",
                "message": "Problem statement must include the function signature (e.g., 'def solve(*, param: Type) -> ReturnType:')",
                "requirement": "Problem statement must show the exact function signature with type hints"
            })
        
        # Check if signature has type hints
        if has_signature:
            signature_match = re.search(r'def\s+\w+\s*\(([^)]*)\)\s*(?:->)?', problem_txt)
            if signature_match:
                params = signature_match.group(1)
                # Check if parameters have type annotations
                if params and ':' not in params:
                    issues.append({
                        "category": "Type Hints Missing in Signature",
                        "severity": "warning",
                        "message": "Function signature in problem statement should include type hints for all parameters",
                        "requirement": "Function signature must have complete type annotations"
                    })
        
        return issues


# Singleton instance
problem_validator = ProblemValidator()

