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
    
    # FOCUSED categories - problems where:
    # 1. Gemini CAN generate a correct golden solution (simpler algorithms)
    # 2. Claude can still be stumped by subtle edge cases and traps
    # 
    # AVOID: Complex flow networks, advanced data structures, etc.
    # FOCUS: Edge cases, boundary conditions, subtle logic traps
    categories = [
        # === Array Edge Cases (HIGH SUCCESS RATE) ===
        "Array with Off-by-One Traps",
        "Array with Duplicate Handling",
        "Array Boundary Conditions",
        "Subarray with Negative Numbers",
        "Subarray Sum with Exact Target",
        "Contiguous vs Non-Contiguous Confusion",
        "Empty Array Edge Cases",
        "Single Element Array Cases",
        
        # === String Manipulation (HIGH SUCCESS RATE) ===
        "String Index Boundary Traps",
        "Substring vs Subsequence Confusion",
        "Case Sensitivity Traps",
        "Empty String Edge Cases",
        "Single Character Edge Cases",
        "Palindrome Edge Cases",
        "String Reversal with Conditions",
        
        # === Simple DP with Traps ===
        "1D DP with Boundary Initialization",
        "2D DP with Off-by-One Index",
        "DP Base Case Traps",
        "Memoization Key Collisions",
        "DP State Transition Edge Cases",
        
        # === Binary Search Traps (CLASSIC STUMPERS) ===
        "Binary Search Left vs Right Bound",
        "Binary Search on Answer Space",
        "Binary Search with Duplicates",
        "Binary Search Boundary Conditions",
        "Lower Bound vs Upper Bound Confusion",
        
        # === Two Pointers/Sliding Window ===
        "Two Pointers Direction Confusion",
        "Sliding Window Reset Conditions",
        "Window Size Edge Cases",
        "Two Pointers with Equality",
        
        # === Integer/Math Traps ===
        "Integer Overflow Detection",
        "Modulo Arithmetic Traps",
        "Division Rounding (Floor vs Ceil)",
        "Negative Number Modulo",
        "Zero Division Edge Cases",
        "Large Number Handling",
        
        # === Greedy vs Optimal ===
        "Greedy Fails Counter-Example",
        "Local vs Global Optimum Trap",
        "Greedy Ordering Matters",
        
        # === Counting Problems ===
        "Count with Inclusion-Exclusion",
        "Count Pairs with Conditions",
        "Count Subarrays with Property",
        "Distinct Count Edge Cases",
        
        # === Simple Graph (NO complex algorithms) ===
        "Graph Connectivity Check",
        "Simple DFS/BFS Edge Cases",
        "Cycle Detection in Simple Graph",
        "Undirected vs Directed Confusion",
        "Self-Loop Handling",
        "Disconnected Components",
        
        # === Sorting/Ordering ===
        "Stable vs Unstable Sort Matters",
        "Custom Comparator Edge Cases",
        "Tie-Breaking Rules",
        "Partial Ordering",
        
        # === Bit Manipulation (Simple) ===
        "XOR Properties",
        "Bit Count Edge Cases",
        "Power of Two Checks",
        "Bitwise AND/OR Traps",
        
        # === Hash/Set Operations ===
        "Hash Collision Scenarios",
        "Set vs List Performance",
        "Duplicate Detection Traps",
        "Order Preservation Requirements",
    ]
    selected_category = random.choice(categories)
    
    themes = [
        # === Technology & Computing ===
        "memory allocation", "compiler optimization", "network packets",
        "cache invalidation", "database indexing", "garbage collection",
        "process scheduling", "file system blocks", "CPU pipeline",
        "load balancing", "distributed consensus", "version control merging",
        
        # === Business & Finance ===
        "stock trading", "auction bidding", "portfolio optimization",
        "supply chain routing", "inventory management", "price arbitrage",
        "credit scoring", "fraud detection", "risk assessment",
        
        # === Logistics & Operations ===
        "warehouse logistics", "delivery routes", "flight booking",
        "parking management", "elevator scheduling", "train timetabling",
        "container shipping", "drone delivery", "ambulance dispatch",
        
        # === Science & Research ===
        "DNA sequence analysis", "protein folding", "chemical reactions",
        "particle collision", "telescope scheduling", "climate modeling",
        "epidemic simulation", "genome assembly", "molecule docking",
        
        # === Gaming & Entertainment ===
        "chess puzzles", "music playlist", "video game AI",
        "tournament brackets", "card game strategy", "puzzle solving",
        "maze generation", "dungeon crawling", "resource gathering",
        
        # === Social & Networks ===
        "social network analysis", "friend recommendations", "influence spread",
        "community detection", "viral content", "trust networks",
        "collaboration graphs", "citation networks", "follower dynamics",
        
        # === Security & Cryptography ===
        "text encryption", "password cracking", "intrusion detection",
        "secure messaging", "key distribution", "access control",
        "malware classification", "anomaly detection", "steganography",
        
        # === IoT & Hardware ===
        "sensor data", "smart home automation", "industrial monitoring",
        "vehicle telemetry", "wearable analytics", "power grid management",
        "water distribution", "traffic lights", "agricultural sensors",
        
        # === Media & Content ===
        "image compression", "video streaming", "audio processing",
        "subtitle synchronization", "content recommendation", "spam filtering",
        "document clustering", "sentiment analysis", "language translation",
        
        # === Space & Aviation ===
        "satellite orbits", "rocket trajectory", "space debris tracking",
        "air traffic control", "weather radar", "GPS triangulation",
        
        # === Healthcare & Biology ===
        "patient scheduling", "drug interaction", "medical imaging",
        "organ matching", "clinical trials", "infection tracing",
        
        # === Urban & Civil ===
        "city planning", "power line routing", "public transit",
        "emergency evacuation", "crowd simulation", "noise mapping",
        
        # === Unique & Creative ===
        "time travel paradoxes", "multiverse navigation", "quantum entanglement",
        "alien communication", "ancient rune decoding", "treasure hunting",
        "pirate ship routing", "dragon flight paths", "wizard spell scheduling",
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

🚨🚨🚨 COMMENT RULES - VIOLATIONS WILL BE REJECTED 🚨🚨🚨

MAIN.PY COMMENTS:
✅ ALLOWED: ONE brief comment at top: "# Dijkstra" or "# DP approach"
❌ FORBIDDEN: Line-by-line explanations
❌ FORBIDDEN: "First we...", "Then we...", "Now we..."
❌ FORBIDDEN: "# This helps us..." or "# We need to..."
❌ FORBIDDEN: Comments explaining what code does
❌ FORBIDDEN: Multi-line comment blocks

TEST.PY COMMENTS:
✅ ALLOWED: "# stress test" or "# edge case" (ONLY these)
❌ FORBIDDEN: ALL other comments
❌ FORBIDDEN: "# Test case with..." explanations
❌ FORBIDDEN: "# Expected output is..." explanations
❌ FORBIDDEN: Any reasoning or explanation

CODE STYLE:
- Code must be SELF-DOCUMENTING
- Variable names explain themselves (no comments needed)
- If you need a comment to explain code, the code is too complex

EXAMPLE OF INSTANT REJECTION:
```python
# We iterate through the array to find the maximum
# This is because we need to compare each element
for i in range(n):  # Loop from 0 to n-1
    if arr[i] > max_val:  # Check if current is greater
        max_val = arr[i]  # Update maximum
```

CORRECT VERSION:
```python
for i in range(n):
    if arr[i] > max_val:
        max_val = arr[i]
```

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

=== 🚨 CLARITY REQUIREMENTS (LiveCodeBench Critical) 🚨 ===

Your problem statement MUST explicitly specify:

1. **CLEAR OBJECTIVE** - State EXACTLY what to return (avoid vague words like "minimum", "optimal", "best")
   ❌ BAD: "Return the minimum cost" (minimum of what?)
   ✅ GOOD: "Return the total cost of all selected edges"

2. **INPUT CONSTRAINTS** - Specify ranges for ALL parameters:
   - "1 ≤ n ≤ 10^5"
   - "0 ≤ len(edges) ≤ 2*10^5"
   - "All values are integers in range [-10^9, 10^9]"

3. **DATA STRUCTURE GUARANTEES** - For graphs, arrays, etc:
   - "Graph has no self-loops or parallel edges"
   - "Array contains distinct integers" OR "Array may contain duplicates"
   - "Tree is rooted at node 0" OR "Tree is unrooted"

4. **EDGE CASE BEHAVIORS** - What happens when:
   - Input is empty? "Return 0 for empty input"
   - No valid solution exists? "Return -1 if impossible"
   - Multiple valid answers? "Return any valid answer" OR "Return lexicographically smallest"

5. **OPERATION SEMANTICS** - For operations/queries:
   - "Adding an existing edge has no effect"
   - "Deleting non-existent edge is undefined (won't happen)"
   - "All query edges are guaranteed to exist"

6. **TIE-BREAKING RULES** - If multiple answers possible:
   - "If multiple solutions, return the one with smallest sum"
   - "Break ties by choosing lower index first"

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

YOUR GOLDEN SOLUTION MUST:
✅ Be 100% CORRECT - trace through EVERY test case manually
✅ Be SIMPLE - use straightforward algorithms that are easy to verify
✅ Be COMPLETE - handle ALL edge cases mentioned in problem
✅ Pass ALL tests with verified expected values

🚨 CRITICAL: PREFER SIMPLE CORRECT SOLUTIONS OVER COMPLEX ONES 🚨
- A simple O(n²) solution that is CORRECT beats a complex O(n log n) solution that is BUGGY
- The GOLDEN SOLUTION must be provably correct
- If you're not 100% sure your algorithm is correct, use a simpler approach
- TRACE through your solution with test inputs BEFORE submitting

=== 🚨 SOLUTION QUALITY REQUIREMENTS (LiveCodeBench) 🚨 ===

❌ SOLUTIONS WILL BE REJECTED IF:
1. **Exponential complexity without justification** - Use polynomial-time algorithms when possible
2. **Incomplete coverage** - Solution must handle ALL valid inputs, not just special cases
3. **Missing edge cases** - Consider ALL pairs/combinations, not just adjacent ones
4. **Naive backtracking** - If using recursion, include memoization/DP

✅ SOLUTION REQUIREMENTS:
1. **Time Complexity**: Must be polynomial O(n^k) for some small k, NOT O(2^n)
2. **Space Complexity**: Reasonable - O(n) to O(n²) is acceptable
3. **Completeness**: Generate/consider ALL valid inputs (e.g., all pairs, not just adjacent)
4. **Correctness**: Algorithm must be provably correct, not heuristic
5. **Efficiency**: Use known efficient algorithms (DP, greedy with proof, graph algorithms)

COMMON MISTAKES TO AVOID:
- Using backtracking without memoization (exponential)
- Only considering adjacent elements when problem allows non-adjacent
- Missing valid combinations in optimization problems
- Using brute force when DP/greedy exists

VERIFY YOUR SOLUTION:
1. What is the time complexity? (Must be polynomial)
2. Does it cover ALL valid inputs? (Not just special cases)
3. Will it timeout on n=1000? (Must complete in <30 seconds)
4. Is the algorithm provably correct? (Not a heuristic)"""
    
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
        # === Core Algorithm Bugs ===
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
        
        # === Common Bug Patterns ===
        "Off-by-One Errors",
        "Boundary Condition Bugs",
        "Integer Overflow Bugs",
        "Null/Empty Input Handling",
        "Loop Termination Bugs",
        "Index Out of Bounds",
        "Incorrect Base Case",
        "Wrong Comparison Operator",
        "Missing Edge Case",
        "Incorrect Recursion Base",
        
        # === Logic Bugs ===
        "Incorrect Boolean Logic",
        "Wrong Variable Update",
        "Missing Return Statement",
        "Incorrect Accumulator Init",
        "Wrong Loop Direction",
        "Premature Optimization Bug",
    ]
    selected_category = random.choice(categories)
    
    themes = [
        "inventory system", "chat app", "game leaderboard",
        "file parser", "calendar", "recipe calculator",
        "task manager", "expense tracker", "password validator",
        "shopping cart", "bookmark manager", "todo list",
        "fitness tracker", "weather app", "note taking",
        "music library", "photo gallery", "contact list",
        "quiz game", "timer app", "currency converter",
    ]
    selected_theme = random.choice(themes)
    
    prompt += f"""Create a SELF-REPAIR problem with buggy code.

CATEGORY: {selected_category}
THEME: {selected_theme}

=== 🚨 ZERO TOLERANCE: NO AI-STYLE COMMENTS 🚨 ===

Code must look like a HUMAN developer wrote it:

MAIN.PY:
✅ ONE brief comment at top: "# DP approach"
❌ NO line-by-line explanations
❌ NO "First we...", "Then we...", "Finally..."
❌ NO comments explaining what code does
❌ NO multi-line comment blocks

TEST.PY:
✅ ONLY "# stress test" or "# edge case" allowed
❌ NO other comments whatsoever
❌ NO "# Test case with..." explanations

INSTANT REJECTION IF:
- More than 2 comments in main.py
- Any explanatory comments in test.py
- Comments that explain code logic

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
