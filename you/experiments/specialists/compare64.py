"""Audit the recorded scores and compare complete, paired 64-probe runs offline."""
import argparse
from collections import defaultdict
from itertools import combinations
import json
from pathlib import Path
from statistics import median

from run import evidence, probes64


def read_scores(path):
    tests = {c["id"]: c for c in probes64()}
    scores = defaultdict(dict)
    for line in path.read_text().splitlines():
        row = json.loads(line)
        model, key = row["model"], row["case"]
        case = tests[key]
        if key in scores[model]:
            raise ValueError(f"{model} repeated {key}")
        if (row["prompt"], row["args"]) != (case["prompt"], case.get("args", [])):
            raise ValueError(f"{model} prompt or options changed on {key}")
        names = [c["name"] for c in row["calls"]]
        grounded = evidence(case, row["calls"])
        passed = row["status"] == 0 and grounded and case["grade"](row["answer"], names)[0]
        if (passed, grounded) != (row["passed"], row["grounded"]):
            raise ValueError(f"{model} grade changed on {key}")
        scores[model][key] = row
    if not scores or any(group.keys() != tests.keys() for group in scores.values()):
        raise ValueError("Expected 64 distinct probes for each model")
    return tests, scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--misses", action="store_true")
    parser.add_argument("--case", help="Inspect one probe and compare the recorded answers")
    args = parser.parse_args()
    tests, scores = read_scores(args.log)
    if args.case:
        if args.case not in tests:
            parser.error("Choose from " + ", ".join(sorted(tests)))
        probe = tests[args.case]
        print(json.dumps({k: v for k, v in probe.items() if not callable(v)}, indent=2))
        for model, group in scores.items():
            row = group[args.case]
            print(model, "PASS" if row["passed"] else "FAIL", row["seconds"], "seconds")
            print("  answer", repr(row["answer"]))
            for call in row["calls"]:
                print(" ", call["name"], repr(call["arguments"]), "returned", repr(call["output"]))
        return
    for model, group in scores.items():
        rows = list(group.values())
        times = sorted(r["seconds"] for r in rows)
        calls = [c for r in rows for c in r["calls"]]
        print(model, sum(r["passed"] for r in rows), "/ 64")
        for category in ("admin", "code", "hist", "lookup"):
            subset = [r for key, r in group.items() if key.startswith(category + "_")]
            print(" ", category, sum(r["passed"] for r in subset), "/ 16",
                  f'{sum(r["seconds"] for r in subset):.2f}s')
        print(f"  median {median(times):.3f}s  p95 {times[60]:.3f}s  "
              f"max {max(times):.3f}s  total {sum(times):.3f}s")
        print("  calls", len(calls), "tool failures", sum(c["exit_code"] != 0 for c in calls),
              "retries", sum(r["retries"] for r in rows),
              "timeouts", sum(r["status"] == "timeout" for r in rows))
        if args.misses:
            for r in rows:
                if not r["passed"]:
                    key = r["case"]
                    print(f"  {key} {r['answer']!r} expected {tests[key]['expected']!r}",
                          "" if r["grounded"] else "(missing evidence)")
    for a, b in combinations(scores, 2):
        first = {k for k in tests if scores[a][k]["passed"]}
        second = {k for k in tests if scores[b][k]["passed"]}
        print(f"{a} vs {b}  exclusive wins {len(first-second)} to {len(second-first)}"
              f"  both passed {len(first & second)}  both missed {len(tests.keys() - first - second)}")


if __name__ == "__main__":
    main()
