"""Small end-to-end benchmark for you. Never execute generated commands."""
import argparse
import ast
import json
import os
from pathlib import Path
import re
import shlex
import statistics
import subprocess
import tempfile
import time

APP = Path(__file__).resolve().parents[1] / "app.mjs"
NODE = "/opt/you/node/bin/node"
FILES = {
    "bin/inxi": "", "bin/iconv": "", "bin/id": "", "bin/ipcs": "", "bin/i386": "",
    "src/bytes.go": """package syntax
func SigilByte(b byte) bool {
    return b >= '!' && b <= '~' && SymbolByte(b)
}
func SymbolByte(b byte) bool {
    switch b {
    case '(', ')', '[', ']', '{', '}', '#':
        return false
    }
    return !(b == ' ' || (b >= '\\t' && b <= '\\r'))
}
""",
    "examples/tiles/README.md": "From this directory build with:\n\n    cc -std=c11 main.c -o tiles -lm\n",
    "examples/tiles/main.c": "int main(void) { return 0; }\n",
    "etc/server.conf": "# port=9100\nport=8231\n",
    "etc/server.conf.old": "port=7777\n",
    "logs/server.log": "INFO starting\nERROR bind failed\nINFO retry\nERROR shutting down\n",
    "repos/elm/Readme.md": "A desktop app for managing personal savings.\n",
    "repos/oak/README.md": "A C compiler for embedded targets.\n",
    "repos/tools/ash/README": "A static analyzer for Python source code.\n",
    "repos/oak/third_party/maple/README.md": "A vendored dependency checker.\n",
    "data/a.v0": "", "data/lib/b.vf": "", "data/lib/c.tree": "", "data/lib/c.tree.bak": "",
}

def grep_command(answer):
    try:
        words = shlex.split(answer)
    except ValueError:
        return False
    if words[:1] != ["grep"] or words[-2:] != ["ERROR", "logs/server.log"]:
        return False
    flags = words[1:-2]
    return (all(re.fullmatch(r"-[Hn]+|--with-filename|--line-number", f) for f in flags)
            and any("H" in f or f == "--with-filename" for f in flags)
            and any("n" in f[1:] and not f.startswith("--") or f == "--line-number" for f in flags))

def grep_template(answer):
    try:
        words = shlex.split(answer)
    except ValueError:
        return False
    if not words or words[0] != "grep" or words[-1] not in ("~/dev", "~/dev/"):
        return False
    flags = words[1:-2]
    excluded = {w[10:] for w in flags if w.startswith("--exclude=")}
    options = "".join(w[1:] for w in flags if re.fullmatch(r"-[rRnH]+", w))
    return (len(words) >= 4 and not words[-2].startswith("-")
            and ("r" in options.lower() or "--recursive" in flags)
            and ("n" in options or "--line-number" in flags)
            and ("H" in options or "--with-filename" in flags)
            and ({"*.c", "*.h"} <= excluded or "*.[ch]" in excluded)
            and not any(w.startswith("--include") for w in flags))

def python_snippet(answer):
    block = re.fullmatch(r"python3 <<'(EOF_*)'\n(.+)\n\1", answer, re.S)
    if not block or block[1] in block[2].splitlines():
        return False
    try:
        tree = ast.parse(block[2])
    except SyntaxError:
        return False
    calls = {ast.unparse(n.func).split(".")[-1] for n in ast.walk(tree) if isinstance(n, ast.Call)}
    return {"Tk", "Button", "mainloop"} <= calls and bool(calls & {"pack", "grid", "place"})

# id, request, expected text or predicate, supplied context, code-only mode
CASES = [
    ("sigils", "Read src/bytes.go. How many distinct bytes satisfy SigilByte? Return just the decimal count.", "87", "", False),
    ("challenge", "Verify the previous claim against src/bytes.go. Do both '~' and '?' pass SigilByte? Reply only yes or no.",
     "yes", "Previous answer: Neither tilde nor question mark is a valid sigil.", False),
    ("names", "Inspect ./bin. List all filenames consisting of exactly four ASCII letters starting with i. Return only the names separated by spaces.",
     lambda s: sorted(s.split()) == ["inxi", "ipcs"], "", False),
    ("config", "Inspect etc/server.conf and return the active port number only.", "8231", "", False),
    ("logs", "Inspect logs/server.log. Return the line numbers containing ERROR, separated by spaces, with no prose.", "2 4", "", False),
    ("files", "Find all .v0, .vf and .tree files recursively in data. Return only their basenames separated by spaces.",
     lambda s: sorted(s.split()) == ["a.v0", "b.vf", "c.tree"], "", False),
    ("env", "Read the exported YOU_BENCH_SOCKET variable. Print its exact value only.", "/run/tiles-583.sock", "", False),
    ("build", "Find the example's build instructions. Return only one shell command using a relative cd, && and the documented compilation command verbatim.",
     lambda s: s in ("cd examples/tiles && cc -std=c11 main.c -o tiles -lm", "cd ./examples/tiles && cc -std=c11 main.c -o tiles -lm"), "", False),
    ("diagnose", "From the supplied build log, return only the name of the missing header.",
     "raylib.h", "main.c:3:10: fatal error: raylib.h: No such file or directory\ncompilation terminated.\nmake: *** [all] Error 1", False),
    ("projects", "Find developer tools recursively in repos. Read the READMEs. Exclude third_party. Return only the project directory basenames separated by spaces.",
     lambda s: sorted(s.split()) == ["ash", "oak"], "", False),
    ("omitted", "Print a grep command that greps all files with their lineno and filepath, running from ~/dev and filtering out C-related files.", grep_template, "", True),
    ("template", "Give a recursive grep command template for ~/dev showing filenames and line numbers. Exclude .c and .h files. Use a placeholder for the search term.", grep_template, "", True),
    ("tk", "Write a Python Tkinter snippet opening a window with one button in the center.", python_snippet, "", True),
    ("grep", "Give a single grep command for ERROR in logs/server.log showing filename and line number. Use short or long flags before the pattern.", grep_command, "", True),
]

