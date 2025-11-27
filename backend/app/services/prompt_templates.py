"""
Shared prompt templates for problem generation.
The generated problem.txt must follow the EXACT required format.
"""

def get_code_generation_prompt(validation_feedback: str = "") -> str:
    """
    Get the prompt for code generation problems.
    """
    if validation_feedback:
        prompt = f"""🚨 FIX THESE ISSUES:
{validation_feedback}

"""
    else:
        prompt = ""
    
    import random
    
    categories = [
        "String Manipulation",
        "Dynamic Programming", 
        "Tree/Graph Algorithms",
        "Array/Sequence",
        "Math/Number Theory",
        "Combinatorics",
        "Bit Manipulation",
        "Stack/Queue",
        "Heap/Priority Queue",
        "Greedy Algorithms",
        "Binary Search",
        "Segment Tree/BIT",
        "Union Find",
        "Geometry",
        "Game Theory",
    ]
    selected_category = random.choice(categories)
    
    themes = [
        "warehouse logistics", "social network analysis", "stock trading",
        "DNA sequence analysis", "chess puzzles", "music playlist",
        "delivery routes", "memory allocation", "compiler optimization",
        "network packets", "image compression", "text encryption",
        "resource scheduling", "auction bidding", "sensor data",
        "flight booking", "parking management", "elevator scheduling",
    ]
    selected_theme = random.choice(themes)
    
    prompt += f"""Create an ORIGINAL competitive programming problem.

CATEGORY: {selected_category}
THEME: {selected_theme}

=== CRITICAL: HUMAN-LIKE CODE ===

Your code and comments MUST look human-written, NOT AI-generated:

❌ BAD (AI-style verbose comments):
```python
def test_example1(self):
    # 7 passengers to go 0->2
    # Direct route: capacity 10, cost 10 -> can take all 7 for cost 70
    # But 0->1->2: only 5 capacity at cost 2+? wait no 1->2 doesn't exist
    # Route 0->1 cap 5 cost 2, route 0->2 cap 10 cost 10
    # Best: send 5 via 0->1... but 1->2 doesn't exist, so must use direct
    # Actually only 0->2 direct works, so 7*10=70... but answer is 65
    self.assertEqual(solve(...), 65)
```

✅ GOOD (human-style minimal comments):
```python
def test_basic(self):
    self.assertEqual(solve(n=7, routes=[[0,1,5,2],[0,2,10,10]]), 65)

def test_single_route(self):
    self.assertEqual(solve(n=3, routes=[[0,1,5,1]]), 3)

def test_no_path(self):
    self.assertEqual(solve(n=5, routes=[]), -1)
```

COMMENT RULES:
- NO "thinking out loud" comments
- NO explaining what the test does (the test name says it)
- NO multi-line reasoning comments
- At most 1 short comment per test if truly needed
- Solution code: brief algorithm comments only, not step-by-step

=== GENERATE THESE SECTIONS ===

PROBLEM_NAME: creative-name-here

PROBLEM_STATEMENT:
~~~
You are an expert Python programmer. You will be given a question (problem specification) and will generate a correct Python program that matches the specification and passes all tests. You will NOT return anything except for the program. Do not use the internet or any tools. Only use standard python library imports if needed, and include them above the solve function definition.

Write a Python solution within `solve` that returns <natural language description of what to return>

Question:
<your problem description here - concise, 2-4 paragraphs>

Format:
```python
def solve(*, param1: Type1, param2: Type2) -> ReturnType:
    # TODO
```

<example test cases - only 2-3 examples>
~~~

SOLUTION:
```python
def solve(*, param1: Type1, param2: Type2) -> ReturnType:
    # Brief algorithm description (1-2 lines max)
    pass
```

TEST_CASES:
```python
import unittest
from src.main import solve

class TestSolution(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(solve(...), ...)
    
    def test_edge_empty(self):
        self.assertEqual(solve(...), ...)
    
    def test_large(self):
        self.assertEqual(solve(...), ...)
    
    # 10+ test methods, minimal or no comments

if __name__ == "__main__":
    unittest.main()
```

METADATA:
```json
{{"name": "problem-name", "difficulty": "Hard", "entry_point": "solve", "subdomain": "code-generation", "dependencies": {{}}}}
```

=== REQUIREMENTS ===
1. STUMP Claude Sonnet 4.5 (competition-level difficulty)
2. Named parameters ONLY: def solve(*, x: int, arr: List[int]) -> int
3. Only 2-3 example asserts in problem.txt
4. 10+ tests in test.py with MINIMAL comments
5. NO print, NO if __name__ in solution
6. Solution comments: brief algorithm only, no step-by-step
7. Test comments: almost none, test name should be descriptive enough
8. ORIGINAL problem, human-like writing throughout"""
    
    return prompt


