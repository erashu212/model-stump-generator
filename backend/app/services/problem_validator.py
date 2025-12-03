"""
Problem quality validator service.

Validates generated problems against LiveCodeBench requirements before acceptance.
Uses AST parsing for robust code analysis instead of fragile regex patterns.
"""

import ast
import re
from typing import Dict, Any, List, Tuple, Optional
from pathlib import Path


class CodeAnalyzer(ast.NodeVisitor):
    """AST-based code analyzer for extracting function information."""
    
    def __init__(self):
        self.functions = []
        self.has_solve_function = False
        self.solve_signature = None
        self.solve_has_keyword_only = False
        self.solve_has_type_hints = False
        self.solve_return_type = None
        self.test_methods = []
        self.has_side_effects = False
        self.side_effect_details = []
    
    def visit_FunctionDef(self, node: ast.FunctionDef):
        """Visit function definitions."""
        func_info = {
            'name': node.name,
            'args': [],
            'has_type_hints': False,
            'has_keyword_only': False,
            'return_annotation': None,
            'body_has_pass_only': False,
            'lineno': node.lineno
        }
        
        # Check for keyword-only args (after *)
        if node.args.kwonlyargs:
            func_info['has_keyword_only'] = True
            for arg in node.args.kwonlyargs:
                func_info['args'].append({
                    'name': arg.arg,
                    'has_annotation': arg.annotation is not None
                })
                if arg.annotation:
                    func_info['has_type_hints'] = True
        
        # Check regular args
        for arg in node.args.args:
            func_info['args'].append({
                'name': arg.arg,
                'has_annotation': arg.annotation is not None
            })
            if arg.annotation:
                func_info['has_type_hints'] = True
        
        # Check return annotation
        if node.returns:
            func_info['return_annotation'] = ast.unparse(node.returns) if hasattr(ast, 'unparse') else str(node.returns)
            func_info['has_type_hints'] = True
        
        # Check if body is just 'pass'
        if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
            func_info['body_has_pass_only'] = True
        
        # Special handling for 'solve' function
        if node.name == 'solve':
            self.has_solve_function = True
            self.solve_signature = func_info
            self.solve_has_keyword_only = func_info['has_keyword_only']
            self.solve_has_type_hints = func_info['has_type_hints']
            self.solve_return_type = func_info['return_annotation']
        
        # Check for test methods
        if node.name.startswith('test_'):
            self.test_methods.append(func_info)
        
        self.functions.append(func_info)
        self.generic_visit(node)
    
    def visit_Call(self, node: ast.Call):
        """Check for side effects like sys.setrecursionlimit at module level."""
        if isinstance(node.func, ast.Attribute):
            if node.func.attr == 'setrecursionlimit':
                self.has_side_effects = True
                self.side_effect_details.append('sys.setrecursionlimit() at module level')
        self.generic_visit(node)
    
    def visit_Expr(self, node: ast.Expr):
        """Check for print statements at module level."""
        if isinstance(node.value, ast.Call):
            if isinstance(node.value.func, ast.Name) and node.value.func.id == 'print':
                self.has_side_effects = True
                self.side_effect_details.append('print() at module level')
        self.generic_visit(node)


def analyze_code(code: str) -> Optional[CodeAnalyzer]:
    """Parse and analyze Python code using AST."""
    try:
        tree = ast.parse(code)
        analyzer = CodeAnalyzer()
        analyzer.visit(tree)
        return analyzer
    except SyntaxError:
        return None


