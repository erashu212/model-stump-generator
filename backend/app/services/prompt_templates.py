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
    
    # BALANCED categories - hard enough to stump Claude but LLM can solve correctly
    # Focus on TRICKY problems, not complex data structures
    categories = [
        "DP with Non-Obvious State",
        "Greedy with Counter-Example Trap",
        "Graph with Hidden Edge Cases",
        "Math with Overflow/Modulo Traps",
        "String with Boundary Tricks",
        "Array with Off-by-One Traps",
        "Binary Search on Answer",
        "Two Pointers with Edge Cases",
        "Sliding Window with Tricky Reset",
        "DFS/BFS with State Tracking",
        "Interval Scheduling with Conflicts",
        "Prefix Sum with Negative Numbers",
        "Monotonic Stack/Queue",
        "Union-Find with Path Compression Edge Cases",
        "Topological Sort with Cycle Detection",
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
1. Named parameters ONLY: def solve(*, x: int, arr: List[int]) -> int
2. Only 2-3 example asserts in problem.txt
3. 10+ tests in test.py with MINIMAL comments
4. NO print, NO if __name__ in solution
5. ORIGINAL problem, human-like writing throughout

=== 🚨 CRITICAL: STUMP CLAUDE WITH TRICKY PROBLEMS 🚨 ===

Claude Sonnet 4.5 is good at standard algorithms. Stump it with TRICKY problems, not complex ones.

⚠️ IMPORTANT: Your golden solution MUST BE 100% CORRECT. If you can't solve it, don't generate it.

HOW TO STUMP CLAUDE (while keeping solution simple):

1. **Misleading Problem Description**
   - Problem sounds like greedy but needs DP
   - Problem sounds like BFS but needs Dijkstra
   - Obvious O(n²) approach exists but TLEs

2. **Tricky Edge Cases Claude Misses**
   - Empty input returns non-obvious value (not 0 or -1)
   - Single element has special behavior
   - Negative numbers change the logic
   - Integer overflow at boundaries
   - Off-by-one in ranges (inclusive vs exclusive)

3. **Hidden Constraints**
   - Must handle duplicates specially
   - Order matters when it seems it shouldn't
   - Floating point precision issues
   - Modulo with negative numbers

4. **Counter-Examples to Greedy**
   - Local optimum ≠ global optimum
   - Greedy works for examples but fails on hidden test

DIFFICULTY: Medium-Hard (Codeforces 1400-1700)
- NOT super complex algorithms
- BUT with tricky edge cases and non-obvious logic

YOUR SOLUTION MUST:
✅ Be 100% correct (test it mentally)
✅ Pass ALL edge cases you create
✅ Use standard algorithms (DP, graphs, etc.)
✅ Have a non-obvious trick that Claude might miss

DON'T CREATE:
❌ Problems requiring advanced data structures (segment trees, etc.)
❌ Problems you can't solve yourself
❌ Problems with complex math (FFT, number theory proofs)"""
    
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
