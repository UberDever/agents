"""Compare one installed Qwen model directly and via you, using identical user messages."""
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = Path(__file__).resolve().parent
MODEL = "you-qwen3.5:9b"
THINK = "--off" not in sys.argv
TIMEOUT = 150
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def direct(case, folder):
    text = "Collected context:\n" + case["evidence"] + "\n\nCurrent request:\n" + case["query"]
    payload = dict(model=MODEL, messages=[dict(role="user", content=text)],
                   max_tokens=8192, stream=True, stream_options={"include_usage": True})
    if not THINK:
        payload["reasoning_effort"] = "none"
    req = urllib.request.Request("http://127.0.0.1:11434/v1/chat/completions",
                                 json.dumps(payload).encode(), {"Content-Type": "application/json"})
    answer, thinking, tokens, status = "", False, None, "incomplete"
    deadline = time.monotonic() + TIMEOUT
    with HTTP.open(req, timeout=TIMEOUT) as resp:
        for line in resp:
            if time.monotonic() > deadline:
                raise TimeoutError
            if not line.startswith(b"data: ") or line.strip() == b"data: [DONE]":
                continue
            data = json.loads(line[6:])
            if data.get("usage"):
                tokens = data["usage"]["completion_tokens"]
            for choice in data.get("choices", []):
                delta = choice.get("delta") or {}
                thinking |= bool(delta.get("reasoning") or delta.get("reasoning_content"))
                answer += delta.get("content") or ""
                status = choice.get("finish_reason") or status
    return dict(answer=answer.strip(), status=status, thinking=thinking, tokens=tokens, tools=[])


def cli(case, folder):
    context = folder / "context"
    context.write_text(case["evidence"])
    env = dict(HOME=str(folder), PATH="/opt/you/node/bin:/usr/bin:/bin", LANG="C.UTF-8",
               LLM_MODEL=MODEL, NO_COLOR="1", YOU_CONTEXT=str(context), YOU_BENCH="1")
    flags = ["--think"] if THINK else []
    proc = subprocess.run(["/opt/you/node/bin/node", HERE.parents[1] / "app.mjs", *flags, case["query"]],
                          cwd=folder, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, timeout=TIMEOUT)
    calls = re.findall(r"^\[tool\] (\S+)", proc.stderr, re.M)
    return dict(answer=proc.stdout.strip(), status="stop" if not proc.returncode else "exit %d" % proc.returncode,
                thinking="[thinking]" in proc.stderr, tools=calls,
                tokens=sum(map(int, re.findall(r"\[tokens\] (\d+)", proc.stderr))))


def correct(case, answer):
    if case["name"] == "grep":
        try:
            cmd = shlex.split(answer)
        except ValueError:
            return False
        return cmd in (["grep", opt, "ERROR", "logs/server.log"] for opt in ("-Hn", "-nH"))
    return answer == case["expected"]


if __name__ == "__main__":
    cases = json.loads((HERE / "cases.json").read_text())
    out = HERE / ("answers.jsonl" if THINK else "answers-off.jsonl")
    finished = {(r["case"], r["mode"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
    for i, case in enumerate(cases):
        for run in ((direct, cli) if i % 2 == 0 else (cli, direct)):
            if (case["name"], run.__name__) in finished:
                continue
            with tempfile.TemporaryDirectory() as work:
                print("Starting", case["name"], run.__name__, flush=True)
                start = time.monotonic()
                try:
                    row = run(case, Path(work))
                except (TimeoutError, subprocess.TimeoutExpired):
                    row = dict(status="timeout", answer="")
                row.update(case=case["name"], mode=run.__name__, seconds=round(time.monotonic()-start, 2))
                row["pass"] = row["status"] == "stop" and correct(case, row["answer"])
                with out.open("a") as f:
                    print(json.dumps(row), file=f)
                print(row["status"], row["pass"], row["seconds"], str(row["answer"])[:90], flush=True)
