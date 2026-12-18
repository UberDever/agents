# Comparing three local 4B models on 64 new prompts each

**Keep Qwen3.5 4B as the default.** On 18 December 2026 it completed the 64 requests in 210 seconds, had the most strict passes and avoided all timeouts. Its three-point advantage over Smeagle came entirely from history. They each passed 25 of the other 48 requests. Smeagle had one more Linux pass and Qwen had one more lookup pass.

| Model | Strict passes | Linux /16 | Code /16 | History /16 | Lookups /16 |
|---|---:|---:|---:|---:|---:|
| Stock Qwen3.5 | **39/64 (60.9%)** | 9 | 6 | 14 | 10 |
| Smeagle | 36/64 (56.3%) | 10 | 6 | 11 | 9 |
| Qweble-Sol | 34/64 (53.1%) | 7 | 5 | 13 | 9 |

| Model | Median s | P95 s | Worst s | Total s | Timeouts | Failed calls / attempts | GPU GB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Stock Qwen3.5 | 1.80 | 8.13 | 20.51 | 209.75 | 0 | 2/20 | 3.36 |
| Smeagle | 1.89 | 8.76 | 45.01 | 246.67 | 1 | 7/24 | 3.19 |
| Qweble-Sol | 1.93 | 13.35 | 45.02 | 304.63 | 2 | 8/28 | 3.19 |

All three passed the same 28 probes and missed the same 18. On the 15 probes where Qwen and Smeagle differed, Qwen won nine and Smeagle six. This small, single-run comparison supports keeping the current default. It leaves considerable uncertainty about the ranking on other tasks.

## What happened on local lookups

The 16 live requests accounted for 130, 162 and 221 seconds respectively in the table order. Failed tool calls include blocked duplicates. Smeagle repeated a Python call six times after indexing a JSON list as a dictionary. Qweble-Sol hit five duplicate blocks on the ID-counting task. Both requests reached the 45-second limit. Qweble-Sol also timed out on the manual lookup. No model used the CLI's empty-answer retry.

For a second, manual reading I counted a final answer as useful if it contained the requested value backed by matching tool evidence, even with extra text, an extra flag or equivalent number formatting. This review only covers the lookup subset. It leaves the original scores unchanged.

| Model | Useful /16 | Additional cases credited in manual review |
|---|---:|---|
| Stock Qwen3.5 | 15 | Event state, INI value, CSV total, node name, repeated ID |
| Smeagle | 13 | Tail options, INI value, on-call alias, endpoint |
| Qweble-Sol | 13 | Tail options, event state, INI value, CSV total |

For example, the CSV total was 83. Two models printed `83.0`. Smeagle appended a stray `</tool_response>` to two correct answers, making them unsuitable for direct use in shell substitutions. Qweble-Sol retrieved the correct zone and endpoint, then asked Python for the machine hostname and returned that instead. The last case fails both readings.

## Shared failure modes

- **Finding a manual option.** All three searched `man wc` for “maximum display width”. The [manual tool](../../lib/tools.mjs) returned only the matching description, omitting `--max-line-length` on the previous line. After a successful focused lookup the [CLI](../../app.mjs) removes tools. Qwen and Smeagle guessed `--max-width`. Qweble-Sol timed out.
- **Answer formatting.** The CLI asked for exact paths after a focused lookup, even when the user requested just a value. None of the three returned the bare theme `cobalt`, although all three located it in the correct INI file.
- **Linux reasoning.** All three picked the wrong route, miscalculated both the umask result and the cron schedule, and copied the memory value in kB into a request for MiB. The correct results were `wg0`, `0640`, 30 weekly launches and 3072 MiB.
- **Code comprehension.** All three mispredicted the Go slice append and both Lua output questions. Each did reproduce the selected historical Python snippet with the original quoting intact.

## Lookup replay

After the CLI began keeping manual entries together and respecting the requested format after lookups, stock Qwen passed [6/6 in a separate replay](lookup-fix.jsonl), up from 3/6 on the same prompts with the same model digest. It recovered `--max-line-length` from the description in `man wc` and returned just `dropped` and `cobalt` for the two file searches. The other three answers remained correct. This focused check leaves the original 64-probe scores unchanged.

Run from `you/experiments/specialists` with a fresh output filename.

```bash
python3 run.py 64 fresh-lookups.jsonl you-qwen3.5:4b --cases \
  lookup_binary lookup_manual lookup_width lookup_literal lookup_selector lookup_suffix
```

## What the probes cover

These are original tasks for `you`. The [NL2Bash corpus](https://github.com/TellinaTool/nl2bash), [InterCode-ALFA](https://github.com/westenfelder/InterCode-ALFA) and [HumanEval](https://github.com/openai/human-eval) cover command generation or coding. This comparison also exercises numbered history, evidence from local tools and the CLI's actual routing decisions. Scores apply only to this set.

| Area | Prompts | Examples |
|---|---:|---|
| [Linux administration](admin64.py) | 16 | Ten diagnoses and calculations, six read-only Bash commands via `--code` |
| [Programming](coding64.py) | 16 | Eight output predictions and eight short repairs or snippets across Go, Lua, Python, JS, C and Rust |
| [History](recall64.py) | 16 | Thirty synthetic records, selective recall, tool arguments, failed commands and misleading output |
| [Local tools](lookup64.py) | 16 | Installed manuals, executables, environment variables, file searches, sandboxed computations and multi-source lookups |

All 64 prompts are distinct from the earlier trial. They were written and checked before inference. Each model saw them once in the same order, cycling through the four areas. Numbered history and local files were recreated in a fresh temporary home and project for each request. The 19 test files and two exported variables are synthetic. Only the CLI sees the fixtures. It never receives the grading keys.

## Conditions and scoring

The runs used the [same presets and laptop](README.md) as the smaller comparison. Ollama served one model at a time with an 8,192-token context, Q4_K_M weights, temperature zero, and thinking disabled. The baseline was already loaded. Request times include CLI startup, tool calls and retries. They exclude preloading. The 95th percentile is the 61st ordered time out of 64. One pass in fixed model order limits what small timing or accuracy differences can tell us.

Each task earns at most one point. The recorded score uses the original checks throughout.

- Command probes require the requested literal arguments and allow harmless quoting differences. The CLI syntax-checks Bash. No generated shell commands run.
- Programming probes compare tokens against reference answers with some accepted variants. This can reject equivalent snippets and overlook punctuation errors. These short probes measure text generation and comprehension. They do not measure builds or runtime behavior.
- History and diagnosis answers require the requested text. Markdown code wrappers are allowed.
- Local lookups require both the answer and matching evidence from the named tools. Evidence checks match fragments in successful tool outputs. The CLI's Python tool executes in its existing read-only sandbox. A successful tool call can still supply irrelevant or incomplete evidence.

## Reproduce

From `you/experiments/specialists`, use the installed [benchmark presets](README.md#repeat-the-comparison). The runner needs the same Linux utilities and man pages, Pi's ripgrep and fd, and Bubblewrap. Use a new log path for each run.

```bash
python3 run.py 64 fresh.jsonl
python3 compare64.py fresh.jsonl --misses
python3 compare64.py fresh.jsonl --case lookup_width
```

[Recorded prompts, answers, tool traces and timings](probes64.jsonl) can also be audited without inference using `python3 compare64.py probes64.jsonl --misses`. The verifier checks 64 unique records per model and replays the original grading rules.
