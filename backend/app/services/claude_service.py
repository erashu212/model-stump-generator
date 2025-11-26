"""
Claude Opus 3.5 service for problem generation.

This service uses Anthropic's Claude Opus 3.5 model to generate
challenging coding problems for LiveCodeBench.
"""

import re
from typing import Dict, Any, Optional, Tuple
from anthropic import Anthropic
from datetime import datetime
import os

from app.config import settings


class ClaudeService:
    """Service for generating problems using Claude models."""

    def __init__(self, model: Optional[str] = None):
        """
        Initialize Claude service.

        Args:
            model: Claude model to use (default: from config or claude-opus-4-20250514)
        """
        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY not set in environment")
        
        self.client = Anthropic(api_key=settings.anthropic_api_key)
        self.model = model or "claude-opus-4-20250514"

    def generate_code_generation_problem(self, validation_feedback: str = "") -> Tuple[str, str, str, str, Dict[str, Any]]:
        """
        Generate a code generation problem.

        Args:
            validation_feedback: Feedback from previous validation attempts (if any)

        Returns:
            Tuple of (problem_name, problem_txt, main_py, test_py, metadata)
        """
        prompt = self._get_code_generation_prompt(validation_feedback)

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=8000,
                temperature=1.0,
                system=self._get_system_prompt(),
                messages=[{"role": "user", "content": prompt}],
            )

            content = response.content[0].text
            parsed = self._parse_problem_response(content, "code-generation")
            
            # Convert dict to tuple format to match Gemini's interface
            problem_name = parsed.get("problem_name") or self._generate_problem_name()
            problem_txt = parsed["problem_statement"]
            main_py = parsed["solution"]
            test_py = parsed["tests"]
            metadata = {
                "name": problem_name,
                "difficulty": "hard",
                "generator": "claude",
                "model": self.model,
                "entry_point": parsed["entry_point"]
            }
            
            return (problem_name, problem_txt, main_py, test_py, metadata)

        except Exception as e:
            raise RuntimeError(f"Failed to generate problem with Claude: {e}")

    def generate_self_repair_problem(self) -> Tuple[str, str, str, str, str, str, Dict[str, Any]]:
        """
        Generate a self-repair problem.

        Returns:
            Tuple of (problem_name, problem_txt, buggy_py, error_txt, main_py, test_py, metadata)
        """
        prompt = self._get_self_repair_prompt()

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=8000,
                temperature=1.0,
                system=self._get_system_prompt(),
                messages=[{"role": "user", "content": prompt}],
            )

            content = response.content[0].text
            parsed = self._parse_problem_response(content, "self-repair")
            
            # Convert dict to tuple format to match Gemini's interface
            problem_name = parsed.get("problem_name") or self._generate_problem_name()
            problem_txt = parsed["problem_statement"]
            buggy_py = parsed.get("buggy_code", "")
            error_txt = parsed.get("error_message", "")
            main_py = parsed["solution"]
            test_py = parsed["tests"]
            metadata = {
                "name": problem_name,
                "difficulty": "hard",
                "generator": "claude",
                "model": self.model,
                "entry_point": parsed["entry_point"]
            }
            
            return (problem_name, problem_txt, buggy_py, error_txt, main_py, test_py, metadata)

        except Exception as e:
            raise RuntimeError(f"Failed to generate problem with Claude: {e}")

    def fix_incorrect_solution(
        self, 
        problem_txt: str, 
        main_py: str, 
        test_py: str, 
        test_output: str,
        attempt: int = 1,
        fix_history: list = None
    ) -> str:
        """Ask Claude to fix an incorrect solution based on test failures."""
        # Build history context
        history_context = ""
        if fix_history and len(fix_history) > 0:
            history_context = "\n\nPREVIOUS FAILED ATTEMPTS:\n"
            for prev in fix_history:
                history_context += f"Attempt {prev['attempt']}: Still failed {prev['failed']} tests\n"
            history_context += "⚠️ Try a DIFFERENT approach this time!\n"
        
        prompt = f"""Your previous solution FAILED the test cases. Fix it now.

ATTEMPT {attempt}/3{history_context}

PROBLEM:
{problem_txt}

YOUR CURRENT SOLUTION (failing):
```python
{main_py}
```

TEST CASES:
```python
{test_py}
```

TEST FAILURES:
{test_output}

Analyze the failures and provide ONLY the corrected solution code. No explanations.
If this is attempt 2 or 3, try a DIFFERENT approach than before."""

        response = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            temperature=0.3,
            messages=[{"role": "user", "content": prompt}]
        )
        
        fixed_code = response.content[0].text.strip()
        
        # Clean up markdown
        import re
        if '```python' in fixed_code:
            fixed_code = re.search(r'```python\n(.*?)```', fixed_code, re.DOTALL).group(1).strip()
        elif '```' in fixed_code:
            fixed_code = re.search(r'```\n(.*?)```', fixed_code, re.DOTALL).group(1).strip()
        
        return fixed_code
    
    def _get_system_prompt(self) -> str:
        """Get system prompt for Claude."""
        return """You are an expert problem designer for evaluating large language models on coding tasks.

Your goal is to create EXTREMELY CHALLENGING problems that will stump even the most advanced models like Claude Sonnet 4.5, GPT-4, and DeepSeek.

**CRITICAL: Your reference solution MUST be 100% correct and pass ALL test cases. The difficulty comes from the ALGORITHMIC COMPLEXITY of the problem, NOT from incorrect or tricky test cases.**

Key principles:
1. **Correctness First**: Your reference solution must pass ALL tests - verify this!
2. **Inherent Complexity**: Problems should require deep algorithmic thinking, NOT artificial complexity from layering unrelated constraints
3. **Creativity**: Use novel problem formulations, not standard LeetCode patterns
4. **Edge Cases**: Include subtle edge cases that models often miss - but test cases must be CORRECT
5. **Clarity**: Problem statements must be COMPLETELY UNAMBIGUOUS - specify exact input/output format, constraints, and edge case behavior

Focus on:
- Advanced algorithms (graph theory, dynamic programming, computational geometry, number theory)
- Tricky edge cases (empty inputs, overflow, precision issues)
- Multi-step reasoning requiring careful state management
- Problems that look simple but have subtle complexity
- Genuine algorithmic challenges, not artificial difficulty

AVOID:
- Combining unrelated constraints that don't naturally interact (e.g., sum equality + XOR difference)
- Ambiguous problem statements that don't specify edge case behavior
- Artificial layering of requirements without algorithmic depth"""

    def _get_generation_feedback(self) -> str:
        """Get feedback about recent generation performance."""
        try:
            from app.database import SessionLocal
            from app.models import Problem, ProblemStatus
            from sqlalchemy import desc
            
            db = SessionLocal()
            try:
                recent_problems = db.query(Problem).filter(
                    Problem.generator_name == self.model
                ).order_by(desc(Problem.created_at)).limit(50).all()
                
                if not recent_problems:
                    return ""
                
                total = len(recent_problems)
                accepted = sum(1 for p in recent_problems if p.status == ProblemStatus.ACCEPTED)
                rejected = sum(1 for p in recent_problems if p.status == ProblemStatus.REJECTED)
                failed = sum(1 for p in recent_problems if p.status == ProblemStatus.FAILED)
                
                acceptance_rate = (accepted / total * 100) if total > 0 else 0
                rejection_rate = (rejected / total * 100) if total > 0 else 0
                
                feedback = f"""📊 YOUR RECENT PERFORMANCE (Last {total} problems):
✅ ACCEPTED: {accepted} ({acceptance_rate:.1f}%) - Validator failed (problem is hard enough!)
❌ REJECTED: {rejected} ({rejection_rate:.1f}%) - Validator passed all tests (TOO EASY!)
💥 FAILED: {failed} ({(failed/total*100):.1f}%) - Your solution failed tests (INCORRECT!)

"""
                
                if rejection_rate > 50:
                    feedback += """🚨 URGENT: Over 50% rejection rate! Your problems are TOO EASY.
MAKE THEM SIGNIFICANTLY HARDER:
- Add subtle edge cases requiring deep algorithmic insight
- Use complex combinations (DP + graphs, geometry + number theory)
- Create counter-intuitive solutions
- Add constraints that break naive approaches

"""
                elif rejection_rate > 30:
                    feedback += """⚠️ Rejection rate too high. Increase difficulty:
- More complex algorithmic requirements
- Subtle edge cases that are easy to overlook
- Non-standard problem formulations

"""
                
                return feedback
            finally:
                db.close()
        except:
            return ""
    
    def _get_code_generation_prompt(self, validation_feedback: str = "") -> str:
        """Get prompt for code generation problems."""
        feedback = self._get_generation_feedback()
        
        return feedback + validation_feedback + """Generate a challenging code generation problem following the LiveCodeBench format.

**STRICT FORMAT REQUIREMENTS:**

1. **Problem Statement** (problem.txt):
   - Natural language description that is COMPLETELY UNAMBIGUOUS
   - Must include "Format:" section with function signature: `def solve(*, param: Type) -> ReturnType:`
   - Use "solve" as the entry point function name
   - Use NAMED PARAMETERS ONLY (with * before parameters)
   - Must include "Examples:" section with 2-3 example inputs/outputs WITH EXPECTED RESULTS
   - Must include "Constraints:" section specifying input ranges (e.g., "1 <= n <= 10^5")
   - Clarify ambiguous cases (e.g., empty inputs, ties, multiple valid answers)

2. **Reference Solution** (src/main.py):
   - Implement the `solve` function with NAMED parameters (*, param: Type) and full type hints
   - Must pass all test cases
   - Should be efficient and correct
   - Include necessary imports inside the function or at module level
   - NO sys.setrecursionlimit() at module level (put inside function if needed)
   - NO module-level side effects or print statements

3. **Test Cases** (test.py):
   - Create 10-15 MEANINGFULLY DIFFERENT test cases
   - Use unittest framework
   - Import: `from src.main import solve`
   - Cover ALL scenarios: edge cases, normal cases, boundary conditions
   - Include at least ONE stress test with large inputs (n > 1000)
   - Test method names: `test_descriptive_name`
   - Ensure diverse coverage - don't focus on just one scenario
   - Test all parameter variations and edge cases thoroughly

**OUTPUT FORMAT:**
```
PROBLEM_NAME: short-kebab-case-name

PROBLEM_STATEMENT:
[Your problem description with function signature]

SOLUTION:
```python
[Your reference solution]
```

TESTS:
```python
[Your test cases]
```

ENTRY_POINT: solve
```

**CRITICAL REQUIREMENTS (AUTO-VALIDATED):**

🚨 MOST IMPORTANT: VERIFY YOUR SOLUTION IS 100% CORRECT! 🚨
Before submitting, mentally trace through your solution with EVERY test case.
Ensure your solution logic is correct and will pass ALL test cases you create.
If your solution fails even ONE test case, the entire problem will be REJECTED.
Double-check edge cases, boundary conditions, and your algorithm logic.
Your golden solution MUST be perfect - this is non-negotiable.

- Make it HARD through ALGORITHMIC COMPLEXITY, not through incorrect test cases
- The difficulty is in SOLVING the problem, not in guessing what the test expects
- Problem statement must be COMPLETELY UNAMBIGUOUS:
  * Specify exact input/output format
  * Clarify ALL edge cases explicitly (empty, zero, negative, duplicate values)
  * NO ambiguous phrases like "may", "could", "possibly"
- Function signature MUST use: `def solve(*, param: Type) -> ReturnType:`
  * Named parameters ONLY (with * before params)
  * Full type annotations required
  * NO positional args, NO *args, NO **kwargs
- Include 2-3 example test cases WITH expected outputs IN problem statement
- Test suite must have 10-15 DIVERSE test cases covering all scenarios
- EVERY test case MUST have actual assertions - NO empty tests with just 'pass'
- Use INHERENT algorithmic complexity (sophisticated DP, graph algorithms, optimization)
- AVOID layering unrelated constraints (e.g., sum + XOR + product together)
- Focus on ONE sophisticated algorithmic challenge

Your problem will be AUTO-VALIDATED. Failures will be REJECTED."""

    def _get_self_repair_prompt(self) -> str:
        """Get prompt for self-repair problems."""
        return """Generate a challenging self-repair problem following the LiveCodeBench format.

**STRICT FORMAT REQUIREMENTS:**

1. **Problem Statement** (problem.txt):
   - Natural language description
   - Function signature with type hints: `def solve(param: Type) -> ReturnType:`
   - Use "solve" as the entry point function name
   - Include example inputs/outputs

2. **Buggy Code** (buggy.py):
   - Implement a SUBTLY BROKEN version of the solution
   - Bug should be non-obvious (not syntax errors)
   - Types of bugs: logic errors, off-by-one, edge case handling, algorithmic mistakes

3. **Error Message** (error.txt):
   - Must use ONE of these exact formats:

   **Wrong Answer:**
   ```
   The above code is incorrect and does not pass the testcase.
   Input: [specific input]
   Output: [actual output]
   Expected: [expected output]
   ```

   **Time Limit Exceeded:**
   ```
   The above code is incorrect and exceeds the time limit.
   Input: [specific input]
   ```

   **Runtime Error:**
   ```
   The above code is incorrect and has a runtime error.
   Input: [specific input]
   Error Message: [error message]
   ```

4. **Correct Solution** (src/main.py):
   - Fixed version that passes all tests
   - Use `solve` as entry point

5. **Test Cases** (test.py):
   - 5-10 test cases
   - Import: `from src.main import solve`
   - Must include the failing test case

**OUTPUT FORMAT:**
```
PROBLEM_NAME: short-kebab-case-name

PROBLEM_STATEMENT:
[Your problem description]

BUGGY_CODE:
```python
[Buggy implementation]
```

ERROR_MESSAGE:
[Error in exact format above]

SOLUTION:
```python
[Correct solution]
```

TESTS:
```python
[Test cases]
```

ENTRY_POINT: solve
```

**CRITICAL REQUIREMENTS:**

🚨 MOST IMPORTANT: VERIFY YOUR CORRECT SOLUTION IS 100% CORRECT! 🚨
Before submitting, mentally trace through your CORRECT SOLUTION with EVERY test case.
Ensure your solution logic is correct and will pass ALL test cases you create.
If your solution fails even ONE test case, the entire problem will be REJECTED.
Double-check edge cases, boundary conditions, and your algorithm logic.
Your correct solution MUST be perfect - this is non-negotiable.

- Bug should be subtle and realistic
- Error message must follow exact format
- Make it HARD to debug"""

    def _parse_problem_response(
        self, content: str, problem_type: str
    ) -> Dict[str, Any]:
        """
        Parse Claude's response into structured format.

        Args:
            content: Raw response from Claude
            problem_type: "code-generation" or "self-repair"

        Returns:
            Structured problem dictionary
        """
        # Extract problem name
        name_match = re.search(r"PROBLEM_NAME:\s*(.+)", content)
        problem_name = name_match.group(1).strip() if name_match else None
        
        # Extract problem statement
        problem_match = re.search(
            r"PROBLEM_STATEMENT:\s*\n(.*?)(?=BUGGY_CODE:|SOLUTION:)",
            content,
            re.DOTALL,
        )
        problem_statement = problem_match.group(1).strip() if problem_match else ""

        # Extract solution
        solution_match = re.search(
            r"SOLUTION:\s*\n```python\s*\n(.*?)\n```", content, re.DOTALL
        )
        solution = solution_match.group(1).strip() if solution_match else ""

        # Extract tests
        tests_match = re.search(
            r"TESTS:\s*\n```python\s*\n(.*?)\n```", content, re.DOTALL
        )
        tests = tests_match.group(1).strip() if tests_match else ""

        # Extract entry point from response or from solution code
        entry_point_match = re.search(r"ENTRY_POINT:\s*(\w+)", content)
        if entry_point_match:
            entry_point = entry_point_match.group(1).strip()
        else:
            # Fallback: extract from solution code
            entry_point = self._extract_entry_point(solution)

        result = {
            "problem_name": problem_name,
            "problem_statement": problem_statement,
            "solution": solution,
            "tests": tests,
            "entry_point": entry_point,
        }

        # For self-repair, extract additional fields
        if problem_type == "self-repair":
            buggy_match = re.search(
                r"BUGGY_CODE:\s*\n```python\s*\n(.*?)\n```", content, re.DOTALL
            )
            buggy_code = buggy_match.group(1).strip() if buggy_match else ""

            error_match = re.search(
                r"ERROR_MESSAGE:\s*\n(.*?)(?=SOLUTION:|TESTS:|$)", content, re.DOTALL
            )
            error_message = error_match.group(1).strip() if error_match else ""

            result["buggy_code"] = buggy_code
            result["error_message"] = error_message

        # Ensure test imports are correct
        result["tests"] = self._ensure_test_imports(result["tests"], entry_point)

        return result

    def _generate_problem_name(self) -> str:
        """Generate a unique problem name."""
        import random
        import string
        
        # Get current date
        date_str = datetime.now().strftime("%Y-%m-%d")
        
        # Get username from environment or use default
        username = os.getenv("USER", "user")
        
        # Generate random suffix
        suffix = ''.join(random.choices(string.ascii_lowercase, k=8))
        
        return f"{date_str}-{username}-claude-{suffix}"
    
    def _extract_entry_point(self, code: str) -> str:
        """Extract the main function name from code"""
        # First, try to find 'solve' function (preferred entry point)
        if re.search(r'^def\s+solve\s*\(', code, re.MULTILINE):
            return "solve"
        
        # Look for top-level function definitions (not indented, not __methods__)
        func_matches = re.findall(r'^def\s+(\w+)\s*\(', code, re.MULTILINE)
        if func_matches:
            # Filter out dunder methods and prefer non-private functions
            public_funcs = [f for f in func_matches if not f.startswith('_')]
            if public_funcs:
                return public_funcs[0]
            # If only private functions, use the first one
            if func_matches:
                return func_matches[0]
        
        return "solve"  # Default fallback
    
    def _ensure_test_imports(self, test_code: str, entry_point: str) -> str:
        """
        Ensure test file has correct import statement.

        Args:
            test_code: Test code content
            entry_point: Function name to import

        Returns:
            Fixed test code
        """
        # Check if there's already a from src.main import statement
        import_pattern = r"from\s+src\.main\s+import\s+\w+"

        if re.search(import_pattern, test_code):
            # Replace any existing import with the correct one
            test_code = re.sub(
                import_pattern, f"from src.main import {entry_point}", test_code
            )
        else:
            # Add import after other imports or at the beginning
            lines = test_code.split("\n")
            import_line = f"from src.main import {entry_point}"

            # Find the last import statement
            last_import_idx = -1
            for i, line in enumerate(lines):
                if line.strip().startswith("import ") or line.strip().startswith(
                    "from "
                ):
                    last_import_idx = i

            if last_import_idx >= 0:
                # Insert after last import
                lines.insert(last_import_idx + 1, import_line)
            else:
                # Insert at beginning
                lines.insert(0, import_line)

            test_code = "\n".join(lines)

        return test_code
