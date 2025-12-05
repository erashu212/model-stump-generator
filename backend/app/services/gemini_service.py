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
    
    def _ensure_livecode_format(self, problem_txt: str, main_py: str, entry_point: str) -> str:
        """
        Ensure problem.txt follows the exact LiveCodeBench format.
        
        If the generated problem_txt is missing the required preamble or Format section,
        this function adds them. This is CRITICAL for Claude to know it must define 'solve'.
        
        Args:
            problem_txt: The generated problem text
            main_py: The solution code (to extract function signature)
            entry_point: The function name (should be 'solve')
            
        Returns:
            Properly formatted problem_txt following LiveCodeBench template
        """
        PREAMBLE = """You are an expert Python programmer. You will be given a question (problem specification) and will generate a correct Python program that matches the specification and passes all tests. You will NOT return anything except for the program. Do not use the internet or any tools. Only use standard python library imports if needed, and include them above the solve function definition."""
        
        # Check if preamble already exists
        has_preamble = "You are an expert Python programmer" in problem_txt
        
        # Check if Format section with def solve exists
        has_format = re.search(r'Format:\s*```python\s*def\s+solve\s*\(', problem_txt, re.IGNORECASE)
        
        if has_preamble and has_format:
            return problem_txt  # Already correct
        
        # Extract function signature from main_py
        sig_match = re.search(r'(def\s+solve\s*\([^)]*\)\s*(?:->\s*[^:]+)?:)', main_py)
        if sig_match:
            signature = sig_match.group(1)
        else:
            signature = f"def {entry_point}(*, ) -> :"  # Fallback
        
        # Extract return type description from signature
        return_match = re.search(r'->\s*(\w+)', signature)
        return_type = return_match.group(1) if return_match else "the result"
        
        # Build the properly formatted problem_txt
        if not has_preamble:
            # Need to add preamble and restructure
            
            # Find if there's already a Question: section
            question_match = re.search(r'Question:\s*(.*?)(?=Format:|Constraints:|Example|$)', problem_txt, re.DOTALL | re.IGNORECASE)
            
            if question_match:
                question = question_match.group(1).strip()
                # Remove the Question: prefix from original
                problem_txt = re.sub(r'Question:\s*', '', problem_txt, count=1, flags=re.IGNORECASE)
            else:
                question = problem_txt
            
            # Build new format
            formatted = f"""{PREAMBLE}

Write a Python solution within `solve` that returns {return_type}.

Question:
{question}
"""
            problem_txt = formatted
        
        # Ensure Format section exists
        if not has_format:
            # Check if there's already a Format: section (but without proper solve)
            if re.search(r'Format:', problem_txt, re.IGNORECASE):
                # Replace existing Format section
                problem_txt = re.sub(
                    r'Format:.*?(?=\n\n|Example|Constraints:|$)',
                    f"""Format:
```python
{signature}
    # TODO
```
""",
                    problem_txt,
                    flags=re.DOTALL | re.IGNORECASE
                )
            else:
                # Find where to insert Format section (before Examples or at end)
                example_match = re.search(r'\n(Example\s*\d*:)', problem_txt, re.IGNORECASE)
                if example_match:
                    insert_pos = example_match.start()
                    format_section = f"""
Format:
```python
{signature}
    # TODO
```

"""
                    problem_txt = problem_txt[:insert_pos] + format_section + problem_txt[insert_pos:]
                else:
                    # Append at end before any examples
                    problem_txt += f"""

Format:
```python
{signature}
    # TODO
```
"""
        
        return problem_txt.strip()
    
    def generate_code_generation_problem(self, validation_feedback: str = "") -> Tuple[str, str, str, str, Dict[str, Any]]:
        """
        Generate a code-generation problem
        
        Args:
            validation_feedback: Feedback from previous validation attempts (if any)
        
        Returns: (problem_name, problem_txt, main_py, test_py, metadata)
        """
        from app.services.prompt_templates import get_code_generation_prompt
        prompt = get_code_generation_prompt(validation_feedback)

        response = self.model.generate_content(prompt)
        text = response.text
        
        # Extract problem name
        name_match = re.search(r'PROBLEM_NAME:\s*(.+)', text)
        if not name_match:
            raise ValueError("Could not extract problem name")
        problem_name = name_match.group(1).strip()
        
        # Extract sections - PROBLEM_STATEMENT uses ~~~ to avoid nested code block issues
        problem_match = re.search(r'PROBLEM_STATEMENT:\s*~~~\n?(.*?)~~~', text, re.DOTALL)
        if not problem_match:
            # Fallback to ``` if LLM didn't follow ~~~ format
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
        
        # CRITICAL: Ensure problem_txt follows LiveCodeBench format
        # If missing the preamble or Format section, add them
        problem_txt = self._ensure_livecode_format(problem_txt, main_py, entry_point)
        metadata['entry_point'] = entry_point
        
        # Ensure test file has proper imports
        test_py = self._ensure_test_imports(test_py, entry_point)
        
        # Ensure all required fields are present and CORRECT
        # IMPORTANT: subdomain must be "code-generation", NOT the problem category!
        metadata['difficulty'] = 'Hard'
        metadata['subdomain'] = 'code-generation'  # Always override - LLM often puts category here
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
            attempt: Which attempt this is (1-5)
            fix_history: List of previous fix attempts and their results
            
        Returns:
            Fixed solution code
        """
        from app.services.prompt_templates import get_fix_solution_prompt
        prompt = get_fix_solution_prompt(problem_txt, main_py, test_py, test_output, attempt, fix_history)
        
        response = self.model.generate_content(prompt)
        fixed_code = response.text.strip()
        
        # Clean up markdown if present
        if '```python' in fixed_code:
            fixed_code = re.search(r'```python\n(.*?)```', fixed_code, re.DOTALL).group(1).strip()
        elif '```' in fixed_code:
            fixed_code = re.search(r'```\n(.*?)```', fixed_code, re.DOTALL).group(1).strip()
        
        return fixed_code
    
    def generate_self_repair_problem(self, validation_feedback: str = "") -> Tuple[str, str, str, str, str, str, Dict[str, Any]]:
        """
        Generate a self-repair problem
        
        Args:
            validation_feedback: Feedback from previous validation attempts (if any)
        
        Returns: (problem_name, problem_txt, buggy_py, error_txt, main_py, test_py, metadata)
        """
        from app.services.prompt_templates import get_self_repair_prompt
        prompt = get_self_repair_prompt(validation_feedback)
        
        # Add extra context for self-repair
        prompt += """

