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
            entry_point = parsed["entry_point"]
            
            # CRITICAL: Ensure problem_txt follows LiveCodeBench format
            problem_txt = self._ensure_livecode_format(problem_txt, main_py, entry_point)
            
            metadata = {
                "name": problem_name,
                "difficulty": "Hard",
                "subdomain": "code-generation",  # MUST be code-generation, not category
                "generator": "claude",
                "model": self.model,
                "entry_point": entry_point,
                "dependencies": {}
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
                "difficulty": "Hard",
                "subdomain": "self-repair",  # MUST be self-repair, not category
                "generator": "claude",
                "model": self.model,
                "entry_point": parsed["entry_point"],
                "dependencies": {}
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
        from app.services.prompt_templates import get_fix_solution_prompt
        prompt = get_fix_solution_prompt(problem_txt, main_py, test_py, test_output, attempt, fix_history)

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
        from app.services.prompt_templates import get_code_generation_prompt
        return get_code_generation_prompt(validation_feedback)

    def _get_self_repair_prompt(self) -> str:
        """Get prompt for self-repair problems."""
        from app.services.prompt_templates import get_self_repair_prompt
        return get_self_repair_prompt()

    def _ensure_livecode_format(self, problem_txt: str, main_py: str, entry_point: str) -> str:
        """
        Ensure problem.txt follows the exact LiveCodeBench format.
        
        If the generated problem_txt is missing the required preamble or Format section,
        this function adds them. This is CRITICAL for Claude to know it must define 'solve'.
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
            signature = f"def {entry_point}(*, ) -> :"
        
        # Extract return type description
        return_match = re.search(r'->\s*(\w+)', signature)
        return_type = return_match.group(1) if return_match else "the result"
        
        # Build properly formatted problem_txt
        if not has_preamble:
            question_match = re.search(r'Question:\s*(.*?)(?=Format:|Constraints:|Example|$)', problem_txt, re.DOTALL | re.IGNORECASE)
            if question_match:
                question = question_match.group(1).strip()
                problem_txt = re.sub(r'Question:\s*', '', problem_txt, count=1, flags=re.IGNORECASE)
            else:
                question = problem_txt
            
            problem_txt = f"""{PREAMBLE}

Write a Python solution within `solve` that returns {return_type}.

Question:
{question}
"""
        
        # Ensure Format section exists
        if not has_format:
            if re.search(r'Format:', problem_txt, re.IGNORECASE):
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
                    problem_txt += f"""

Format:
```python
{signature}
    # TODO
```
"""
        
        return problem_txt.strip()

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
        
        # Extract problem statement - try ~~~ first (our format), then fallback to ```
        problem_match = re.search(
            r"PROBLEM_STATEMENT:\s*~~~\n?(.*?)~~~",
            content,
            re.DOTALL,
        )
        if not problem_match:
            # Fallback to ``` or just content until next section
            problem_match = re.search(
                r"PROBLEM_STATEMENT:\s*\n(.*?)(?=BUGGY_CODE:|SOLUTION:)",
                content,
                re.DOTALL,
            )
        problem_statement = problem_match.group(1).strip() if problem_match else ""
        
        # Clean up any remaining ``` markers from problem statement
        problem_statement = re.sub(r'^```\w*\n?', '', problem_statement)
        problem_statement = re.sub(r'\n?```$', '', problem_statement)

        # Extract solution
        solution_match = re.search(
            r"SOLUTION:\s*\n```python\s*\n(.*?)\n```", content, re.DOTALL
        )
        solution = solution_match.group(1).strip() if solution_match else ""

        # Extract tests - try TEST_CASES first (our format), then TESTS
        tests_match = re.search(
            r"TEST_CASES:\s*\n```python\s*\n(.*?)\n```", content, re.DOTALL
        )
        if not tests_match:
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
            response = self.client.messages.create(
                model=self.model,
                max_tokens=8192,
                temperature=0.3,
                messages=[{"role": "user", "content": prompt}]
            )
            text = response.content[0].text
            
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
