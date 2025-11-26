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
    
    # Randomly select a category to encourage diversity
    import random
    categories = [
        ("String Manipulation", "palindrome-partition-with-constraints, longest-valid-parentheses-subsequence, regex-pattern-matching-with-wildcards"),
        ("Dynamic Programming", "coin-change-with-limited-denominations, longest-increasing-path-in-matrix, edit-distance-with-swaps"),
        ("Tree Algorithms", "binary-tree-max-path-sum-with-constraints, lca-with-weighted-edges, tree-diameter-after-removal"),
        ("Array/Sequence", "next-greater-element-circular, sliding-window-maximum-with-updates, subarray-sum-divisible-by-k"),
        ("Math/Number Theory", "prime-factorization-queries, modular-exponentiation-chain, gcd-lcm-range-queries"),
        ("Combinatorics", "count-distinct-subsequences, permutation-rank-with-duplicates, combination-sum-with-limits"),
        ("Bit Manipulation", "xor-queries-on-subarray, count-pairs-with-and-value, maximum-xor-of-two-numbers"),
        ("Stack/Queue", "largest-rectangle-in-histogram, next-smaller-element-circular, valid-parentheses-with-priorities"),
        ("Heap/Priority Queue", "merge-k-sorted-lists-with-constraints, sliding-window-median, task-scheduler-with-cooldown"),
        ("Hashing/Maps", "subarray-with-given-sum, longest-consecutive-sequence, group-anagrams-with-constraints"),
        ("Greedy", "activity-selection-with-weights, fractional-knapsack-variant, job-scheduling-with-deadlines"),
        ("Binary Search", "kth-smallest-in-sorted-matrix, search-in-rotated-sorted-array, median-of-two-sorted-arrays"),
        ("Segment Tree/BIT", "range-sum-with-updates, count-inversions-in-range, range-minimum-query"),
        ("Union Find", "number-of-islands-with-unions, redundant-connection-in-graph, accounts-merge-problem"),
        ("Simulation", "robot-bounded-in-circle, spiral-matrix-traversal, game-of-life-with-rules"),
    ]
    selected_category, examples = random.choice(categories)
    
    prompt += f"""🎯 GOAL: Create a problem that will STUMP Claude Sonnet 4.5! 

Category: **{selected_category}**

⚠️ CRITICAL: This problem MUST be EXTREMELY DIFFICULT - competition-level (Codeforces Div.1, ICPC regionals, LeetCode Hard+). 
Claude Sonnet 4.5 is solving ALL our current problems. We need problems that require:
- Non-obvious algorithmic insights that aren't in standard textbooks
- Multiple advanced techniques combined (e.g., DP + segment tree + math)
- Tricky edge cases that require careful analysis
- Counter-intuitive solutions that most programmers would miss

DIFFICULTY TECHNIQUES TO USE:
1. Combine 2-3 algorithms in non-obvious ways
2. Add constraints that break naive solutions (TLE traps)
3. Include edge cases that require special handling (off-by-one, overflow, empty cases)
4. Require mathematical insights (modular arithmetic, number theory, combinatorics)
5. Make the optimal solution non-obvious (greedy looks right but DP is needed)

PROBLEM_NAME: your-unique-descriptive-name-here
(Create a UNIQUE name reflecting the {selected_category} concept.
Examples for this category: {examples}
Do NOT copy these examples - create something NEW and ORIGINAL!)

PROBLEM_STATEMENT:
~~~
You are an expert Python programmer. You will be given a question (problem specification) and will generate a correct Python program that matches the specification and passes all tests.

Question:
[Describe a VERY HARD problem - competition level difficulty]
[Include subtle constraints that break naive approaches]
[The problem should require deep algorithmic insight]

Format:

    def solve(*, param1: Type1, param2: Type2) -> ReturnType:
        # TODO

Examples:

    # Example 1: Basic case (but solution is NOT obvious)
    assert solve(param1=value1, param2=value2) == expected1

    # Example 2: Edge case that breaks naive solutions
    assert solve(param1=value3, param2=value4) == expected2

    # Example 3: Tricky case requiring insight
    assert solve(param1=value5, param2=value6) == expected3

Constraints:
- Large constraints that require O(n log n) or better
- 1 <= n <= 10^5 or 10^6
- Values can be up to 10^9 (watch for overflow!)
- Time limit: 2 seconds (naive O(n²) will TLE)

Edge Cases:
- Empty/single element cases
- Maximum values (overflow traps)
- All same elements
- Adversarial inputs
~~~

SOLUTION:
```python
def solve(*, param1: Type1, param2: Type2) -> ReturnType:
    # OPTIMAL solution - must handle all edge cases
    # Include comments explaining the non-obvious insight
    pass
```

TEST_CASES:
```python
import unittest
from src.main import solve

class TestSolution(unittest.TestCase):
    # Basic examples
    def test_example1(self):
        self.assertEqual(solve(param1=v1, param2=v2), expected)
    
    # TRICKY EDGE CASES - these should break naive solutions!
    def test_edge_empty(self):
        # Empty input
        pass
    
    def test_edge_single(self):
        # Single element
        pass
    
    def test_edge_all_same(self):
        # All elements identical
        pass
    
    def test_edge_maximum_values(self):
        # Values at 10^9 - overflow trap!
        pass
    
    def test_adversarial_tle_trap(self):
        # Input that makes naive O(n²) timeout
        pass
    
    def test_counter_intuitive(self):
        # Case where greedy fails but DP works
        pass
    
    # Include 15-20 test cases total with diverse edge cases

if __name__ == "__main__":
    unittest.main()
```

METADATA:
```json
{{"name": "problem-name", "entry_point": "solve", "subdomain": "code-generation", "dependencies": {{}}}}
```

REQUIREMENTS:
1. Problem MUST be EXTREMELY HARD - harder than typical LeetCode Hard
2. Include test cases specifically designed to break naive/obvious solutions
3. Solution should require non-obvious insight or algorithm combination
4. Include 15-20 test cases with tricky edge cases
5. Your solution MUST pass all tests - verify before submitting"""
    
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
    
    # Randomly select a category to encourage diversity
    import random
    categories = [
        ("String Manipulation", "fix-palindrome-checker, repair-regex-matcher, debug-string-compression"),
        ("Dynamic Programming", "fix-fibonacci-memoization, repair-knapsack-dp, debug-longest-common-subsequence"),
        ("Tree Algorithms", "fix-bst-insertion, repair-tree-traversal, debug-tree-height-calculation"),
        ("Array/Sequence", "fix-binary-search, repair-merge-sort, debug-two-pointer-technique"),
        ("Math/Number Theory", "fix-prime-sieve, repair-gcd-algorithm, debug-modular-arithmetic"),
        ("Stack/Queue", "fix-balanced-parentheses, repair-stack-operations, debug-queue-implementation"),
        ("Hashing/Maps", "fix-hashmap-collision, repair-frequency-counter, debug-anagram-checker"),
        ("Greedy", "fix-activity-selection, repair-coin-change-greedy, debug-interval-scheduling"),
        ("Binary Search", "fix-rotated-array-search, repair-lower-bound, debug-peak-element-finder"),
        ("Sorting", "fix-quicksort-partition, repair-heapsort, debug-counting-sort"),
    ]
    selected_category, examples = random.choice(categories)
    
    prompt += f"""Create a self-repair coding problem with buggy code in the category: **{selected_category}**

IMPORTANT: Generate a problem specifically about {selected_category}. Create a subtle bug related to this topic.

PROBLEM_NAME: your-unique-descriptive-name-here
(Create a UNIQUE name reflecting the {selected_category} bug.
Examples for this category: {examples}
Do NOT copy these examples - create something NEW and ORIGINAL!)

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
{{"name": "problem-name", "entry_point": "solve", "subdomain": "self-repair", "dependencies": {{}}}}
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

