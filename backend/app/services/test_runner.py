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


# Singleton instance
test_runner = TestRunner()