class ProblemValidator:
    """Validates problem quality against requirements."""
    
    def __init__(self):
        self.validation_results = []
    
    def validate_problem(self, problem_txt: str, main_py: str, test_py: str) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Validate a problem against all quality requirements.
        
        Uses AST parsing for robust code analysis.
        
        Args:
            problem_txt: Problem statement
            main_py: Solution code
            test_py: Test code
            
        Returns:
            Tuple of (is_valid, validation_issues)
        """
        issues = []
        
        # Parse code using AST for robust analysis
        solution_ast = analyze_code(main_py)
        test_ast = analyze_code(test_py)
        
        # 1. Check solution code using AST
        issues.extend(self._check_solution_ast(solution_ast, main_py))
        
        # 2. Check test code using AST
        issues.extend(self._check_test_ast(test_ast, test_py))
        
        # 3. Check for example test cases in problem statement
        issues.extend(self._check_example_test_cases(problem_txt))
        
        # 4. Check for ambiguity issues
        issues.extend(self._check_ambiguity(problem_txt))
        
        # 5. Check for artificial complexity
        issues.extend(self._check_artificial_complexity(problem_txt))
        
        # 6. Check for function signature in problem statement
        issues.extend(self._check_function_signature_in_problem(problem_txt))
        
        # 7. Check for stress tests
        issues.extend(self._check_stress_tests(test_py))
        
        # 8. Check for Format section
        issues.extend(self._check_format_section(problem_txt))
        
        # 9. Check for input/output examples
        issues.extend(self._check_io_examples(problem_txt))
        
        # 10. Check for proper constraints section
        issues.extend(self._check_constraints_section(problem_txt))
        
        # Determine if valid (no critical issues)
        critical_issues = [i for i in issues if i['severity'] == 'critical']
        is_valid = len(critical_issues) == 0
        
        return is_valid, issues
    
    def _check_solution_ast(self, analyzer: Optional[CodeAnalyzer], main_py: str) -> List[Dict[str, Any]]:
        """Check solution code using AST analysis."""
        issues = []
        
        if analyzer is None:
            issues.append({
                'severity': 'critical',
                'category': 'SYNTAX_ERROR',
                'message': 'Solution code has syntax errors and cannot be parsed'
            })
            return issues
        
        # Check for solve function
        if not analyzer.has_solve_function:
            issues.append({
                'severity': 'critical',
                'category': 'MISSING_SOLVE_FUNCTION',
                'message': 'Solution must define a function named "solve"'
            })
            return issues
        
        # Check for keyword-only parameters (*)
        if not analyzer.solve_has_keyword_only:
            issues.append({
                'severity': 'critical',
                'category': 'NAMED_PARAMETERS',
                'message': 'Function must use keyword-only parameters: def solve(*, param: Type)'
            })
        
        # Check for type hints
        if not analyzer.solve_has_type_hints:
            issues.append({
                'severity': 'critical',
                'category': 'TYPE_HINTS_MISSING',
                'message': 'Function must have type annotations for parameters and return type'
            })
        
        # Check for side effects
        if analyzer.has_side_effects:
            for detail in analyzer.side_effect_details:
                issues.append({
                    'severity': 'critical',
                    'category': 'MODULE_SIDE_EFFECTS',
                    'message': f'Found side effect: {detail}. Move inside function or remove.'
                })
        
        return issues
    
    def _check_test_ast(self, analyzer: Optional[CodeAnalyzer], test_py: str) -> List[Dict[str, Any]]:
        """Check test code using AST analysis."""
        issues = []
        
        if analyzer is None:
            issues.append({
                'severity': 'critical',
                'category': 'SYNTAX_ERROR',
                'message': 'Test code has syntax errors and cannot be parsed'
            })
            return issues
        
        # Check test count
        test_count = len(analyzer.test_methods)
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
        
        # Check for empty tests (body is just 'pass')
        empty_tests = [t['name'] for t in analyzer.test_methods if t['body_has_pass_only']]
        if empty_tests:
            issues.append({
                'severity': 'critical',
                'category': 'EMPTY_TESTS',
                'message': f'Found {len(empty_tests)} empty test case(s) with only "pass": {", ".join(empty_tests[:3])}...'
            })
        
        # Check test diversity
        unique_prefixes = set()
        for test in analyzer.test_methods:
            prefix = '_'.join(test['name'].split('_')[:3])
            unique_prefixes.add(prefix)
        
        if len(unique_prefixes) < 5 and test_count >= 10:
            issues.append({
                'severity': 'warning',
                'category': 'TEST_DIVERSITY',
                'message': f'Tests may not be diverse enough. Found {len(unique_prefixes)} unique test categories.'
            })
        
        return issues
    
    # NOTE: _check_type_annotations replaced by AST-based _check_solution_ast
    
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
    
    # NOTE: _check_test_count and _check_named_parameters replaced by AST-based methods
    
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
    
    # NOTE: _check_empty_tests and _check_side_effects replaced by AST-based methods
    
    def _check_function_signature_in_problem(self, problem_txt: str) -> List[Dict[str, Any]]:
        """Check if problem statement includes the function signature."""
        issues = []
        
        # Look for function signature pattern: def function_name(...): or def function_name(...) -> Type:
        # The pattern needs to handle:
        # 1. Simple: def solve(x):
        # 2. With return type: def solve(x) -> int:
        # 3. With complex types: def solve(*, nums: List[int]) -> int:
        # 4. Nested types: def solve(*, data: list[tuple[int, int]]) -> str:
        has_signature = bool(re.search(r'def\s+\w+\s*\([^)]*\)\s*(?:->.*?)?:', problem_txt))
        
        if not has_signature:
            issues.append({
                "category": "Function Signature Missing",
                "severity": "critical",
                "message": "Problem statement must include the function signature (e.g., 'def solve(*, param: Type) -> ReturnType:')",
                "requirement": "Problem statement must show the exact function signature with type hints"
            })
        
        # Check if signature has type hints
        if has_signature:
            signature_match = re.search(r'def\s+\w+\s*\(([^)]*)\)\s*(?:->.*?)?:', problem_txt)
            if signature_match:
                params = signature_match.group(1)
                # Check if parameters have type annotations (skip if only * for keyword-only)
                if params and params.strip() != '*' and ':' not in params:
                    issues.append({
                        "category": "Type Hints Missing in Signature",
                        "severity": "warning",
                        "message": "Function signature in problem statement should include type hints for all parameters",
                        "requirement": "Function signature must have complete type annotations"
                    })
        
        return issues
    
    def _check_stress_tests(self, test_py: str) -> List[Dict[str, Any]]:
        """Check if tests include large inputs (stress tests)."""
        issues = []
        
        # Look for large numbers (>1000)
        large_numbers = re.findall(r'\b(\d{4,})\b', test_py)
        
        # Look for large ranges
        large_ranges = re.findall(r'range\((\d+)\)', test_py)
        all_ranges = [int(n) for n in large_ranges if n.isdigit()]
        
        # Look for large list/array creations
        has_stress = (
            any(int(n) > 1000 for n in large_numbers if n.isdigit()) or
            any(r > 1000 for r in all_ranges)
        )
        
        if not has_stress:
            issues.append({
                "category": "Missing Stress Tests",
                "severity": "warning",
                "message": "No stress tests detected. Include at least one test with large inputs (n > 1000) to verify performance and scalability.",
                "requirement": "Test suite should include stress tests with large inputs"
            })
        
        return issues
    
    def _check_format_section(self, problem_txt: str) -> List[Dict[str, Any]]:
        """Check if problem has proper Format section with solve function signature."""
        issues = []
        
        # Check for Format: section
        if 'Format:' not in problem_txt:
            issues.append({
                "category": "Missing Format Section",
                "severity": "critical",
                "message": "Problem statement must include a 'Format:' section with the solve function signature",
                "requirement": "Must have Format section with def solve(*, ...) signature"
            })
            return issues
        
        # Check for def solve signature in Format section (CRITICAL for LiveCodeBench)
        # The format must include: def solve(*, named_args...) -> ReturnType:
        has_solve_signature = bool(re.search(r'def\s+solve\s*\(\s*\*', problem_txt))
        
        if not has_solve_signature:
            issues.append({
                "category": "Missing solve() Signature",
                "severity": "critical",
                "message": "Format section MUST include 'def solve(*, param: Type, ...) -> ReturnType:' signature. This is required for LiveCodeBench.",
                "requirement": "Format section must show exact solve function signature with keyword-only args"
            })
        else:
            # Verify the signature has type hints
            solve_sig_match = re.search(r'def\s+solve\s*\(\s*\*\s*,\s*([^)]+)\)\s*(->.*?)?:', problem_txt)
            if solve_sig_match:
                params = solve_sig_match.group(1)
                return_type = solve_sig_match.group(2)
                
                # Check if parameters have type annotations
                if ':' not in params:
                    issues.append({
                        "category": "Missing Type Hints in Signature",
                        "severity": "critical",
                        "message": "solve() signature must have type hints: def solve(*, param: Type) not def solve(*, param)",
                        "requirement": "All parameters must have type annotations"
                    })
                
                # Check for return type
                if not return_type:
                    issues.append({
                        "category": "Missing Return Type",
                        "severity": "critical",
                        "message": "solve() signature must have return type: def solve(...) -> ReturnType:",
                        "requirement": "Function must specify return type"
                    })
        
        # Check for # TODO placeholder (indicates proper format template)
        if has_solve_signature and '# TODO' not in problem_txt:
            issues.append({
                "category": "Missing TODO Placeholder",
                "severity": "warning",
                "message": "Format section should include '# TODO' placeholder inside solve function",
                "requirement": "Format template should show # TODO for model to fill in"
            })
        
        return issues
    
    def _check_io_examples(self, problem_txt: str) -> List[Dict[str, Any]]:
        """Check if problem has input/output examples."""
        issues = []
        
        # Look for example patterns
        has_examples = bool(re.search(r'Example\s*\d*:', problem_txt, re.IGNORECASE))
        has_input_output = bool(re.search(r'Input:.*?Output:', problem_txt, re.DOTALL | re.IGNORECASE))
        has_assert_examples = bool(re.search(r'assert\s+solve\(', problem_txt))
        
        if not (has_examples or has_input_output or has_assert_examples):
            issues.append({
                "category": "Missing I/O Examples",
                "severity": "critical",
                "message": "Problem statement must include at least 2-3 example inputs with expected outputs to demonstrate expected behavior",
                "requirement": "Must show example inputs and outputs"
            })
        else:
            # Count examples
            example_count = len(re.findall(r'Example\s*\d*:|assert\s+solve\(', problem_txt, re.IGNORECASE))
            if example_count < 2:
                issues.append({
                    "category": "Insufficient Examples",
                    "severity": "warning",
                    "message": f"Found only {example_count} example(s). Include at least 2-3 examples including edge cases.",
                    "requirement": "Should have 2-3 examples minimum"
                })
        
        return issues
    
    def _check_constraints_section(self, problem_txt: str) -> List[Dict[str, Any]]:
        """Check if problem has proper constraints section."""
        issues = []
        
        # Check for Constraints section
        has_constraints = bool(re.search(r'Constraints?:', problem_txt, re.IGNORECASE))
        
        if not has_constraints:
            issues.append({
                "category": "Missing Constraints",
                "severity": "warning",
                "message": "Problem statement should include a 'Constraints:' section specifying input ranges (e.g., '1 <= n <= 10^5')",
                "requirement": "Should specify constraints on input parameters"
            })
        else:
            # Check if constraints section has actual constraints
            constraints_match = re.search(r'Constraints?:\s*\n(.*?)(?=\n\n|Examples?:|\Z)', problem_txt, re.DOTALL | re.IGNORECASE)
            if constraints_match:
                constraints_content = constraints_match.group(1).strip()
                # Look for inequality patterns
                has_ranges = bool(re.search(r'<=|>=|<|>|\d+', constraints_content))
                if not has_ranges:
                    issues.append({
                        "category": "Empty Constraints",
                        "severity": "warning",
                        "message": "Constraints section exists but doesn't specify ranges. Include bounds like '1 <= n <= 10^5'",
                        "requirement": "Constraints must specify input ranges"
                    })
        
        return issues


# Singleton instance
problem_validator = ProblemValidator()

