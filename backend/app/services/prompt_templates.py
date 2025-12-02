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

=== CRITICAL: HUMAN DEVELOPER STYLE CODE ===

Your code MUST look like a human developer wrote it, NOT an AI:

❌ BAD main.py (AI-style):
```python
def solve(*, n: int, edges: List[List[int]]) -> int:
    # First, we need to build the adjacency list representation of the graph
    # This will help us efficiently traverse the graph later
    adj = defaultdict(list)
    # Iterate through each edge and add it to both directions since undirected
    for u, v, w in edges:
        adj[u].append((v, w))  # Add edge from u to v with weight w
        adj[v].append((u, w))  # Add edge from v to u with weight w (undirected)
    # Now we use Dijkstra's algorithm to find shortest path
    # Initialize distances to infinity
    dist = [float('inf')] * n
    dist[0] = 0  # Starting node has distance 0
    # ... more verbose comments
```

✅ GOOD main.py (human developer style):
```python
def solve(*, n: int, edges: List[List[int]]) -> int:
    # Dijkstra with adjacency list
    adj = defaultdict(list)
    for u, v, w in edges:
        adj[u].append((v, w))
        adj[v].append((u, w))
    
    dist = [float('inf')] * n
    dist[0] = 0
    pq = [(0, 0)]
    
    while pq:
        d, u = heappop(pq)
        if d > dist[u]:
            continue
        for v, w in adj[u]:
            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                heappush(pq, (dist[v], v))
    
    return dist[n-1] if dist[n-1] != float('inf') else -1
```

❌ BAD test.py (AI-style):
```python
def test_example1(self):
    # Test case with 7 passengers going from 0 to 2
    # We have two routes: 0->1 with capacity 5 and cost 2
    # And 0->2 with capacity 10 and cost 10
    # The optimal solution is to send 5 via cheaper route...
    self.assertEqual(solve(n=7, routes=[[0,1,5,2],[0,2,10,10]]), 65)
```

✅ GOOD test.py (human developer style):
```python
def test_basic(self):
    self.assertEqual(solve(n=7, routes=[[0,1,5,2],[0,2,10,10]]), 65)

def test_single_route(self):
    self.assertEqual(solve(n=3, routes=[[0,1,5,1]]), 3)

def test_empty(self):
    self.assertEqual(solve(n=0, routes=[]), 0)

def test_large_input(self):
    # stress test
    routes = [[i, i+1, 100, 1] for i in range(999)]
    self.assertEqual(solve(n=1000, routes=routes), 999)
```

HUMAN DEVELOPER COMMENT STYLE:
- main.py: ONE brief comment at top (e.g., "# Dijkstra with adjacency list")
- main.py: NO line-by-line explanations
- test.py: NO comments (test name is self-documenting)
- test.py: At most "# stress test" or "# edge case" if needed
- NEVER explain what code does - code should be self-explanatory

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
    # One-line algorithm name (e.g., "DP on subsequences" or "BFS with state")
    # NO OTHER COMMENTS - code must be self-documenting
    pass
```

TEST_CASES:
```python
import unittest
from src.main import solve

