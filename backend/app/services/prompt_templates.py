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
    
    prompt += f"""Create a challenging algorithmic coding problem in the category: **{selected_category}**

IMPORTANT: Generate a problem specifically about {selected_category}. Do NOT generate graph/shortest-path problems unless that's your assigned category!

PROBLEM_NAME: your-unique-descriptive-name-here
(Create a UNIQUE name reflecting the {selected_category} concept.
Examples for this category: {examples}
Do NOT copy these examples - create something NEW and ORIGINAL!)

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
{{"name": "problem-name", "entry_point": "solve", "subdomain": "code-generation", "dependencies": {{}}}}
```

REQUIREMENTS:
1. PROBLEM_STATEMENT must include: Format section with function signature, Examples section with 2-3 assert statements, Constraints section
2. Use ONLY named parameters with * (e.g., def solve(*, nums: List[int]) -> int:)
3. Include 10-15 test cases with real assertions (no empty pass tests)
4. Your solution MUST pass all tests - verify before submitting
5. Make it algorithmically challenging for the {selected_category} category"""
    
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

