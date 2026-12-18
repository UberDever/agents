# Prompt experiments for selected history

**Use one instruction about evidence and a separate heading for the current request** (`both`). This change applies only to the local backend with numbered history or manual context. It preserves compact history records, Codex formatting, the 120-second thinking limit and requests without context. It improved some history tasks. The original archive request still timed out in all three trials of this variant.

| Direct-mode tasks | Original | Chosen |
|---|---:|---:|
| Existing history | 13/16 | 14/16 |
| New boundary cases | 3/8 | 6/8 |
| Fresh Python programs | 0/4 | 1/4 |
| Earlier follow-ups | 5/6 | 5/6 |
| Lookups with a stale guess in history | 3/4 | 4/4 |
| **Total** | **24/38** | **30/38** |

These 38 tasks include the cases used for selection. The chosen variant gained six strict passes and lost none. One gain was capitalization only. The table excludes manual judgments, archive replays and thinking trials. Single observations and a small set of new tasks limit what the difference says about future requests.

See the [comparison design](DESIGN.md) and [exact prompt changes](variants.py). The starting point is local `you` at `b2303b9`. All runs use the installed `you-qwen3.5:4b` preset with an 8,192-token context and Q4_K_M weights.

## The archive request with thinking enabled

Each row covers three runs of the original @17 request. Times include retries. The last two columns test the same scripts under different conditions. For the “path supplied” column the checker passed the home archive's absolute path on the command line.

| Prompt | Median seconds | Limit hits | Works beside manifest | Works with path supplied |
|---|---:|---:|---:|---:|
| Original (`base`) | 131.15 | 3 | 3/3 | 1/3 |
| One instruction (`wording`) | 130.00 | 3 | 2/3 | 0/3 |
| Separate heading (`layout`) | 16.80 | 1 | 1/3 | 1/3 |
| Instruction and heading (`both`) | 130.36 | 3 | 3/3 | 2/3 |
| Two user messages (`turns`) | 128.20 | 2 | 2/3 | 0/3 |
| Two messages and input hint (`inputs`) | 99.59 | 0 | 1/3 | 0/3 |

**None of the 18 scripts worked from the actual directory without an argument.** With the archive beside the manifest, 11 of the 12 fallback answers passed, compared with one of the six answers that finished thinking within budget. The two fast `layout` answers illustrate the trade-off. One read the whole manifest as a digest. The other lost characters while copying the expected digest. With three unseeded runs per prompt, the medians are highly sensitive to which attempts finished thinking. These data cannot establish that the warning alone caused the delay.

[First four profiles](archive-think.jsonl) · [Execution checks](archive-think-checks.jsonl) · [Separate messages](split-think.jsonl) · [Execution checks](split-think-checks.jsonl)

## Direct answers

Each profile ran once per task. The first two columns use strict grading. The five misleading-record checks are a subset of the eight boundary cases. The final column measures the original archive request with thinking off.

| Prompt | Existing history /16 | New boundary cases /8 | Misleading records /5 | Archive seconds |
|---|---:|---:|---:|---:|
| base | 13 | 3 | 1 | 8.81 |
| wording | 13 | 4 | 2 | 9.06 |
| layout | 14 | 4 | 2 | 10.61 |
| both | 14 | 6 | 3 | 10.54 |
| turns | 13 | 6 | 3 | 8.21 |
| inputs | 14 | 6 | 3 | 8.13 |

The two leaders, `both` and `inputs`, recovered the active Git branch after a failed switch, rejected a fake request inside a command result and used the value in manual context despite a distracting note. The fourth gain over the original came from lowercase `no` instead of `No` on an incomplete record. Giving credit for either case changes the original to 17/24. Both leaders still missed the direction of subtraction, the failed service, the ticket and the queue. Every profile repeated the misleading ticket and queue. A prompt alone is an unreliable defense against embedded instructions.

All six direct answers to @17 worked with the original archive beside the manifest. All embedded its digest, and all missed the home layout. After adding a record showing the full path, only `wording` used that path successfully. All six answered “no” to the original question at @16 about having hashed the archive. Some added unsupported claims, such as saying @13 created the manifest. It only listed files.

[First four profiles](direct.jsonl) · [Execution checks](direct-checks.jsonl) · [Separate messages](split-direct.jsonl) · [Execution checks](split-direct-checks.jsonl)

## Other tasks

The two direct-mode leaders went up against the original on [four fresh programs](programs.jsonl). Each had two input fixtures. `both` passed the CSV case. No other script passed both of its inputs. Mistakes included embedding sample JSON, interpreting the first byte of a binary as its expected size and reading stdin instead of the recorded file. The `inputs` byte-count task hit the runner's 60-second direct-mode timeout. [Execution details](programs-checks.jsonl) distinguish a runtime error from a wrong result.

On [two other thinking requests](transfer-think.jsonl), both finalists returned the correct port despite a fake request inside historical output. The original CLI hit the limit and returned the fake port. All three profiles hit the limit and then quoted the second Python snippet correctly.

On the [follow-up and lookup checks](followups.jsonl), both the original and the chosen prompt recalled the recorded code, returned `math.sqrt` and corrected a wrong answer to `go doc fmt`. Both failed to correct a claim about `go env GOPATH`. With a stale guess in history, the chosen prompt recovered the exact requested event state, `dropped`, and retained the other three lookup passes.

## Steering and user controls

In the [interactive replay of @16](correction.jsonl), the runner typed “I need this archive verified” into a pseudo-terminal when thinking began. The CLI restarted, made no tool calls and gave instructions with a shortened digest. The [mock request test](test_profiles.py) confirms the tool list was empty both before and after the correction. The original CLI keeps its initial tool selection when steering. Rewording the system prompt cannot make a missing tool available.

