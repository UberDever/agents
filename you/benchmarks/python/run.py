"""One generation, one sandbox run, no model rewrite. Compare with the normal CLI."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import bench

# Original ten tasks and their fixtures, before the four extra cases in bench.py.
NAMES = "sigils challenge names config logs files env build diagnose grep".split()
CASES = {case[0]: case for case in bench.CASES}


def python_run(case, args, folder, context):
    name, prompt, expected, _, _ = case
    env = {"HOME": str(context.parent), "LANG": "C.UTF-8", "LLM_MODEL": args.model,
           "YOU_CONTEXT": str(context), "YOU_BENCH_SOCKET": "/run/tiles-583.sock"}
    start = time.monotonic()
    script = ""
    try:
        proc = subprocess.run([bench.NODE, bench.APP, "--code", "python", prompt], cwd=folder,
                              stdin=subprocess.DEVNULL, env=env, text=True, capture_output=True,
                              timeout=args.timeout)
        script = proc.stdout
        if proc.returncode:
            result = dict(status="generation", answer="", error=proc.stderr.strip()[-300:])
        else:
            run = subprocess.run([bench.NODE, HERE / "execute.mjs"], cwd=folder, input=script,
                                 env=env, text=True, capture_output=True,
                                 timeout=max(0.01, args.timeout - (time.monotonic() - start)))
            if run.returncode:
                raise RuntimeError(run.stderr[-1000:])
            result = json.loads(run.stdout)
    except subprocess.TimeoutExpired:
        result = dict(status="timeout", answer="")
    answer = result["answer"].strip()
    passed = result["status"] == 0 and (expected(answer) if callable(expected) else answer == expected)
    return dict(case=name, model=args.model, seconds=round(time.monotonic()-start, 3),
                passed=passed, script=script, **result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model")
    parser.add_argument("output", type=Path)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--python-only", action="store_true", help="Skip the unchanged chat baseline")
    parser.set_defaults(think=False)
    args = parser.parse_args()
    done = set()
    if args.output.exists():
        for row in map(json.loads, args.output.read_text().splitlines()):
            if row["model"] != args.model:
                parser.error("Use a separate file for each model")
            done.add((row["case"], row["mode"]))
    with args.output.open("a") as log, tempfile.TemporaryDirectory(prefix="you-python-") as tmp:
        folder = Path(tmp) / "project"
        for path, body in bench.FILES.items():
            if path.startswith("repos/"):
                continue
            target = folder / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body)
        for i, name in enumerate(NAMES):
            modes = ("python", "cli") if i % 2 == 0 else ("cli", "python")
            for mode in (("python",) if args.python_only else modes):
                if (name, mode) in done:
                    continue
                run = python_run if mode == "python" else bench.run
                context = Path(tmp) / "context"
                context.write_text(CASES[name][3])
                row = run(CASES[name], args, folder, context)
                if row.get("error") == "you: fetch failed":
                    raise RuntimeError("Cannot reach local Ollama")
                row["mode"] = mode
                print(json.dumps(row), file=log, flush=True)
                print(name, mode, "PASS" if row["passed"] else "FAIL", row["seconds"], flush=True)


if __name__ == "__main__":
    main()
