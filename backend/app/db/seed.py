import json

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.models import Problem, TestCase, User


def _python_stub(body_hint: str) -> str:
    return (
        "import sys\n\n"
        "def solve() -> None:\n"
        f"    # {body_hint}\n"
        "    data = sys.stdin.read()\n"
        "    # TODO: write your solution and print output to stdout\n"
        "    _ = data\n\n"
        'if __name__ == "__main__":\n'
        "    solve()\n"
    )


def _js_stub(body_hint: str) -> str:
    return (
        "const fs = require('fs');\n"
        "const raw = fs.readFileSync(0, 'utf8');\n"
        f"// {body_hint}\n"
        "// TODO: parse `raw` and print output with console.log(...)\n"
    )


def _java_stub(body_hint: str) -> str:
    return (
        "import java.util.*;\n\n"
        "public class Main {\n"
        "    public static void main(String[] args) {\n"
        "        Scanner sc = new Scanner(System.in);\n"
        f"        // {body_hint}\n"
        "        // TODO: read from `sc` and print output with System.out.println(...)\n"
        "    }\n"
        "}\n"
    )


def _stubs(hint: str) -> dict[str, str]:
    return {
        "python": _python_stub(hint),
        "javascript": _js_stub(hint),
        "java": _java_stub(hint),
    }