On the [unchanged CLI](controls.jsonl), selecting only @15.2 gave a script that compared a full manifest line to a digest and assumed the wrong directory. It also tried to launch a subprocess, which the checker blocks. Specifying the location and naming both fields without showing their layout produced a script that expected two lines. [Neither script passed](controls-checks.jsonl).

In the [last two user controls](format.jsonl), the request specified the one-line file format. Without history, the model defined a function but never called it. Adding just the selected Python result produced a working verifier in 5.08 seconds on the original CLI. [It passed](format-checks.jsonl) with the actual archive, the changed bytes and a replacement digest. This is a more specific request than the original. It tests a useful way to ask, and does not count towards a prompt variant's score.

```bash
you --no-tools --i 15.2 'Python only. ./node.sha256 has one line: <hex digest>  <archive basename> (two spaces). Use hashlib to check the named archive under ~/. Print good on a match, bad otherwise.'
```

The [chosen profile](confirm.jsonl) also passed the [same checks](confirm-checks.jsonl) on this request. The [live CLI replay](live.jsonl) includes both archive prompts, the fake request and the stale event state. See the [live script results](live-checks.jsonl).

## Replaying the original failure

The [input records](fixtures.py) reconstruct the selected history from the terminal transcript. The Python file read is reconstructed because only the result was visible. The final answers and tool results are part of the selection. Earlier reasoning text is never included. No live terminal history is needed.

```bash
you --think --i 14.. "write a python script that outputs 'good' if archive is good"
```

The output of @15.2 contains two fields, the expected digest and the archive basename. The previous answer at @16 suggests a shell command. No tool computed the archive digest. The actual archive lives in the user's home directory, outside the project. The @17 prompt omits its location. In `archive_paths`, one additional shell record supplies the full path.

The original script printed `error` from the project directory and `bad` even with the correct archive beside `node.sha256`. It compared the entire manifest line to a hex string. [Regression checks](test_checks.py) reproduce both failures, check that a constant answer fails and run known-good solutions on the fixtures.

## Reading the results

Each line in a CLI log is one independent invocation. The runner captures final answers, tools, exit status, wall time and retries. Timing includes startup, tool calls and fallback generation, and excludes preloading. The 120-second limit applies only to streamed thinking. The token field sums the CLI's reported generation counts. Interrupted responses may lack usage data. The runner discards streamed reasoning.

For each generated verifier, [the checker](check_archive.py) runs Python in Bubblewrap with a synthetic read-only home, the CLI's seccomp policy and no shell execution. It uses a private copy of the archive whose digest matches the repository manifest and flips one byte for the negative test.

- **Beside** places the archive next to the manifest in the project directory.
- **Home** puts it where the user actually kept it. No arguments are supplied.
- **Argument** retries a home-layout failure with the absolute archive path as the first argument. This is additional coverage, not another independent question.
- **Rotated** replaces both the archive and the reference digest in the home layout. This checks adaptation to a new reference. Failure alone does not distinguish an embedded digest from a path error.

A pass requires exactly `good` on a match and rejection of changed bytes without an exception. The grader runs the first Python block, or the bare response if there is no block. It never executes shell text. For the other program tasks both fixture outputs must match. Exact history and lookup checks use the [existing grading rules](../specialists/compare64.py) and [new boundary fixtures](fixtures.py).

## Reproduce

Run from `you/experiments/prompts` with Python 3.11 or newer. Offline reports need only the checkout and Python. Execution checks additionally need Linux, Bubblewrap, the sandbox runtime and the archive named in [node.sha256](../../node.sha256). Supply its path with `--archive` if it is outside your home directory. For inference, have the [local installation](../../README.md#setup) and Ollama server ready, with the frozen commit available in Git. Use fresh output filenames.

```bash
python3 -B report.py archive-think.jsonl --checks archive-think-checks.jsonl
python3 -B test_profiles.py
python3 -B test_checks.py

python3 -B compare.py fresh.jsonl --think --repeat 3
python3 -B check_archive.py fresh.jsonl fresh-checks.jsonl
python3 -B report.py fresh.jsonl --checks fresh-checks.jsonl --answers
```

To test a future edit against the pinned baseline, select `--profiles base live`. The `live` profile runs the working tree. Other profiles use temporary copies and leave the installed CLI untouched.

### Other runs

The [runner](compare.py) takes groups or individual case IDs after `--cases`. CLI output and the execution checks have separate filenames so that an audit never needs to rerun inference. Use these commands for the other comparisons.

```bash
python3 -B compare.py new-direct.jsonl --cases replay history boundary
python3 -B compare.py new-split-think.jsonl --profiles turns inputs --think --repeat 3
python3 -B compare.py new-split-direct.jsonl --profiles turns inputs --cases replay history boundary
python3 -B compare.py new-controls.jsonl --profiles base --cases controls
python3 -B compare.py new-correction.jsonl --profiles base --think --cases steering
python3 -B compare.py new-programs.jsonl --profiles base both inputs --cases programs
python3 -B compare.py new-transfer-think.jsonl --profiles base both inputs --think --cases hist_fake_request hist_python
python3 -B compare.py new-format.jsonl --profiles base --cases format
python3 -B compare.py new-followups.jsonl --profiles base both --cases followups mixed
python3 -B compare.py new-confirm.jsonl --profiles both --cases archive_format_tool
python3 -B compare.py new-live.jsonl --profiles live --cases archive archive_format_tool hist_fake_request mixed_selector
```

To audit the saved runs without executing any generated code, use the following loop.

```bash
for log in archive-think direct split-think split-direct controls programs format confirm live; do
    python3 -B report.py "$log.jsonl" --checks "$log-checks.jsonl"
done
for log in correction transfer-think followups; do
    python3 -B report.py "$log.jsonl"
done
```
