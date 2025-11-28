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
    
    # HARD categories that stump Claude - Codeforces 1800+ level
    categories = [
        "DP on Trees with Rerooting",
        "Segment Tree with Lazy Propagation",
        "Convex Hull Trick / Li Chao Tree",
        "Heavy-Light Decomposition",
        "Centroid Decomposition",
        "Suffix Array / Suffix Automaton",
        "Min-Cost Max-Flow",
        "Sprague-Grundy Game Theory",
        "Inclusion-Exclusion with Möbius",
        "DP with Bitmask + Optimization",
        "2-SAT with Implication Graph",
        "Persistent Data Structures",
        "Mo's Algorithm with Updates",
        "Aho-Corasick + DP",
        "Treap / Splay Tree Operations",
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

=== 🚨 CRITICAL: MUST STUMP CLAUDE SONNET 4.5 🚨 ===

Claude Sonnet 4.5 is VERY good at coding. Your problem MUST be hard enough to make it FAIL.

TECHNIQUES TO STUMP CLAUDE:
1. **Combine 2-3 algorithms** - e.g., DP + Graph + Number Theory together
2. **Non-obvious optimization** - O(n²) looks correct but TLEs; need O(n log n) trick
3. **Tricky edge cases** - Empty arrays, single elements, MAX_INT overflow, negative zero
4. **Counter-intuitive greedy** - Greedy looks right but fails; need DP/other approach
5. **Hidden invariants** - Solution requires discovering a non-obvious mathematical property
6. **Modular arithmetic traps** - Overflow, negative mods, inverse calculations
7. **Graph edge cases** - Self-loops, disconnected components, bidirectional vs unidirectional
8. **String/Array boundary tricks** - Off-by-one, inclusive vs exclusive ranges

PROBLEM DIFFICULTY TARGET: Codeforces 1800-2200 rating (Div 1 B/C level)

ANTI-PATTERNS (Claude will solve these easily):
❌ Simple DP with obvious states
❌ Basic graph traversal (BFS/DFS)
❌ Straightforward greedy
❌ Single-algorithm problems
❌ Problems with obvious brute force that works

GOOD PATTERNS (Claude struggles with):
✅ DP on trees with rerooting
✅ Segment tree with lazy propagation + custom merge
✅ Convex hull trick / Li Chao tree
✅ Heavy-light decomposition
✅ FFT/NTT for polynomial multiplication
✅ Centroid decomposition
✅ Suffix array / suffix automaton
✅ Flow networks with non-trivial modeling
✅ Game theory with Sprague-Grundy
✅ Inclusion-exclusion with Möbius function"""
    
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
