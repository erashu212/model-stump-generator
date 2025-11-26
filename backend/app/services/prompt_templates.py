"""
Shared prompt templates for problem generation.
Used by both Gemini and Claude services to ensure consistency.
"""

def get_code_generation_prompt(validation_feedback: str = "") -> str:
    """
    Get the prompt for code generation problems.
    
    Args:
        validation_feedback: Feedback from previous validation attempts (if any)
    
    Returns:
        The complete prompt string
    """
    # Build the prompt - validation feedback at top if present
    if validation_feedback:
        prompt = f"""🚨 FIX THESE ISSUES FROM YOUR PREVIOUS ATTEMPT:
{validation_feedback}

"""
    else:
        prompt = ""
    
    prompt += """Create a challenging algorithmic coding problem. Follow this EXACT format:

PROBLEM_NAME: your-unique-descriptive-name-here
(IMPORTANT: Create a UNIQUE, DESCRIPTIVE name that reflects the problem's core algorithm/concept. 
Examples of GOOD names: max-subarray-with-k-distinct, shortest-path-with-teleports, optimal-binary-tree-merge
Do NOT use generic names like "problem", "solution", "test", or copy example names!)

PROBLEM_STATEMENT:
~~~
You are an expert Python programmer. You will be given a question (problem specification) and will generate a correct Python program that matches the specification and passes all tests.

Question:
[Describe the problem clearly - what needs to be computed/returned]

Format:

    def solve(*, param1: Type1, param2: Type2) -> ReturnType:
        # TODO

Examples:

    # Example 1: [description]
    assert solve(param1=value1, param2=value2) == expected1

    # Example 2: [edge case]
    assert solve(param1=value3, param2=value4) == expected2

    # Example 3: [another case]
    assert solve(param1=value5, param2=value6) == expected3

Constraints:
- 1 <= n <= 10^5
- [other constraints]

Edge Cases:
- Empty input returns X
- Single element returns Y
- [other edge cases]
~~~

SOLUTION:
```python
def solve(*, param1: Type1, param2: Type2) -> ReturnType:
    # Complete working solution
    pass
```

TEST_CASES:
```python
import unittest
from src.main import solve

class TestSolution(unittest.TestCase):
    def test_example1(self):
        self.assertEqual(solve(param1=v1, param2=v2), expected)
    
    def test_example2(self):
        self.assertEqual(solve(param1=v3, param2=v4), expected)
    
    # Add 10-15 test methods total
    
    def test_stress_large_input(self):
        # Test with n > 1000
        self.assertEqual(solve(...), expected)

if __name__ == "__main__":
    unittest.main()
```

METADATA:
```json
{"name": "problem-name", "entry_point": "solve", "subdomain": "code-generation", "dependencies": {}}
```

REQUIREMENTS:
1. PROBLEM_STATEMENT must include: Format section with function signature, Examples section with 2-3 assert statements, Constraints section
2. Use ONLY named parameters with * (e.g., def solve(*, nums: List[int]) -> int:)
3. Include 10-15 test cases with real assertions (no empty pass tests)
4. Your solution MUST pass all tests - verify before submitting
5. Make it algorithmically challenging (DP, graphs, etc.)"""
    
    return prompt


def get_self_repair_prompt(validation_feedback: str = "") -> str:
    """
    Get the prompt for self-repair problems.
    
    Args:
        validation_feedback: Feedback from previous validation attempts (if any)
    
    Returns:
        The complete prompt string
    """
    if validation_feedback:
        prompt = f"""🚨 FIX THESE ISSUES FROM YOUR PREVIOUS ATTEMPT:
{validation_feedback}

"""
    else:
        prompt = ""
    
    prompt += """Create a self-repair coding problem with buggy code. Follow this EXACT format:

PROBLEM_NAME: your-unique-descriptive-name-here
(IMPORTANT: Create a UNIQUE, DESCRIPTIVE name that reflects the problem's core algorithm/concept.
Examples of GOOD names: fix-cycle-detection-dfs, repair-lru-cache-eviction, debug-dijkstra-negative-weights
Do NOT use generic names like "problem", "solution", "test", or copy example names!)

PROBLEM_STATEMENT:
~~~
Question:
[Describe the problem clearly]

Format:

    def solve(*, param1: Type1) -> ReturnType:
        # TODO

Examples:

    assert solve(param1=value1) == expected1
    assert solve(param1=value2) == expected2

Constraints:
- [constraints]
~~~

BUGGY_CODE:
```python
def solve(*, param1: Type1) -> ReturnType:
    # Subtly broken implementation
    pass
```

ERROR_MESSAGE:
The above code is incorrect and does not pass the testcase.
Input: [specific input]
Output: [actual wrong output]
Expected: [expected output]

SOLUTION:
```python
def solve(*, param1: Type1) -> ReturnType:
    # Correct implementation
    pass
```

TEST_CASES:
```python
import unittest
from src.main import solve

class TestSolution(unittest.TestCase):
    def test_failing_case(self):
        # The case that exposes the bug
        self.assertEqual(solve(...), expected)
    
    # Add 5-10 test methods total

if __name__ == "__main__":
    unittest.main()
```

METADATA:
```json
{"name": "problem-name", "entry_point": "solve", "subdomain": "self-repair", "dependencies": {}}
```

REQUIREMENTS:
1. Bug should be subtle (logic error, off-by-one, edge case) - not syntax error
2. Error message must show specific failing input/output
3. Include 5-10 test cases
4. Your SOLUTION must pass all tests"""
    
    return prompt


def get_fix_solution_prompt(
    problem_txt: str,
    main_py: str, 
    test_py: str,
    test_output: str,
    attempt: int,
    fix_history: list = None
) -> str:
    """
    Get the prompt for fixing an incorrect solution.
    
    Args:
        problem_txt: The problem statement
        main_py: The current (failing) solution
        test_py: The test cases
        test_output: The test failure output
        attempt: Current attempt number
        fix_history: List of previous fix attempts
    
    Returns:
        The prompt for fixing the solution
    """
    # Build history context
    history_context = ""
    if fix_history and len(fix_history) > 0:
        history_context = "\n\nPREVIOUS FAILED ATTEMPTS:\n"
        for prev in fix_history:
            history_context += f"Attempt {prev['attempt']}: Still failed {prev['failed']} tests\n"
        history_context += "⚠️ Try a DIFFERENT approach this time!\n"
    
    return f"""Your solution FAILED. Fix it now.

ATTEMPT {attempt}/5{history_context}

PROBLEM:
{problem_txt}

YOUR FAILING SOLUTION:
```python
{main_py}
```

TEST FAILURES:
{test_output}

Provide ONLY the corrected Python code. No explanations."""

