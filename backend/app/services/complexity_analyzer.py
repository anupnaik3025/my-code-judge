import ast
import re


def estimate_time_complexity(language: str, source_code: str) -> str:
    """Return a static heuristic Big-O time complexity hint without external APIs."""
    if language == "python":
        return _estimate_python(source_code)
    return _estimate_braced_language(source_code)


def _estimate_python(source_code: str) -> str:
    """Inspect Python AST loop nesting, sorting calls, and self-recursion."""
    try:
        tree = ast.parse(source_code)
    except SyntaxError:
        return "Unknown (syntax error)"

    max_loop_depth = 0
    has_sort = False
    has_recursion = False
    defined_funcs = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}

    def visit(node: ast.AST, loop_depth: int, current_fn: str | None) -> None:
        nonlocal max_loop_depth, has_sort, has_recursion
        next_depth = loop_depth
        next_fn = current_fn

        if isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
            next_depth += 1
            max_loop_depth = max(max_loop_depth, next_depth)
        elif isinstance(node, ast.FunctionDef):
            next_fn = node.name
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id == "sorted":
                    has_sort = True
                if current_fn and node.func.id == current_fn and current_fn in defined_funcs:
                    has_recursion = True
            elif isinstance(node.func, ast.Attribute) and node.func.attr == "sort":
                has_sort = True

        for child in ast.iter_child_nodes(node):
            visit(child, next_depth, next_fn)

    visit(tree, 0, None)
    return _format_complexity(max_loop_depth, has_sort, has_recursion)


def _estimate_braced_language(source_code: str) -> str:
    """Approximate loop nesting and sort usage for JavaScript and Java."""
    stripped = re.sub(r"//.*?$|/\*.*?\*/", "", source_code, flags=re.DOTALL | re.MULTILINE)
    has_sort = bool(re.search(r"\b(Arrays\.sort|Collections\.sort|\.sort\()\b", stripped))

    max_loop_depth = 0
    loop_stack: list[int] = []
    brace_depth = 0
    tokens = re.finditer(r"\b(for|while)\b\s*\(|\{|\}", stripped)
    pending_loop = False

    for match in tokens:
        token = match.group(0)
        if token.startswith("for") or token.startswith("while"):
            pending_loop = True
        elif token == "{":
            brace_depth += 1
            if pending_loop:
                loop_stack.append(brace_depth)
                max_loop_depth = max(max_loop_depth, len(loop_stack))
                pending_loop = False
        elif token == "}":
            if loop_stack and loop_stack[-1] == brace_depth:
                loop_stack.pop()
            brace_depth = max(0, brace_depth - 1)

    return _format_complexity(max_loop_depth, has_sort, has_recursion=False)


def _format_complexity(max_loop_depth: int, has_sort: bool, has_recursion: bool) -> str:
    """Translate structural signals into an interview-friendly complexity label."""
    if max_loop_depth >= 3:
        return f"O(N^{max_loop_depth}) heuristic (nested loops)"
    if max_loop_depth == 2:
        return "O(N^2) heuristic (double loop)"
    if has_sort:
        return "O(N log N) heuristic (sorting)"
    if max_loop_depth == 1:
        return "O(N) heuristic (single loop)"
    if has_recursion:
        return "Recursive (depends on branching & memoization)"
    return "O(1) heuristic (constant-time operations)"