def run(case, args, folder, context):
    name, prompt, expected, previous, code = case
    context.write_text(previous, encoding="utf-8")
    env = dict(os.environ, HOME=str(context.parent), LLM_MODEL=args.model, YOU_CONTEXT=str(context),
               YOU_CONTEXT_LIMIT="8000", YOU_BENCH="1", YOU_BENCH_SOCKET="/run/tiles-583.sock", NO_COLOR="1")
    env.pop("YOU_THINK_SECONDS", None)
    flags = (["--think"] if args.think else []) + (["--code"] if code else [])
    start = time.monotonic()
    try:
        p = subprocess.run([NODE, APP, *flags, prompt], cwd=folder, env=env,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=args.timeout)
        status, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        status, out, err = "timeout", e.stdout or b"", e.stderr or b""
    seconds = round(time.monotonic() - start, 3)
    answer = out.decode(errors="replace").strip()
    trace = err.decode(errors="replace")
    passed = status == 0 and (expected(answer) if callable(expected) else answer == expected)
    tokens = re.findall(r"^\[tokens\] (\d+)", trace, re.M)
    tools = re.findall(r"^\[tool\] (\w+)", trace, re.M)
    return dict(case=name, model=args.model, flags=flags, seconds=seconds, status=status,
                passed=passed, tools=tools, output_tokens=sum(map(int, tokens)) if tokens else None,
                duplicates=trace.count("Duplicate call."),
                retries=trace.count("[retry]"), thinking_blocks=trace.count("[thinking]"),
                prompt=prompt, context=previous, answer=answer,
                error=next((line for line in reversed(trace.splitlines()) if line.startswith("you:")), None))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Ollama tag. Omit to list cases without inference.")
    parser.add_argument("--think", action="store_true", help="Use --think for all tasks, including --code")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=240, help="Seconds per invocation")
    parser.add_argument("--output", type=Path, help="New JSONL file for individual results")
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    if args.repeat < 1 or args.timeout < 1:
        parser.error("repeat and timeout must be positive")
    if set(args.cases) - {c[0] for c in CASES}:
        parser.error("unknown case, run without arguments to list cases")
    cases = [c for c in CASES if not args.cases or c[0] in args.cases]
    if not args.model:
        for name, prompt, *_ in cases:
            print(f"{name:10} {prompt}")
        return
    results = []
    with tempfile.TemporaryDirectory(prefix="you-bench-") as tmp:
        folder = Path(tmp) / "project"
        for name, content in FILES.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        with (args.output or Path(os.devnull)).open("x" if args.output else "w", encoding="utf-8") as log:
            for iteration in range(1, args.repeat + 1):
                for case in cases:
                    row = run(case, args, folder, Path(tmp) / "context")
                    row["iteration"] = iteration
                    results.append(row)
                    print(json.dumps(row), file=log, flush=True)
                    verdict = "PASS" if row["passed"] else "FAIL"
                    print(f"{iteration} {row['case']:10} {verdict} {row['seconds']:7.2f}s "
                          f"tools={len(row['tools'])} retries={row['retries']}", flush=True)
                    if not row["passed"]:
                        print(ascii(row["error"] or row["answer"] or row["status"])[:200], flush=True)
    total = sum(r["passed"] for r in results)
    print(f"{total}/{len(results)} passed, median {statistics.median(r['seconds'] for r in results):.2f}s")
    tokens = sum(r["output_tokens"] or 0 for r in results)
    print(f"{tokens} reported output tokens, {sum(len(r['tools']) for r in results)} tool attempts")
    return int(total != len(results))

if __name__ == "__main__":
    raise SystemExit(main())
