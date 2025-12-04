"""
Test runner service for validating generated problems.

This service runs unittest tests in a subprocess and captures results.
"""

import subprocess
import tempfile
import shutil
from pathlib import Path
from typing import Tuple, Dict, Any
import re


class TestRunner:
    """Service for running tests and validating problems."""

    def validate_code_generation_problem(
        self, folder_path: str
    ) -> Tuple[int, int, int, str, Dict[str, Any]]:
        """
        Validate a code generation problem by running its tests.

        Args:
            folder_path: Path to the problem folder

        Returns:
            Tuple of (passed, failed, total, output, error_details)
        """
        return self._run_tests(folder_path)

    def validate_self_repair_problem(
        self, folder_path: str
    ) -> Tuple[int, int, int, str, Dict[str, Any]]:
        """
        Validate a self-repair problem by running its tests.

        Args:
            folder_path: Path to the problem folder

        Returns:
            Tuple of (passed, failed, total, output, error_details)
        """
        return self._run_tests(folder_path)

    def _run_tests(self, folder_path: str) -> Tuple[int, int, int, str, Dict[str, Any]]:
        """
        Run unittest tests in the problem folder.

        Args:
            folder_path: Path to the problem folder

        Returns:
            Tuple of (passed, failed, total, output, error_details)
        """
        folder = Path(folder_path)
        test_file = folder / "test.py"

        if not test_file.exists():
            return (0, 0, 0, "", {"error": "test.py not found"})

        # Create a temporary directory to run tests in isolation
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)

            # Copy the problem folder to temp directory
            shutil.copytree(folder, tmp_path / "problem")
            test_dir = tmp_path / "problem"

            # Run the tests with verbose output to show all test cases
            try:
                result = subprocess.run(
                    ["python", "-m", "unittest", "test.py", "-v"],
                    cwd=test_dir,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )

                output = result.stdout + result.stderr
                
                # Parse test results
                passed, failed, total = self._parse_test_output(output)

                # Extract error details if any
                error_details = {}
                if failed > 0:
                    error_text = self._extract_error_details(output)
                    error_details = {
                        "errors": error_text.split("\n") if error_text else [],
                        "full_output": output
                    }

                return (passed, failed, total, output, error_details)

            except subprocess.TimeoutExpired:
                return (0, 0, 0, "", {
                    "error": "TimeoutError",
                    "message": "Test execution timed out after 30 seconds"
                })
            except Exception as e:
                return (0, 0, 0, "", {
                    "error": type(e).__name__,
                    "message": str(e)
                })

    def _parse_test_output(self, output: str) -> Tuple[int, int, int]:
        """
        Parse unittest output to extract test counts.

        Args:
            output: Test output string

        Returns:
            Tuple of (passed, failed, total)
        """
        # Look for patterns like "Ran 10 tests in 0.001s"
        ran_match = re.search(r"Ran (\d+) test", output)
        if not ran_match:
            return (0, 0, 0)

        total = int(ran_match.group(1))

        # Look for failures/errors
        # Pattern: "FAILED (failures=2, errors=1)" or "OK"
        if "OK" in output and "FAILED" not in output:
            return (total, 0, total)

        failed = 0
        failures_match = re.search(r"failures=(\d+)", output)
        if failures_match:
            failed += int(failures_match.group(1))

        errors_match = re.search(r"errors=(\d+)", output)
        if errors_match:
            failed += int(errors_match.group(1))

        passed = total - failed
        return (passed, failed, total)
    
    def _parse_test_output_detailed(self, output: str) -> Tuple[int, int, int, int]:
        """
        Parse unittest output to extract test counts with error breakdown.
        
        LiveCodeBench requirement: No ERRORing tests allowed, only PASS/FAIL.

        Args:
            output: Test output string

        Returns:
            Tuple of (passed, failures, errors, total)
            - failures: Assertion failures (test logic failed)
            - errors: Exceptions/errors (test couldn't run properly)
        """
        # Look for patterns like "Ran 10 tests in 0.001s"
        ran_match = re.search(r"Ran (\d+) test", output)
        if not ran_match:
            return (0, 0, 0, 0)

        total = int(ran_match.group(1))

        # Look for failures/errors
        if "OK" in output and "FAILED" not in output:
            return (total, 0, 0, total)

        failures = 0
        errors = 0
        
        failures_match = re.search(r"failures=(\d+)", output)
        if failures_match:
            failures = int(failures_match.group(1))

        errors_match = re.search(r"errors=(\d+)", output)
        if errors_match:
            errors = int(errors_match.group(1))

        passed = total - failures - errors
        return (passed, failures, errors, total)
    
    def has_erroring_tests(self, output: str) -> Tuple[bool, int]:
        """
        Check if test output contains ERRORing tests (not just failures).
        
        LiveCodeBench requires: All tests should PASS or FAIL, never ERROR.
        
        Args:
            output: Test output string
            
        Returns:
            Tuple of (has_errors, error_count)
        """
        _, _, errors, _ = self._parse_test_output_detailed(output)
        return (errors > 0, errors)

    def _extract_error_details(self, output: str) -> str:
        """
        Extract error details from test output.

        Args:
            output: Test output string

        Returns:
            Error details string
        """
        # Extract the first failure/error section
        lines = output.split("\n")
        error_lines = []
        in_error = False

        for line in lines:
            if line.startswith("FAIL:") or line.startswith("ERROR:"):
                in_error = True
                error_lines.append(line)
            elif in_error:
                if line.startswith("---"):
                    break
                error_lines.append(line)

        return "\n".join(error_lines[:50])  # Limit to first 50 lines

    def is_superficial_failure(self, output: str, error_details: Dict[str, Any] = None) -> Tuple[bool, str]:
        """
        Check if test failure is superficial (import errors, syntax errors, timeouts, etc.)
        rather than a genuine logic failure.
        
        Superficial failures include:
        - ImportError: cannot import name 'solve' 
        - SyntaxError in the solution
        - NameError: name 'xxx' is not defined
        - ModuleNotFoundError
        - IndentationError
        - TimeoutError (infinite loop or exponential complexity)
        
        These don't count as "stumping" the model - they're just formatting/performance issues.
        
        Args:
            output: Test output string
            error_details: Optional error details dict from test run
            
        Returns:
            Tuple of (is_superficial, reason)
        """
        output_lower = output.lower()
        
        # Check for timeout errors
        if "timed out" in output_lower or "timeout" in output_lower:
            return (True, "Timeout - model's code has infinite loop or exponential time complexity")
        
        # Check error_details for timeout
        if error_details and error_details.get("error") == "TimeoutError":
            return (True, "Timeout - model's code has infinite loop or exponential time complexity")
        
        # Check for import errors (missing solve function, wrong function name)
        if "importerror: cannot import name" in output_lower:
            if "'solve'" in output_lower:
                return (True, "Model did not define a 'solve' function")
            return (True, "Import error - model's code structure doesn't match expected interface")
        
        if "importerror: failed to import test module" in output_lower:
            return (True, "Import error - model's code has import/syntax issues")
        
        # Check for syntax errors
        if "syntaxerror:" in output_lower:
            return (True, "Syntax error in model's code")
        
        # Check for indentation errors
        if "indentationerror:" in output_lower:
            return (True, "Indentation error in model's code")
        
        # Check for module not found (missing imports)
        if "modulenotfounderror:" in output_lower:
            return (True, "Model used unavailable module/library")
        
        # Check if ALL tests errored (not failed) - likely structural issue
        if "errors=" in output_lower and "failures=" not in output_lower:
            # All results are errors, not actual test failures
            ran_match = re.search(r"Ran (\d+) test", output)
            errors_match = re.search(r"errors=(\d+)", output)
            if ran_match and errors_match:
                total = int(ran_match.group(1))
                errors = int(errors_match.group(1))
                if errors == total:
                    return (True, "All tests errored (likely import/syntax issue)")
        
        # Check for NameError at module level (usually missing function definition)
        if "nameerror:" in output_lower and "is not defined" in output_lower:
            # Check if it's at import time (superficial) vs runtime (legitimate)
            if "in <module>" in output_lower:
                return (True, "NameError at module level - missing definition")
        
        # RecursionError - SUPERFICIAL per LiveCodeBench requirements
        # LiveCodeBench requires: "All unit tests should either pass or fail" (no ERROR)
        # RecursionError causes ERROR, not FAIL, so it's not a valid stump
        if "recursionerror:" in output_lower or "maximum recursion depth exceeded" in output_lower:
            return (True, "RecursionError - model hit Python recursion limit (causes ERROR, not valid stump)")
        
        # Check for MemoryError (excessive memory usage)
        if "memoryerror:" in output_lower:
            return (True, "MemoryError - model's code uses excessive memory")
        
        return (False, "")

    def run_with_custom_code(
        self, folder_path: str, custom_code: str
    ) -> Tuple[int, int, int, str, Dict[str, Any]]:
        """
        Run tests with custom code instead of the golden solution.
        Used to verify external model responses (e.g., from GitHub pipeline).

        Args:
            folder_path: Path to the problem folder
            custom_code: The code to test (replaces src/main.py)

        Returns:
            Tuple of (passed, failed, total, output, error_details)
        """
        folder = Path(folder_path)
        test_file = folder / "test.py"

        if not test_file.exists():
            return (0, 0, 0, "", {"error": "test.py not found"})

        # Create a temporary directory to run tests in isolation
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)

            # Copy the problem folder to temp directory
            shutil.copytree(folder, tmp_path / "problem")
            test_dir = tmp_path / "problem"

            # Replace src/main.py with custom code
            src_dir = test_dir / "src"
            src_dir.mkdir(exist_ok=True)
            main_py = src_dir / "main.py"
            main_py.write_text(custom_code)

            # Run the tests with verbose output
            try:
                result = subprocess.run(
                    ["python", "-m", "unittest", "test.py", "-v"],
                    cwd=test_dir,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )

                output = result.stdout + result.stderr
                
                # Parse test results
                passed, failed, total = self._parse_test_output(output)

                # Extract error details if any
                error_details = {}
                if failed > 0:
                    error_text = self._extract_error_details(output)
                    error_details = {
                        "errors": error_text.split("\n") if error_text else [],
                        "full_output": output
                    }

                return (passed, failed, total, output, error_details)

            except subprocess.TimeoutExpired:
                return (0, 0, 0, "Test execution timed out after 30 seconds", {
                    "error": "TimeoutError",
                    "message": "Test execution timed out after 30 seconds"
                })
            except Exception as e:
                return (0, 0, 0, str(e), {
                    "error": type(e).__name__,
                    "message": str(e)
                })

    def extract_all_test_results(self, output: str) -> list:
        """
        Extract individual test results from verbose unittest output.
        
        Args:
            output: Verbose test output
            
        Returns:
            List of dicts with test name and status
        """
        results = []
        lines = output.split("\n")
        
        for line in lines:
            # Match patterns like "test_example1 (test.TestSolution) ... ok"
            # or "test_example1 (test.TestSolution) ... FAIL"
            match = re.match(r"^(test_\w+)\s+\([^)]+\)\s+\.\.\.\s+(\w+)", line)
            if match:
                test_name = match.group(1)
                status = match.group(2).upper()
                results.append({
                    "name": test_name,
                    "status": "PASS" if status == "OK" else status
                })
        
        return results

    def extract_assertion_errors(self, output: str) -> list:
        """
        Extract AssertionError details showing actual vs expected values.
        
        Args:
            output: Test output string
            
        Returns:
            List of dicts with test_name, actual_value, expected_value
        """
        errors = []
        lines = output.split("\n")
        
        current_test = None
        for i, line in enumerate(lines):
            # Find test name from FAIL line
            if line.startswith("FAIL: test_"):
                match = re.match(r"FAIL: (test_\w+)", line)
                if match:
                    current_test = match.group(1)
            
            # Find AssertionError with actual != expected
            if "AssertionError:" in line and current_test:
                # Pattern: "AssertionError: X != Y" or "AssertionError: X != Y : message"
                match = re.search(r"AssertionError:\s*(.+?)\s*!=\s*(.+?)(?:\s*:|$)", line)
                if match:
                    actual = match.group(1).strip()
                    expected = match.group(2).strip()
                    errors.append({
                        "test_name": current_test,
                        "actual": actual,
                        "expected": expected
                    })
                current_test = None
        
        return errors

    def fix_test_expected_values(self, folder_path: str, test_output: str) -> Tuple[bool, int, str]:
        """
        Fix test.py by replacing incorrect expected values with actual values from golden solution.
        
        This fixes cases where the LLM generated incorrect expected values in tests.
        
        Args:
            folder_path: Path to the problem folder
            test_output: Output from running tests (contains assertion errors)
            
        Returns:
            Tuple of (was_fixed, num_fixes, message)
        """
        folder = Path(folder_path)
        test_file = folder / "test.py"
        
        if not test_file.exists():
            return (False, 0, "test.py not found")
        
        # Extract assertion errors
        errors = self.extract_assertion_errors(test_output)
        
        if not errors:
            return (False, 0, "No fixable assertion errors found")
        
        # Read current test file
        test_content = test_file.read_text(encoding='utf-8')
        original_content = test_content
        
        fixes_made = 0
        fix_details = []
        
        for error in errors:
            test_name = error["test_name"]
            actual = error["actual"]
            expected = error["expected"]
            
            # Skip if actual or expected look like complex objects (not simple values)
            if any(c in actual for c in ['<', '>', '{', 'object at']):
                continue
            if any(c in expected for c in ['<', '>', '{', 'object at']):
                continue
            
            # Find the test method and replace the expected value
            # Pattern: self.assertEqual(..., expected) or self.assertEqual(..., expected)
            # We need to find the specific test and replace the expected value
            
            # Look for the test method
            test_pattern = rf"def {test_name}\(self\):"
            test_match = re.search(test_pattern, test_content)
            
            if not test_match:
                continue
            
            # Find the assertEqual in this test that has the wrong expected value
            # This is tricky - we need to find the specific assertion
            # Look for: assertEqual(..., {expected})
            
            # Simple approach: replace the exact expected value with actual
            # This works for simple values like integers, strings, lists
            
            # Find assertions in this test method
            test_start = test_match.end()
            # Find next def or end of class
            next_def = re.search(r"\n    def ", test_content[test_start:])
            test_end = test_start + next_def.start() if next_def else len(test_content)
            
            test_body = test_content[test_start:test_end]
            
            # Try to replace the expected value in assertEqual
            # Pattern: assertEqual(...anything..., expected_value) where expected_value matches
            # Use .+ instead of [^)]+ to handle nested parentheses like solve(n=1000, deps=[])
            old_pattern = rf"(self\.assertEqual\(.+,\s*){re.escape(expected)}(\))"
            new_value = rf"\g<1>{actual}\g<2>"
            
            new_test_body = re.sub(old_pattern, new_value, test_body, count=1)
            
            if new_test_body != test_body:
                test_content = test_content[:test_start] + new_test_body + test_content[test_end:]
                fixes_made += 1
                fix_details.append(f"{test_name}: {expected} → {actual}")
        
        if fixes_made > 0 and test_content != original_content:
            # Write the fixed test file
            test_file.write_text(test_content, encoding='utf-8')
            message = f"Fixed {fixes_made} test expected value(s): " + ", ".join(fix_details[:3])
            if len(fix_details) > 3:
                message += f" (+{len(fix_details) - 3} more)"
            return (True, fixes_made, message)
        
        return (False, 0, "Could not fix any expected values")


# Singleton instance
test_runner = TestRunner()