SEED_PROBLEMS = [
    {
        "slug": "two-sum",
        "title": "Two Sum",
        "difficulty": "Easy",
        "category": "Arrays & Hashing",
        "statement": (
            "Given an array of integers nums and an integer target, find two distinct indices i < j "
            "such that nums[i] + nums[j] == target.\n\n"
            "Input Format (stdin):\n"
            "- Line 1: Integer n\n"
            "- Line 2: n space-separated integers\n"
            "- Line 3: Integer target\n\n"
            "Output Format (stdout):\n"
            "Print two 0-based indices i and j separated by a single space."
        ),
        "constraints": "2 <= n <= 10^4, -10^9 <= nums[i], target <= 10^9, exactly one valid pair exists.",
        "examples": [
            {"input": "4\n2 7 11 15\n9", "output": "0 1", "explanation": "nums[0] + nums[1] = 2 + 7 = 9."},
            {"input": "3\n3 2 4\n6", "output": "1 2", "explanation": "nums[1] + nums[2] = 2 + 4 = 6."},
        ],
        "starter_code": _stubs("Read n, nums[0..n-1], target; print `i j` with nums[i] + nums[j] == target."),
        "test_cases": [
            ("4\n2 7 11 15\n9\n", "0 1", True),
            ("3\n3 2 4\n6\n", "1 2", True),
            ("2\n3 3\n6\n", "0 1", False),
            ("5\n-3 4 3 90 12\n0\n", "0 2", False),
            ("6\n1 5 8 10 14 21\n24\n", "3 4", False),
        ],
    },
    {
        "slug": "valid-parentheses",
        "title": "Valid Parentheses",
        "difficulty": "Easy",
        "category": "Stack",
        "statement": (
            "Given a string s containing only '(', ')', '{', '}', '[' and ']', determine whether every opening bracket "
            "is closed by the same type of bracket in the correct order.\n\n"
            "Input Format (stdin): Single line string s.\n"
            "Output Format (stdout): Print true or false."
        ),
        "constraints": "1 <= len(s) <= 10^4.",
        "examples": [
            {"input": "()[]{}", "output": "true", "explanation": "All pairs match in proper order."},
            {"input": "(]", "output": "false", "explanation": "Mismatched closing bracket."},
        ],
        "starter_code": _stubs("Validate balanced brackets using a stack; print true or false."),
        "test_cases": [
            ("()[]{}\n", "true", True),
            ("(]\n", "false", True),
            ("{[()]}\n", "true", False),
            ("(((\n", "false", False),
            ("([)]\n", "false", False),
        ],
    },
    {
        "slug": "binary-search",
        "title": "Binary Search",
        "difficulty": "Easy",
        "category": "Binary Search",
        "statement": (
            "Given a sorted ascending integer array nums and an integer target, locate target in O(log n) time. "
            "Return its 0-based index, or -1 if absent.\n\n"
            "Input Format (stdin): Line 1: n, Line 2: n sorted integers, Line 3: target.\n"
            "Output Format (stdout): Integer index or -1."
        ),
        "constraints": "1 <= n <= 10^5, unique sorted values.",
        "examples": [
            {"input": "6\n-1 0 3 5 9 12\n9", "output": "4", "explanation": "9 sits at index 4."},
            {"input": "6\n-1 0 3 5 9 12\n2", "output": "-1", "explanation": "2 is not present."},
        ],
        "starter_code": _stubs("Read n, sorted array, target; print target index or -1."),
        "test_cases": [
            ("6\n-1 0 3 5 9 12\n9\n", "4", True),
            ("6\n-1 0 3 5 9 12\n2\n", "-1", True),
            ("1\n5\n5\n", "0", False),
            ("5\n1 3 5 7 9\n1\n", "0", False),
            ("5\n1 3 5 7 9\n9\n", "4", False),
        ],
    },
    {
        "slug": "maximum-subarray",
        "title": "Maximum Subarray",
        "difficulty": "Medium",
        "category": "Dynamic Programming",
        "statement": (
            "Given an integer array nums, find the contiguous non-empty subarray with the largest sum "
            "and print its sum.\n\n"
            "Input Format (stdin): Line 1: n, Line 2: n integers.\n"
            "Output Format (stdout): Single integer representing the maximum subarray sum."
        ),
        "constraints": "1 <= n <= 10^5, -10^4 <= nums[i] <= 10^4.",
        "examples": [
            {"input": "9\n-2 1 -3 4 -1 2 1 -5 4", "output": "6", "explanation": "[4, -1, 2, 1] sums to 6."},
            {"input": "1\n1", "output": "1", "explanation": "Single-element subarray."},
        ],
        "starter_code": _stubs("Use Kadane's algorithm to print maximum contiguous subarray sum."),
        "test_cases": [
            ("9\n-2 1 -3 4 -1 2 1 -5 4\n", "6", True),
            ("1\n1\n", "1", True),
            ("5\n5 4 -1 7 8\n", "23", False),
            ("4\n-5 -2 -9 -1\n", "-1", False),
        ],
    },
    {
        "slug": "longest-substring-without-repeating",
        "title": "Longest Substring Without Repeating Characters",
        "difficulty": "Medium",
        "category": "Sliding Window",
        "statement": (
            "Given a string s, compute the length of the longest contiguous substring without duplicate characters.\n\n"
            "Input Format (stdin): Line 1: string s (ASCII letters/digits/symbols).\n"
            "Output Format (stdout): Integer max length."
        ),
        "constraints": "0 <= len(s) <= 5 * 10^4.",
        "examples": [
            {"input": "abcabcbb", "output": "3", "explanation": "\"abc\" has length 3."},
            {"input": "bbbbb", "output": "1", "explanation": "\"b\" has length 1."},
        ],
        "starter_code": _stubs("Use a sliding window over string s and print max unique substring length."),
        "test_cases": [
            ("abcabcbb\n", "3", True),
            ("bbbbb\n", "1", True),
            ("pwwkew\n", "3", False),
            ("dvdf\n", "3", False),
            ("abcdefg\n", "7", False),
        ],
    },
    {
        "slug": "merge-intervals",
        "title": "Merge Intervals",
        "difficulty": "Medium",
        "category": "Intervals & Sorting",
        "statement": (
            "Given m intervals [start, end], merge all overlapping intervals and output the merged intervals "
            "sorted by start coordinate.\n\n"
            "Input Format (stdin): Line 1: integer m, followed by m lines each containing `start end`.\n"
            "Output Format (stdout): Merged intervals, one `start end` per line."
        ),
        "constraints": "1 <= m <= 10^4, 0 <= start <= end <= 10^5.",
        "examples": [
            {"input": "4\n1 3\n2 6\n8 10\n15 18", "output": "1 6\n8 10\n15 18", "explanation": "[1,3] and [2,6] merge into [1,6]."},
            {"input": "2\n1 4\n4 5", "output": "1 5", "explanation": "Touching endpoints merge."},
        ],
        "starter_code": _stubs("Sort m intervals and merge overlapping ranges, one pair per line."),
        "test_cases": [
            ("4\n1 3\n2 6\n8 10\n15 18\n", "1 6\n8 10\n15 18", True),
            ("2\n1 4\n4 5\n", "1 5", True),
            ("3\n6 8\n1 9\n2 4\n", "1 9", False),
            ("1\n0 0\n", "0 0", False),
        ],
    },
    {
        "slug": "coin-change",
        "title": "Coin Change",
        "difficulty": "Medium",
        "category": "Dynamic Programming",
        "statement": (
            "Given coin denominations and a target amount, compute the fewest coins needed to make up that amount. "
            "Print -1 if the amount cannot be formed.\n\n"
            "Input Format (stdin): Line 1: n amount, Line 2: n coin values.\n"
            "Output Format (stdout): Minimum number of coins, or -1."
        ),
        "constraints": "1 <= n <= 12, 0 <= amount <= 10^4.",
        "examples": [
            {"input": "3 11\n1 2 5", "output": "3", "explanation": "11 = 5 + 5 + 1."},
            {"input": "1 3\n2", "output": "-1", "explanation": "Cannot form 3 using only 2s."},
        ],
        "starter_code": _stubs("Bottom-up 1D DP for minimum coins to reach amount."),
        "test_cases": [
            ("3 11\n1 2 5\n", "3", True),
            ("1 3\n2\n", "-1", True),
            ("1 0\n1\n", "0", False),
            ("4 6249\n186 419 83 408\n", "20", False),
        ],
    },
    {
        "slug": "climbing-stairs",
        "title": "Climbing Stairs",
        "difficulty": "Easy",
        "category": "Dynamic Programming",
        "statement": (
            "You are climbing a staircase with n steps. Each time you can climb either 1 or 2 steps. "
            "Compute how many distinct ways you can reach the top.\n\n"
            "Input Format (stdin): Single integer n.\n"
            "Output Format (stdout): Integer number of distinct ways."
        ),
        "constraints": "1 <= n <= 45.",
        "examples": [
            {"input": "2", "output": "2", "explanation": "1+1 or 2."},
            {"input": "3", "output": "3", "explanation": "1+1+1, 1+2, or 2+1."},
        ],
        "starter_code": _stubs("Compute Fibonacci ways for n steps and print result."),
        "test_cases": [
            ("2\n", "2", True),
            ("3\n", "3", True),
            ("1\n", "1", False),
            ("5\n", "8", False),
            ("10\n", "89", False),
        ],
    },
]


def seed_initial_data(db: Session) -> None:
    """Populate initial DSA problems, test cases, and a demo user idempotently."""
    existing_slugs = {row[0] for row in db.query(Problem.slug).all()}
    for item in SEED_PROBLEMS:
        if item["slug"] in existing_slugs:
            continue
        problem = Problem(
            slug=item["slug"],
            title=item["title"],
            difficulty=item["difficulty"],
            category=item["category"],
            statement=item["statement"],
            constraints=item["constraints"],
            examples_json=json.dumps(item["examples"]),
            starter_code_json=json.dumps(item["starter_code"]),
        )
        db.add(problem)
        db.flush()
        for idx, (inp, exp, is_sample) in enumerate(item["test_cases"], start=1):
            db.add(
                TestCase(
                    problem_id=problem.id,
                    input_data=inp,
                    expected_output=exp,
                    is_sample=is_sample,
                    order_index=idx,
                )
            )

    demo_user = db.query(User).filter(User.username == "demo_candidate").first()
    if demo_user is None:
        db.add(
            User(
                username="demo_candidate",
                email="demo@mycodejudge.local",
                password_hash=hash_password("demo1234"),
                solved_count=2,
                score=250,
            )
        )
    db.commit()
