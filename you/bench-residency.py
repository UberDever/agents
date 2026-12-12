"""Measure the same CLI case with an unloaded model and then a resident model."""
import argparse
import json
from pathlib import Path
import tempfile
import time
from urllib.request import urlopen

from bench import CASES, run


def loaded():
    with urlopen("http://127.0.0.1:11434/api/ps", timeout=10) as response:
        return [model["name"] for model in json.load(response)["models"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--warm", type=int, default=3)
    args = parser.parse_args()
    args.think = False
    if args.warm < 1:
        parser.error("at least one warm request is required")
    case = next(c for c in CASES if c[0] == "grep")
    with args.output.open("x", encoding="utf-8") as log, tempfile.TemporaryDirectory() as tmp:
        if args.model in loaded():
            data = json.dumps(dict(model=args.model, keep_alive=0)).encode()
            with urlopen("http://127.0.0.1:11434/api/generate", data=data, timeout=60) as response:
                response.read()
            for _ in range(60):
                if args.model not in loaded():
                    break
                time.sleep(0.5)
        for i in range(args.warm + 1):
            before = loaded()
            if bool(i) != (args.model in before):
                raise RuntimeError(f"Unexpected residency before request {i}: {before}")
            row = run(case, args, Path(tmp), Path(tmp) / "context")
            row.update(residency="warm" if i else "cold", before=before, after=loaded())
            print(json.dumps(row), file=log, flush=True)
            print(args.model, row["residency"], row["seconds"], row["status"], flush=True)
            if row["status"] != 0 or args.model not in row["after"]:
                raise RuntimeError("Request failed or model did not stay loaded")


if __name__ == "__main__":
    main()
