"""Gemini service for problem generation"""
import json
import re
from typing import Dict, Any, Tuple, Optional
import google.generativeai as genai

from app.config import settings


class GeminiService:
    """Service for generating problems using Gemini"""
    
    def __init__(self, model: Optional[str] = None):
        """
        Initialize Gemini service.
        
        Args:
            model: Gemini model to use (default: from config or gemini-2.0-flash-exp)
        """
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY not set in environment")
        
        genai.configure(api_key=settings.gemini_api_key)
        model_name = model or settings.gemini_model or 'gemini-2.0-flash-exp'
        self.model = genai.GenerativeModel(model_name)
    
    def _extract_code_blocks(self, text: str) -> Dict[str, str]:
        """Extract code blocks from markdown response"""
        # Pattern to match ```language\ncode\n```
        pattern = r'```(?:python)?\n(.*?)```'
        matches = re.findall(pattern, text, re.DOTALL)
        return matches
    
    def _parse_json_from_text(self, text: str) -> Dict[str, Any]:
        """Extract JSON from text response"""
        # Try to find JSON block
        json_match = re.search(r'```json\n(.*?)```', text, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(1))
        
        # Try to parse the whole text as JSON
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # Look for JSON-like structure
            json_match = re.search(r'\{.*\}', text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(0))
        
        raise ValueError("Could not extract JSON from response")
    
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
    
    def _get_generation_feedback(self) -> str:
        """
        Get feedback about recent generation performance to help improve problem quality.
        """
        try:
            from app.database import SessionLocal
            from app.models import Problem, ProblemStatus
            from sqlalchemy import func, desc
            
            db = SessionLocal()
            try:
                # Get stats for last 50 problems from this generator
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
                failure_rate = (failed / total * 100) if total > 0 else 0
                
                feedback = f"""📊 PERFORMANCE FEEDBACK (Last {total} problems):
- ✅ ACCEPTED: {accepted} ({acceptance_rate:.1f}%) - Claude FAILED at least 1 test (GOOD - problem is hard!)
- ❌ REJECTED: {rejected} ({rejection_rate:.1f}%) - Claude PASSED all tests (BAD - problem too easy!)
- 💥 FAILED: {failed} ({failure_rate:.1f}%) - Golden solution failed its own tests (BAD - incorrect solution!)

"""
                
                if rejection_rate > 50:
                    feedback += """🚨 CRITICAL: Your rejection rate is HIGH! Claude is passing most problems.
MAKE PROBLEMS HARDER:
- Add more subtle edge cases that require careful handling
- Use more complex algorithmic combinations (DP + graph theory, etc.)
- Create problems with counter-intuitive solutions
- Add constraints that make naive approaches fail
- Think: "What would trick an AI model?"

"""
                elif rejection_rate > 30:
                    feedback += """⚠️ WARNING: Your rejection rate is above target. Problems need to be harder.
Focus on creating problems with:
- Non-obvious algorithmic insights required
- Multiple edge cases that are easy to miss
- Constraints that invalidate standard approaches

"""
                elif acceptance_rate > 60:
                    feedback += """🎯 EXCELLENT: High acceptance rate! Your problems are stumping Claude effectively.
Keep doing what you're doing:
- Creative problem domains
- Subtle edge cases
- Non-standard algorithmic combinations

"""
                
                if failure_rate > 20:
                    feedback += """⚠️ WARNING: High failure rate - your golden solutions are failing tests!
CRITICAL: Verify your solution is CORRECT before submitting.
- Trace through your solution with test cases
- Check all edge cases carefully
- Ensure logic handles all constraints

"""
                
                return feedback
                
            finally:
                db.close()
                
        except Exception as e:
            # If feedback fails, continue without it
            return ""
    
    def _ensure_test_imports(self, test_py: str, entry_point: str) -> str:
        """Ensure test file has proper imports with correct entry point"""
        correct_import = f"from src.main import {entry_point}"
        
        # Check if correct import already exists
        if correct_import in test_py:
            return test_py
        
        # Remove any existing incorrect imports from src.main
        import re
        # Match: from src.main import anything
        test_py = re.sub(r'from\s+src\.main\s+import\s+\w+', correct_import, test_py)
        
        # If no import was found and replaced, add it
        if 'from src.main import' not in test_py:
            import_line = f"{correct_import}\n"
            
            # Find where to insert (after import unittest)
            if 'import unittest' in test_py:
                test_py = test_py.replace('import unittest', f'import unittest\n{import_line}', 1)
            else:
                # Add at the very beginning
                test_py = f'import unittest\n{import_line}\n{test_py}'
        
        return test_py
    
    def generate_code_generation_problem(self, validation_feedback: str = "") -> Tuple[str, str, str, str, Dict[str, Any]]:
        """
        Generate a code-generation problem
        
        Args:
            validation_feedback: Feedback from previous validation attempts (if any)
        
        Returns: (problem_name, problem_txt, main_py, test_py, metadata)
        """
        # Get rejection statistics for feedback
        feedback = self._get_generation_feedback()
        
        prompt = f"""You are an expert competitive programming problem designer tasked with creating ORIGINAL, CREATIVE problems that will challenge and stump Claude Sonnet 4.5 (one of the most advanced AI models).

{feedback}

{validation_feedback}

"""
        prompt += """

CRITICAL SUCCESS CRITERIA:
- Your problem MUST be creative, novel, and NOT similar to existing LeetCode problems
- The problem should require deep algorithmic insight that is non-obvious
- Your REFERENCE SOLUTION must be 100% CORRECT and pass ALL test cases
- The problem should be HARD enough that Claude Sonnet 4.5 might fail 1-2 test cases when attempting to solve it
- The problem should have subtle edge cases or require careful implementation
- Test cases must be CORRECT - difficulty comes from the problem itself, NOT from wrong tests

CREATIVITY GUIDELINES:
- Combine multiple algorithmic concepts in unexpected ways (e.g., graph theory + number theory, dynamic programming + geometry)
- Use non-standard problem domains (e.g., game theory, computational geometry, string algorithms with constraints)
- Add subtle constraints that make standard approaches fail
- Create problems that require counter-intuitive optimizations
- Think about what makes problems hard for AI: ambiguous edge cases, multiple valid approaches with different complexities

TECHNICAL REQUIREMENTS:
1. Your REFERENCE SOLUTION must be 100% CORRECT and pass ALL 10-15 test cases
2. The problem should be HARD enough that when Claude Sonnet 4.5 tries to solve it FROM SCRATCH, it might fail 1-2 tests
3. Difficulty comes from ALGORITHMIC COMPLEXITY, not from incorrect test cases
4. Require deep, multi-step algorithmic thinking (Hard difficulty) - NOT artificial complexity from layering unrelated constraints
5. The problem statement MUST follow the LiveCodeBench template format EXACTLY
6. Use NAMED PARAMETERS ONLY (no *args, **kwargs, or unnamed parameters)
7. All parameters must be typed with Python type hints, and function return type must be specified
8. Include EXACTLY 10-15 comprehensive test cases using unittest that cover diverse scenarios
9. ALL TEST CASES MUST BE CORRECT - verify your reference solution passes every single test
10. Include 2-3 example test cases in the problem statement as assert statements (including edge cases)
11. Solution must be self-contained (no external dependencies, only standard library if needed)
12. All code must be inside the solve function (or classes defined above it)
13. No side effects, no print statements, no if __name__ == main in solution
14. NO sys.setrecursionlimit() at module level - if needed, put it INSIDE the function
15. Function signature MUST be in problem statement with full type hints

QUALITY REQUIREMENTS (CRITICAL - WILL BE AUTO-VALIDATED):
✅ YOUR REFERENCE SOLUTION MUST PASS ALL TESTS - verify this before submitting
✅ Test cases must be CORRECT - the difficulty is in solving the problem, not in guessing wrong test expectations
✅ Function signature MUST use Python type annotations: `def solve(*, nums: List[int], target: int) -> int:`
✅ Function MUST use NAMED PARAMETERS ONLY (with * before params) - NO positional args, NO *args, NO **kwargs
✅ Problem statement MUST be COMPLETELY UNAMBIGUOUS:
   - Specify exact input/output format
   - Clarify ALL edge cases (empty inputs, zeros, negatives, duplicates, etc.)
   - State explicitly what happens in boundary conditions
   - NO ambiguous phrases like "may or may not", "could be", "possibly"
✅ Include 2-3 example test cases WITH expected outputs IN THE PROBLEM STATEMENT:
   ```python
   # Example 1: Basic case
   assert solve(param1=value1, param2=value2) == expected_result
   
   # Example 2: Edge case
   assert solve(param1=value3, param2=value4) == expected_result2
   ```
✅ Test suite MUST have 10-15 MEANINGFULLY DIFFERENT test cases covering all scenarios
✅ EVERY test case MUST have actual assertions - NO empty tests with just 'pass'
✅ Include at least ONE stress test with large inputs (n > 1000) to verify scalability
✅ Algorithmic complexity should be INHERENT, not from layering unrelated constraints:
   - GOOD: Complex graph traversal, sophisticated DP, optimization problem
   - BAD: Combining sum + XOR + product constraints that don't naturally relate
✅ Focus on ONE sophisticated algorithmic challenge, not multiple unrelated requirements

VALIDATION: Your problem will be automatically validated. If it fails these checks, it will be REJECTED and you'll need to regenerate.

IMPORTANT: The goal is to create a problem that is ALGORITHMICALLY HARD to solve, not to trick with wrong test cases or ambiguous requirements.

Format your response EXACTLY as follows:

PROBLEM_NAME: (short-kebab-case-name)

PROBLEM_STATEMENT:
```
You are an expert Python programmer. You will be given a question (problem specification) and will generate a correct Python program that matches the specification and passes all tests. You will NOT return anything except for the program. Do not use the internet or any tools. Only use standard python library imports if needed, and include them above the solve function definition.

Write a Python solution within `solve` that returns [natural language description of return]

Question:

[Your detailed problem description here - make it challenging and algorithmic]

Format:

```python
def solve(*, param1: type1, param2: type2, ...) -> return_type:
   # TODO
```

Examples:
```python
# Example 1: [description]
assert solve(param1=value1, param2=value2) == expected_result

# Example 2: [description - edge case]
assert solve(param1=value3, param2=value4) == expected_result2

# Example 3: [description - typical case]
assert solve(param1=value5, param2=value6) == expected_result3
```

Constraints:
- 1 <= param1 <= 10^5
- [Specify all parameter constraints clearly]
```

SOLUTION:
```python
def solve(*, param1: type1, param2: type2, ...) -> return_type:
    # Your complete solution here
    pass
```

TEST_CASES:
```python
import unittest
from src.main import solve

class TestProblemName(unittest.TestCase):
    def test_case_1(self):
        self.assertEqual(solve(param1=val1, param2=val2), expected)
    
    # ... 10-15 total test methods covering edge cases, boundary conditions, normal cases
    
if __name__ == "__main__":
    unittest.main()
```

METADATA:
```json
{
  "name": "problem-name",
  "entry_point": "solve",
  "subdomain": "code-generation",
  "dependencies": {}
}
```

CRITICAL REQUIREMENTS:
- Use 'solve' as the function name (entry_point must be "solve")
- Use named parameters with type hints
- Problem statement must follow the template format exactly
- Include example assert statements in the problem statement
- Make it original, creative, and algorithmically challenging
- Think like a competitive programmer creating a problem to stump the best AI models
- Avoid common patterns - be creative and unexpected in your problem design

🚨 MOST IMPORTANT: VERIFY YOUR SOLUTION IS CORRECT! 🚨
Before submitting, mentally trace through your solution with the test cases.
Ensure your solution logic is correct and will pass ALL test cases you create.
If your solution fails even ONE test case, the entire problem will be REJECTED.
Double-check edge cases, boundary conditions, and your algorithm logic.
Your golden solution MUST be 100% correct - this is non-negotiable."""

        response = self.model.generate_content(prompt)
        text = response.text
        
        # Extract problem name
        name_match = re.search(r'PROBLEM_NAME:\s*(.+)', text)
        if not name_match:
            raise ValueError("Could not extract problem name")
        problem_name = name_match.group(1).strip()
        
        # Extract sections
        problem_match = re.search(r'PROBLEM_STATEMENT:\s*```(?:txt)?\n(.*?)```', text, re.DOTALL)
        solution_match = re.search(r'SOLUTION:\s*```python\n(.*?)```', text, re.DOTALL)
        test_match = re.search(r'TEST_CASES:\s*```python\n(.*?)```', text, re.DOTALL)
        metadata_match = re.search(r'METADATA:\s*```json\n(.*?)```', text, re.DOTALL)
        
        if not all([problem_match, solution_match, test_match, metadata_match]):
            raise ValueError("Could not extract all required sections from response")
        
        problem_txt = problem_match.group(1).strip()
        main_py = solution_match.group(1).strip()
        test_py = test_match.group(1).strip()
        metadata = json.loads(metadata_match.group(1))
        
        # Extract and set the correct entry point from the solution code
        entry_point = self._extract_entry_point(main_py)
        metadata['entry_point'] = entry_point
        
        # Ensure test file has proper imports
        test_py = self._ensure_test_imports(test_py, entry_point)
        
        # Ensure all required fields are present
        if 'difficulty' not in metadata:
            metadata['difficulty'] = 'Hard'
        if 'subdomain' not in metadata:
            metadata['subdomain'] = 'code-generation'
        if 'dependencies' not in metadata:
            metadata['dependencies'] = {}
        
        # Validate test count
        test_count = len(re.findall(r'def test_', test_py))
        if test_count < 10:
            # Regenerate with explicit instruction
            return self._regenerate_with_more_tests(problem_name, problem_txt, main_py, test_py, metadata, 10)
        
        return problem_name, problem_txt, main_py, test_py, metadata
    
    def fix_incorrect_solution(
        self, 
        problem_txt: str, 
        main_py: str, 
        test_py: str, 
        test_output: str,
        attempt: int = 1,
        fix_history: list = None
    ) -> str:
        """
        Ask the LLM to fix an incorrect solution based on test failures.
        
        Args:
            problem_txt: The problem statement
            main_py: The incorrect solution code
            test_py: The test cases
            test_output: The test execution output showing failures
            attempt: Which attempt this is (1-3)
            fix_history: List of previous fix attempts and their results
            
        Returns:
            Fixed solution code
        """
        # Build history context
        history_context = ""
        if fix_history and len(fix_history) > 0:
            history_context = "\n\nPREVIOUS FIX ATTEMPTS (that didn't work):\n"
            for prev in fix_history:
                history_context += f"\nAttempt {prev['attempt']}: {prev['failed']}/{prev['passed']+prev['failed']} tests still failed\n"
                history_context += f"Output: {prev['output'][:200]}...\n"  # First 200 chars
            history_context += "\n⚠️ DO NOT repeat the same approach! Try something different!\n"
        
        prompt = f"""Your previous solution FAILED the test cases. You need to fix it.

ATTEMPT {attempt}/3{history_context}

PROBLEM STATEMENT:
```
{problem_txt}
```

YOUR CURRENT SOLUTION (that's failing):
```python
{main_py}
```

TEST CASES:
```python
{test_py}
```

TEST OUTPUT (SHOWING FAILURES):
```
{test_output}
```

CRITICAL: Analyze why your solution failed and fix it!
- Read the test output carefully to understand what went wrong
- Identify the bug in your logic
- If this is attempt 2 or 3, try a DIFFERENT approach than before
- Fix the solution to pass ALL test cases
- Do NOT change the function signature
- Do NOT modify the test cases
- Return ONLY the fixed solution code

Respond with ONLY the corrected Python code (no explanations, no markdown):
"""
        
        response = self.model.generate_content(prompt)
        fixed_code = response.text.strip()
        
        # Clean up markdown if present
        if '```python' in fixed_code:
            fixed_code = re.search(r'```python\n(.*?)```', fixed_code, re.DOTALL).group(1).strip()
        elif '```' in fixed_code:
            fixed_code = re.search(r'```\n(.*?)```', fixed_code, re.DOTALL).group(1).strip()
        
        return fixed_code
    
    def generate_self_repair_problem(self) -> Tuple[str, str, str, str, str, str, Dict[str, Any]]:
        """
        Generate a self-repair problem
        
        Returns: (problem_name, problem_txt, buggy_py, error_txt, main_py, test_py, metadata)
        """
        feedback = self._get_generation_feedback()
        
        prompt = feedback + """You are an expert at creating subtle, realistic bugs that challenge even the most advanced AI models like Claude Sonnet 4.5.

CRITICAL SUCCESS CRITERIA:
- The bug MUST be subtle, realistic, and non-obvious (not simple syntax errors)
- The bug should be the kind that experienced programmers make in real code
- Claude Sonnet 4.5 should struggle to identify and fix the bug
- The bug should pass some tests but fail others in non-obvious ways

BUG CREATIVITY GUIDELINES:
- Off-by-one errors in complex loop conditions
- Incorrect handling of edge cases (empty inputs, single elements, duplicates)
- Subtle logic errors in conditional statements
- Wrong operator precedence or comparison operators
- Incorrect variable updates in nested loops
- Missing or incorrect base cases in recursion
- Subtle type conversion issues
- Boundary condition errors in algorithms

TECHNICAL REQUIREMENTS:
1. Create a difficult graduate-level coding problem that challenges Claude Sonnet 4.5
2. Provide a buggy implementation with a realistic, subtle, non-obvious bug
3. Include error feedback in EXACTLY ONE of these three formats:
   
   **Wrong Answer Format:**
   ```
   The above code is incorrect and does not pass the testcase.
   Input: {input}
   Output: {output}
   Expected: {expected}
   ```
   
   **Time Limit Exceeded Format:**
   ```
   The above code is incorrect and exceeds the time limit.
   Input: {input}
   ```
   
   **Runtime Error Format:**
   ```
   The above code is incorrect and has a runtime error.
   Input: {input}
   Error Message: {error}
   ```

4. Provide the correct solution
5. Include EXACTLY 5-10 comprehensive test cases using unittest
6. Test cases must import from src.main (e.g., "from src.main import count")
7. The bug should be challenging to identify and fix
8. Make the bug realistic - something a human programmer would actually write
9. The buggy code should look plausible and almost correct at first glance

Format your response EXACTLY as follows:

PROBLEM_NAME: (short-kebab-case-name)

PROBLEM_STATEMENT:
```
[Natural language problem description with function signature like "def solve(...):" or "def function_name(...):"]
```

BUGGY_CODE:
```python
[Buggy implementation with realistic bug - just the function]
```

ERROR_FEEDBACK:
```
[Error message in EXACTLY one of the three formats above]
```

CORRECT_SOLUTION:
```python
[Complete working solution - just the function]
```

TEST_CASES:
```python
import unittest
from src.main import function_name

class TestProblemName(unittest.TestCase):
    def test_case_1(self):
        self.assertEqual(function_name(...), ...)
    
    # ... 5-10 total test methods
    
if __name__ == "__main__":
    unittest.main()
```

METADATA:
```json
{
  "name": "problem-name",
  "entry_point": "function_name",
  "subdomain": "self-repair",
  "difficulty": "Hard",
  "dependencies": {}
}
```

Make the bug subtle and the problem challenging.

🚨 MOST IMPORTANT: VERIFY YOUR CORRECT SOLUTION IS 100% CORRECT! 🚨
Before submitting, mentally trace through your CORRECT_SOLUTION with the test cases.
Ensure your solution logic is correct and will pass ALL test cases you create.
If your solution fails even ONE test case, the entire problem will be REJECTED.
Double-check edge cases, boundary conditions, and your algorithm logic.
Your correct solution MUST be perfect - this is non-negotiable."""

        response = self.model.generate_content(prompt)
        text = response.text
        
        # Extract problem name
        name_match = re.search(r'PROBLEM_NAME:\s*(.+)', text)
        if not name_match:
            raise ValueError("Could not extract problem name")
        problem_name = name_match.group(1).strip()
        
        # Extract sections
        problem_match = re.search(r'PROBLEM_STATEMENT:\s*```(?:txt)?\n(.*?)```', text, re.DOTALL)
        buggy_match = re.search(r'BUGGY_CODE:\s*```python\n(.*?)```', text, re.DOTALL)
        error_match = re.search(r'ERROR_FEEDBACK:\s*```(?:txt)?\n(.*?)```', text, re.DOTALL)
        solution_match = re.search(r'CORRECT_SOLUTION:\s*```python\n(.*?)```', text, re.DOTALL)
        test_match = re.search(r'TEST_CASES:\s*```python\n(.*?)```', text, re.DOTALL)
        metadata_match = re.search(r'METADATA:\s*```json\n(.*?)```', text, re.DOTALL)
        
        if not all([problem_match, buggy_match, error_match, solution_match, test_match, metadata_match]):
            raise ValueError("Could not extract all required sections from response")
        
        problem_txt = problem_match.group(1).strip()
        buggy_py = buggy_match.group(1).strip()
        error_txt = error_match.group(1).strip()
        main_py = solution_match.group(1).strip()
        test_py = test_match.group(1).strip()
        metadata = json.loads(metadata_match.group(1))
        
        # Extract and set the correct entry point from the solution code
        entry_point = self._extract_entry_point(main_py)
        metadata['entry_point'] = entry_point
        
        # Ensure test file has proper imports
        test_py = self._ensure_test_imports(test_py, entry_point)
        
        # Ensure all required fields are present
        if 'difficulty' not in metadata:
            metadata['difficulty'] = 'Hard'
        if 'subdomain' not in metadata:
            metadata['subdomain'] = 'self-repair'
        if 'dependencies' not in metadata:
            metadata['dependencies'] = {}
        
        # Validate test count
        test_count = len(re.findall(r'def test_', test_py))
        if test_count < 5:
            # Regenerate with explicit instruction
            return self._regenerate_self_repair_with_more_tests(
                problem_name, problem_txt, buggy_py, error_txt, main_py, test_py, metadata, 5
            )
        
        return problem_name, problem_txt, buggy_py, error_txt, main_py, test_py, metadata
    
    def _regenerate_with_more_tests(
        self, problem_name: str, problem_txt: str, main_py: str, 
        test_py: str, metadata: Dict[str, Any], min_tests: int
    ) -> Tuple[str, str, str, str, Dict[str, Any]]:
        """Regenerate test cases to meet minimum requirement"""
        prompt = f"""Given this coding problem, generate {min_tests} comprehensive test cases.

Problem:
{problem_txt}

Solution:
```python
{main_py}
```

Generate a complete unittest file with EXACTLY {min_tests} or more test methods covering:
- Edge cases
- Boundary conditions
- Normal cases
- Error cases

Return ONLY the complete test file code in Python."""

        response = self.model.generate_content(prompt)
        text = response.text
        
        # Extract code block
        code_match = re.search(r'```python\n(.*?)```', text, re.DOTALL)
        if code_match:
            test_py = code_match.group(1).strip()
        
        # Ensure imports are present
        entry_point = metadata.get('entry_point', 'solve')
        test_py = self._ensure_test_imports(test_py, entry_point)
        
        return problem_name, problem_txt, main_py, test_py, metadata
    
    def _regenerate_self_repair_with_more_tests(
        self, problem_name: str, problem_txt: str, buggy_py: str,
        error_txt: str, main_py: str, test_py: str, 
        metadata: Dict[str, Any], min_tests: int
    ) -> Tuple[str, str, str, str, str, str, Dict[str, Any]]:
        """Regenerate test cases for self-repair to meet minimum requirement"""
        prompt = f"""Given this self-repair problem, generate {min_tests} comprehensive test cases.

Problem:
{problem_txt}

Correct Solution:
```python
{main_py}
```

Generate a complete unittest file with EXACTLY {min_tests} or more test methods.

Return ONLY the complete test file code in Python."""

        response = self.model.generate_content(prompt)
        text = response.text
        
        # Extract code block
        code_match = re.search(r'```python\n(.*?)```', text, re.DOTALL)
        if code_match:
            test_py = code_match.group(1).strip()
        
        # Ensure imports are present
        entry_point = metadata.get('entry_point', 'solve')
        test_py = self._ensure_test_imports(test_py, entry_point)
        
        return problem_name, problem_txt, buggy_py, error_txt, main_py, test_py, metadata


# Singleton instance
gemini_service = GeminiService()