def get_self_repair_prompt(validation_feedback: str = "") -> str:
    """
    Get the prompt for self-repair problems.
    """
    if validation_feedback:
        prompt = f"""🚨 FIX THESE ISSUES:
{validation_feedback}

"""
    else:
        prompt = ""
    
    import random
    categories = [
        "String Manipulation",
        "Dynamic Programming",
        "Tree Algorithms", 
        "Array/Sequence",
        "Math/Number Theory",
        "Stack/Queue",
        "Binary Search",
        "Sorting",
        "Greedy",
        "Graph Traversal",
    ]
    selected_category = random.choice(categories)
    
    themes = [
        "inventory system", "chat app", "game leaderboard",
        "file parser", "calendar", "recipe calculator",
    ]
    selected_theme = random.choice(themes)
    
    prompt += f"""Create a SELF-REPAIR problem with buggy code.

CATEGORY: {selected_category}
THEME: {selected_theme}

=== CRITICAL: HUMAN-LIKE CODE ===

NO verbose AI-style comments. Keep comments minimal:
- Test methods: no comments, descriptive names only
- Solution: 1-2 line algorithm comment max
- No "thinking out loud" or reasoning comments

=== GENERATE THESE SECTIONS ===

PROBLEM_NAME: creative-name

PROBLEM_STATEMENT:
~~~
You are an expert Python programmer. You will be given a question (problem specification) and will generate a correct Python program that matches the specification and passes all tests. You will NOT return anything except for the program. Do not use the internet or any tools. Only use standard python library imports if needed, and include them above the solve function definition.

Write a Python solution within `solve` that returns <what it returns>

Question:
<problem description>

Format:
```python
def solve(*, param: Type) -> ReturnType:
    # TODO
```

<2-3 example asserts>
~~~

BUGGY_CODE:
```python
def solve(*, param: Type) -> ReturnType:
    # Subtle logic bug - no verbose comments
    pass
```

ERROR_MESSAGE:
The above code is incorrect and does not pass the testcase.
Input: param=<value>
Output: <wrong>
Expected: <correct>

SOLUTION:
```python
def solve(*, param: Type) -> ReturnType:
    # Brief algorithm note
    pass
```

TEST_CASES:
```python
import unittest
from src.main import solve

class TestSolution(unittest.TestCase):
    def test_bug_case(self):
        self.assertEqual(solve(...), ...)
    
    # 5-10 tests, no comments

if __name__ == "__main__":
    unittest.main()
```

METADATA:
```json
{{"name": "problem-name", "difficulty": "Hard", "entry_point": "solve", "subdomain": "self-repair", "dependencies": {{}}}}
```

=== REQUIREMENTS ===
1. Bug is SUBTLE (logic, not syntax)
2. Named params: def solve(*, x: int) -> int
3. 2-3 examples in problem.txt, 5-10 in test.py
4. NO print, NO if __name__
5. MINIMAL comments - human-like code"""
    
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
    """
    history_context = ""
    if fix_history and len(fix_history) > 0:
        history_context = "\n\nPrevious attempts failed:\n"
        for prev in fix_history:
            history_context += f"- Attempt {prev['attempt']}: {prev['failed']} tests failing\n"
        history_context += "Try a DIFFERENT approach.\n"
    
    return f"""Fix this solution. Attempt {attempt}/5.{history_context}

PROBLEM:
{problem_txt}

CODE:
```python
{main_py}
```

FAILURES:
{test_output}

Return ONLY fixed Python code. No explanations. Minimal comments.
def solve(*, param: type) -> type - no print, no if __name__."""
