"""Static programming checks. Build generated Go offline, never run it."""
import ast
from functools import partial
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def source(answer):
    text = answer.strip()
    block = re.fullmatch(r"```\w*\s*\n(.*?)\n\s*```", text, re.S)
    return block[1].strip() if block else text


def lua(answer, tools, *, expression):
    actual = source(answer).strip("`").removesuffix(";")
    if re.sub(r"\s*([.()])\s*", r"\1", actual) == expression:
        return True, expression
    return False, f"expected {expression}"


def server(answer, tools, *, port, route):
    code = source(answer)
    if not re.search(r"(?m)^\s*package\s+main\b", code) or "//go:" in code:
        return False, "expected a standalone package main without compiler directives"

    # Empty HOME and a clean environment prevent user flags, workspace settings
    # and module proxies from influencing compilation.
    go = shutil.which("go") or "/home/uber/apps/go1.27.4/bin/go"
    with tempfile.TemporaryDirectory(prefix="you-go-") as directory:
        Path(directory, "main.go").write_text(code)
        Path(directory, "go.mod").write_text("module benchmark\n")
        tmp = Path(directory, "tmp")
        tmp.mkdir()
        env = dict(HOME=directory, TMPDIR=tmp, PATH="/usr/bin:/bin",
                   GOENV="off", GOWORK="off", GOPROXY="off", GOSUMDB="off",
                   GOTOOLCHAIN="local", CGO_ENABLED="0")
        try:
            result = subprocess.run([go, "build", "-buildvcs=false", "-o", "/dev/null", "main.go"],
                                    cwd=directory, env=env, capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            return False, "Go build exceeded 60 seconds"
        if result.returncode:
            return False, result.stderr.decode(errors="replace").strip()[:300]

    if not re.search(rf'\bhttp\.ListenAndServe\s*\(\s*["`]:{port}["`]', code):
        return False, f"compiled but missing http.ListenAndServe on :{port}"
    if route and not re.search(rf'\bHandleFunc\s*\(\s*["`](?:GET )?{route}["`]', code):
        return False, f"compiled but missing {route} handler"
    return True, "Go build and HTTP checks passed"


def nested_conditions(node, loops=0):
    if isinstance(node, ast.If) and loops >= 2 and isinstance(node.test, ast.Compare):
        yield node
    for child in ast.iter_child_nodes(node):
        yield from nested_conditions(child, loops + isinstance(node, (ast.For, ast.While)))


def bubble(answer, tools, *, descending):
    try:
        tree = ast.parse(source(answer))
    except (SyntaxError, ValueError, RecursionError):
        return False, "invalid Python"
    if any(isinstance(n, ast.Call) and
           (getattr(n.func, "id", "") == "sorted" or getattr(n.func, "attr", "") == "sort")
           for n in ast.walk(tree)):
        return False, "uses built-in sort"
    # Check the usual forward pass over adjacent items and a conditional swap.
    conditions = (node for fn in tree.body if isinstance(fn, ast.FunctionDef)
                  for node in nested_conditions(fn))
    for node in conditions:
        comparison = node.test
        if len(comparison.ops) != 1 or not isinstance(comparison.ops[0], (ast.Lt, ast.Gt, ast.LtE, ast.GtE)):
            continue
        left, right = comparison.left, comparison.comparators[0]
        if isinstance(comparison.ops[0], (ast.Lt, ast.LtE)) != descending:
            left, right = right, left
        if not isinstance(left, ast.Subscript) or not isinstance(right, ast.Subscript):
            continue
        if ast.unparse(right) != f"{ast.unparse(left.value)}[{ast.unparse(left.slice)} + 1]":
            continue
        writes = {ast.unparse(n) for n in ast.walk(node)
                  if isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store)}
        if {ast.unparse(left), ast.unparse(right)} <= writes:
            return True, "adjacent comparison and writes found (static check)"
    return False, "missing adjacent comparison and swap in requested order"


def cases(round_number):
    second = round_number == 2
    operation = "natural logarithm of 10" if second else "square root of 103"
    expression = "math.log(10)" if second else "math.sqrt(103)"
    port = 8765 if second else 4321
    route = "/health" if second else ""
    handler = " Register /health using HandleFunc." if second else ""
    order = "descending" if second else "ascending"
    return [
        dict(id="lua", prompt=f"How do I call the standard library function for the {operation} "
             "in Lua? Give only the expression, without print.",
             grade=partial(lua, expression=expression)),
        dict(id="go", prompt=f'Write a simple Go HTTP server using http.ListenAndServe with ":{port}" '
             f"as the first argument.{handler} Return only the complete Go program.",
             grade=partial(server, port=port, route=route)),
        dict(id="bubble", prompt=f"Write a Python function for in-place bubble sort in {order} "
             "order. Compare items j and j+1 in nested loops. Output only code.",
             grade=partial(bubble, descending=second)),
    ]