ADDITIONAL REQUIREMENTS FOR SELF-REPAIR:
- Bug should be subtle and realistic
- Include error feedback showing exactly what failed
- Correct solution MUST pass all tests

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
        
        # Ensure all required fields are present and CORRECT
        # IMPORTANT: subdomain must be "self-repair", NOT the problem category!
        metadata['difficulty'] = 'Hard'
        metadata['subdomain'] = 'self-repair'  # Always override - LLM often puts category here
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
    
    def fix_problem_with_feedback(
        self,
        problem_txt: str,
        main_py: str,
        test_py: str,
        semantic_feedback: str
    ) -> Optional[Dict[str, str]]:
        """
        Fix problem based on semantic validation feedback.
        
        Args:
            problem_txt: Current problem statement
            main_py: Current solution
            test_py: Current tests
            semantic_feedback: Feedback from semantic validator
            
        Returns:
            Dict with fixed files or None if fix failed
        """
        prompt = f"""Fix this coding problem based on the semantic validation feedback.

CURRENT PROBLEM:
{problem_txt}

CURRENT SOLUTION:
```python
{main_py}
```

CURRENT TESTS:
```python
{test_py}
```

SEMANTIC VALIDATION FEEDBACK:
{semantic_feedback}

Fix ALL the issues mentioned above. Return the corrected files in this format:

FIXED_PROBLEM:
~~~
<corrected problem statement with:
- Clear constraints (e.g., "1 <= n <= 10^5", "0 <= values[i] <= 100")
- Edge case behavior (empty input, zeros, negatives)
- 2-3 example test cases with explanations>
~~~

FIXED_SOLUTION:
```python
<corrected solution with HUMAN-LIKE comments:
- At most 1-2 brief comments explaining the algorithm
- NO verbose step-by-step comments
- NO "thinking out loud" comments
- Code should be clean and self-documenting>
```

FIXED_TESTS:
```python
<corrected tests with HUMAN-LIKE style:
- Descriptive test method names (test_empty_input, test_single_element, etc.)
- NO comments explaining what the test does
- NO multi-line reasoning comments
- Just clean assertEqual/assertTrue statements>
```

CRITICAL REQUIREMENTS:
1. Add missing constraints to problem statement (input ranges, types, edge cases)
2. Fix any algorithm bugs in solution
3. Fix incorrect expected values in tests - VERIFY EACH ONE MANUALLY
4. Ensure solution passes ALL tests
5. Keep the same function signature
6. Comments must look HUMAN-WRITTEN, not AI-generated
7. NEVER use ambiguous variable names: l (looks like 1), O (looks like 0), I (looks like 1)
   Use: length/lst/items instead of l, output/result instead of O, idx/index instead of I
8. Solution must implement EXACTLY what problem asks - NO extra logic not in problem statement
9. Problem complexity must come from ALGORITHM, not from narrative/story framing
10. Problem statement should be CONCISE (max 2-3 paragraphs) - remove unnecessary narrative"""

        try:
            response = self.model.generate_content(prompt)
            text = response.text
            
            # Extract fixed problem
            problem_match = re.search(r'FIXED_PROBLEM:\s*~~~\s*(.*?)~~~', text, re.DOTALL)
            if not problem_match:
                problem_match = re.search(r'FIXED_PROBLEM:\s*```(?:txt)?\s*(.*?)```', text, re.DOTALL)
            
            # Extract fixed solution
            solution_match = re.search(r'FIXED_SOLUTION:\s*```python\s*(.*?)```', text, re.DOTALL)
            
            # Extract fixed tests
            test_match = re.search(r'FIXED_TESTS:\s*```python\s*(.*?)```', text, re.DOTALL)
            
            result = {}
            
            if problem_match:
                result['problem_txt'] = problem_match.group(1).strip()
            else:
                result['problem_txt'] = problem_txt  # Keep original
                
            if solution_match:
                result['main_py'] = solution_match.group(1).strip()
            else:
                result['main_py'] = main_py
                
            if test_match:
                result['test_py'] = test_match.group(1).strip()
                # Ensure test imports
                entry_point = self._extract_entry_point(result['main_py'])
                result['test_py'] = self._ensure_test_imports(result['test_py'], entry_point)
            else:
                result['test_py'] = test_py
            
            return result
            
        except Exception as e:
            print(f"Error fixing problem: {e}", flush=True)
            return None


# Singleton instance
gemini_service = GeminiService()