class TestSolution(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(solve(...), ...)
    
    def test_empty_input(self):
        self.assertEqual(solve(...), ...)
    
    def test_single_element(self):
        self.assertEqual(solve(...), ...)
    
    def test_negative_values(self):
        self.assertEqual(solve(...), ...)
    
    def test_large_input(self):
        # stress test
        self.assertEqual(solve(...), ...)
    
    # 10+ tests, NO COMMENTS except "# stress test" or "# edge case"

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
6. NEVER use ambiguous variable names: `l` (looks like 1), `O` (looks like 0), `I` (looks like 1)
   - Use `length`, `lst`, `items` instead of `l`
   - Use `output`, `result` instead of `O`
   - Use `idx`, `index` instead of `I`

=== 🚨 CRITICAL: QUALITY REQUIREMENTS 🚨 ===

⚠️ YOUR PROBLEM WILL BE REJECTED IF:
1. Complexity comes from narrative/story instead of algorithm
2. Test cases have incorrect expected values
3. Solution has extra logic not required by problem statement

=== ALGORITHMIC COMPLEXITY (NOT NARRATIVE COMPLEXITY) ===

❌ BAD: Artificial complexity from story/narrative
- "You are a warehouse manager tracking zones..." (then trivial greedy)
- Long backstory that adds nothing to the algorithm
- Describing a simple algorithm as having a "catch" when it doesn't

✅ GOOD: Real algorithmic complexity
- Problem requires non-trivial algorithmic insight
- Difficulty comes from the algorithm, not the story
- Concise problem statement, complex solution

PROBLEM STATEMENT RULES:
- MAX 2-3 short paragraphs for the problem description
- NO unnecessary narrative framing
- State the algorithmic task directly
- Complexity must come from ALGORITHM, not from reading comprehension

=== TEST CASE CORRECTNESS (VERIFY EVERY EXPECTED VALUE) ===

🚨 BEFORE WRITING EACH TEST CASE:
1. Manually trace through the algorithm with the input
2. Calculate the expected output step by step
3. VERIFY the expected value is mathematically correct

❌ BAD: Incorrect expected values
```python
def test_alternating(self):
    # WRONG: didn't actually compute this
    self.assertEqual(solve(deltas=[1, -2, 1, -2, 1, -2]), 0)  # Actually should be 1!
```

✅ GOOD: Verified expected values
```python
def test_alternating(self):
    # deltas=[1, -2, 1, -2, 1, -2]
    # cumsum: 1, -1, 0 <- hits zero at index 2, count=1
    # remaining: [-2, 1, -2], cumsum: -2, -1, -3, never hits 0
    # Answer: 1
    self.assertEqual(solve(deltas=[1, -2, 1, -2, 1, -2]), 1)
```

=== SOLUTION MUST MATCH PROBLEM EXACTLY ===

❌ BAD: Solution has extra logic not in problem statement
```python
def solve(*, deltas: List[int]) -> int:
    zones = count_zones(deltas)
    # Extra logic: return 0 if final sum != 0 (NOT IN PROBLEM!)
    if sum(deltas) != 0:
        return 0
    return zones
```

✅ GOOD: Solution implements exactly what problem asks
```python
def solve(*, deltas: List[int]) -> int:
    # Greedy zone counting - exactly as specified
    zones = 0
    running_sum = 0
    for delta in deltas:
        running_sum += delta
        if running_sum == 0:
            zones += 1
    return zones
```

SOLUTION RULES:
- Implement EXACTLY what the problem statement asks
- NO extra conditions or edge case handling not mentioned in problem
- NO "Required Code Adjustment" or similar comments adding extra logic
- If problem says "count X", just count X - don't add extra validation

=== DIFFICULTY: GENUINE ALGORITHMIC CHALLENGE ===

Target: Codeforces 1400-1700 (Medium-Hard)

The difficulty should come from:
✅ Non-obvious algorithmic insight required
✅ Tricky edge cases in the algorithm itself
✅ Optimization from O(n²) to O(n log n) or O(n)
✅ DP state that's not immediately obvious

NOT from:
❌ Long problem statements
❌ Confusing narrative
❌ Simple algorithm dressed up as complex
❌ Extra validation logic in solution

YOUR SOLUTION MUST:
✅ Be 100% correct (verify every test case manually)
✅ Implement EXACTLY what the problem asks (no extra logic)
✅ Have genuine algorithmic complexity
✅ Pass ALL tests with verified expected values"""
    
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

=== CRITICAL: HUMAN DEVELOPER STYLE CODE ===

Code must look like a senior developer wrote it, NOT an AI:

main.py style:
- ONE comment at top: "# DP approach" or "# Two-pointer solution"
- NO line-by-line explanations
- NO "First we...", "Then we...", "Finally..."
- Clean, self-documenting code

test.py style:
- NO comments at all (test names are self-documenting)
- Exception: "# stress test" for large input tests
- Descriptive method names: test_empty, test_negative, test_overflow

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
5. MINIMAL comments - human-like code
6. NEVER use ambiguous variable names: `l` (looks like 1), `O` (looks like 0), `I` (looks like 1)
   - Use `length`, `lst`, `items` instead of `l`
   - Use `output`, `result` instead of `O`
   - Use `idx`, `index` instead of `I`

=== 🚨 CRITICAL: QUALITY REQUIREMENTS 🚨 ===

1. **TEST CASE CORRECTNESS**: Manually verify EVERY expected value before writing
2. **SOLUTION MATCHES PROBLEM**: No extra logic not mentioned in problem statement
3. **ALGORITHMIC COMPLEXITY**: Difficulty from algorithm, not narrative/story
4. **CONCISE PROBLEM STATEMENT**: Max 2-3 paragraphs, no unnecessary framing"""
    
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
def solve(*, param: type) -> type - no print, no if __name__.

CRITICAL RULES:
- NEVER use ambiguous variable names: l (looks like 1), O (looks like 0), I (looks like 1)
- Solution must implement EXACTLY what problem asks (no extra logic)
- Verify test expected values are mathematically correct"""
