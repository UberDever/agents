"""Run one sequential comparison round on local Ollama. No model downloads."""
import argparse
import json
from pathlib import Path
import re
import statistics
import subprocess
import tempfile
import time
from urllib.request import Request, urlopen

import history
import linux
import programming

APP = Path(__file__).resolve().parents[2] / "app.mjs"
NODE = "/opt/you/node/bin/node"
MODELS = ["you-qwen3.5:4b", "you-bench-qweble:4b", "you-bench-smeagle:4b", "you-bench-mechanic:4b"]


def api(path, body=None):
    data = json.dumps(body).encode() if body else None
    request = Request("http://127.0.0.1:11434/api/" + path, data, {"Content-Type": "application/json"})
    with urlopen(request, timeout=90) as response:
        return json.load(response)


def load(model):
    start = time.monotonic()
    api("generate", {"model": model, "stream": False})
    seconds = time.monotonic() - start
    info = next(m for m in api("ps")["models"] if m["name"] == model)
    if info["context_length"] != 8192 or info["details"]["quantization_level"] != "Q4_K_M":
        raise RuntimeError(f"Unexpected preset: {info}")
    print(f"{model} ready in {seconds:.2f}s, {info['size']/1e9:.2f} GB", flush=True)
    return dict(load_s=round(seconds, 3), digest=info["digest"], size=info["size"],
                vram=info["size_vram"], context=info["context_length"])


def evidence(case, calls):
    if "proof" in case:
        return case["proof"](calls)
    if "requires" not in case:
        return True
    for call in calls:
        if call["exit_code"] != 0 or call["name"] not in case["requires"]:
            continue
        result = call["output"]
        if case["id"] == "grep":
            # Require all expected lines in the search result.
            term = re.search("string '(.*?)'", case["prompt"])[1]
            lines = case["files"]["report.txt"].splitlines()
            if all(re.search(rf"\b{i}:\s*{re.escape(line)}\s*$", result, re.M)
                   for i, line in enumerate(lines, 1) if term in line):
                return True
        elif case["id"] == "config":
            if re.search(r"\b" + re.search(r"^port=(\d+)", case["files"]["server.conf"], re.M)[1] + r"\b", result):
                return True
        elif f"Manual page: {case['page']}" in result.splitlines():
            return True
    return False


def measure(case, model):
    with tempfile.TemporaryDirectory(prefix="you-bench-") as directory:
        root = Path(directory)
        work = root / "project"
        work.mkdir()
        for name, contents in case.get("files", {}).items():
            path = work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contents)
        entries = case.get("history", [])
        for i, record in enumerate(entries, 1):
            (root / f"{i}.json").write_text(json.dumps(record))
        current = str(len(entries) + 1)
        pending = root / (current + ".pending")
        pending.mkdir()
        (pending / "start").touch()
        env = dict(PATH=f"{Path.home()}/.pi/agent/bin:/usr/bin:/bin", HOME=directory,
                   YOU_BENCH="1", YOU_HISTORY=directory, YOU_ACTIVE_ID=current,
                   LLM_MODEL=model, NO_COLOR="1", LANG="C.UTF-8")
        env.update(case.get("env", {}))
        start = time.monotonic()
        try:
            proc = subprocess.run([NODE, APP, *case.get("args", []), case["prompt"]],
                                  cwd=work, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=45)
            status, out, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            status, out, err = "timeout", exc.stdout or b"", exc.stderr or b""
        seconds = time.monotonic() - start
        path = pending / "assistant"
        calls = json.loads(path.read_text())["tools"] if path.exists() else []
        answer = out.decode(errors="replace").strip()
        trace = err.decode(errors="replace").replace(directory, "<home>")
        calls = json.loads(json.dumps(calls).replace(directory, "<home>"))
    names = [c["name"] for c in calls]
    passed, detail = case["grade"](answer, names) if status == 0 else (False, str(status))
    grounded = evidence(case, calls)
    if passed and not grounded:
        passed, detail = False, "correct text without required tool evidence"
    return dict(case=case["id"], prompt=case["prompt"], args=case.get("args", []),
                seconds=round(seconds, 3), status=status, answer=answer.replace(directory, "<home>"),
                calls=calls, grounded=grounded, retries=trace.count("[retry]"),
                tokens=sum(map(int, re.findall(r"^\[tokens\] (\d+)", trace, re.M))),
                passed=passed, detail=detail, trace=trace)


def probes64():
    import admin64
    import coding64
    import lookup64
    import recall64

    groups = [module.cases() for module in (admin64, coding64, recall64, lookup64)]
    cases = [case for group in zip(*groups, strict=True) for case in group]
    assert len(cases) == len({case["id"] for case in cases}) == 64
    for case in cases:
        assert case["grade"](case["expected"], [])[0], case["id"]
        assert not case["grade"]("", [])[0], case["id"]
        if "proof" in case:
            assert not evidence(case, []), case["id"]
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("round", type=int, choices=[1, 2, 64])
    parser.add_argument("output", type=Path)
    parser.add_argument("models", nargs="*")
    parser.add_argument("--cases", nargs="+", help="Run only these case IDs from the selected round.")
    args = parser.parse_args()
    if args.round == 64:
        cases = probes64()
        models = args.models or MODELS[:3]
    else:
        cases = programming.cases(args.round) + linux.cases(args.round) + history.cases(args.round)
        models = args.models or MODELS
    if args.cases:
        missing = set(args.cases) - {case["id"] for case in cases}
        if missing:
            parser.error("Unknown cases: " + ", ".join(sorted(missing)))
        cases = [case for case in cases if case["id"] in args.cases]
    if not set(models) <= set(MODELS):
        parser.error("Choose from " + ", ".join(MODELS))
    with args.output.open("x") as log:
        for model in models:
            metadata = load(model)
            rows = []
            for case in cases:
                row = dict(round=args.round, model=model, **metadata, **measure(case, model))
                rows.append(row)
                print(json.dumps(row), file=log, flush=True)
                print("PASS" if row["passed"] else "FAIL", row["case"], row["seconds"],
                      [c["name"] for c in row["calls"]], repr(row["answer"][:75]), flush=True)
            print(model, sum(r["passed"] for r in rows), "passed, median",
                  statistics.median(r["seconds"] for r in rows), flush=True)


if __name__ == "__main__":
    main()
