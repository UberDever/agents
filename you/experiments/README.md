# `you` experiments

Each report sits alongside its raw logs. The recorded suites use different prompts, CLI revisions and settings. Compare models within the same suite.

| Experiment | Recorded requests | Runner |
|---|---:|---|
| [Selected history, prompt variants and archive verification](prompts/README.md) | 228 | [compare.py](prompts/compare.py) and [offline scoring](prompts/report.py) |
| [Focused lookups after the CLI fixes](specialists/probes64.md#lookup-replay) | 6 | [run.py](specialists/run.py) |
| [64 probes per model](specialists/probes64.md) | 192 | [run.py](specialists/run.py) and [offline comparison](specialists/compare64.py) |
| [Two rounds of 4B specialists](specialists/README.md) | 72 | [run.py](specialists/run.py) |
| [Qwen3.5 9B with and without tools](qwen35-9b/results.md) | 24 | [compare.py](qwen35-9b/compare.py) |
| [Qwen3.5 4B prompt and tool variants](qwen35/results.md) | 87 | [bench.py](bench.py) |
| [CLI versus generated Python](python/results.md) | 60 | [run.py](python/run.py) |
| [Model selection and finals](finals/FINAL.md) | 120 | [bench.py](bench.py), original ten cases |
| [Cold and warm requests](finals/FINAL.md#separate-command-latency-probe) | 12 | [bench-residency.py](bench-residency.py) |

Qweble-Sol led the smaller comparison with 21/24. On the 64 new prompts, stock Qwen led with 39/64 and had the shortest total time. To inspect the larger run offline, start in `you/experiments` and run the following.

```bash
python3 specialists/compare64.py specialists/probes64.jsonl
python3 specialists/compare64.py specialists/probes64.jsonl --case lookup_width
```

## Model presets

The [setup guide](../README.md#model-setup) uses the [current Modelfiles](modelfiles/). The [specialist preset script](specialists/presets.sh) applies the same 4B settings to three locally installed models. [Retired presets](modelfiles/retired/) include historical versions recovered from Git. The `-8k` suffix distinguishes earlier 8,192-token presets from later versions.

## History experiments

The [serialization benchmark](bench-history.mjs) compared compact JSON and muh-sexpr on one synthetic history. Both formats produced four exact answers with identical prompt token counts of 144, 142, 144 and 151. Only the summary was saved. The [Lua follow-up benchmark](bench-followups.mjs) prints timings and answers for five prompts. Its automatic check only looks for the function name.

With Ollama running, use these commands from `you/experiments`.

```bash
LLM_MODEL=you-qwen3.5:4b /opt/you/node/bin/node bench-history.mjs
/opt/you/node/bin/node bench-followups.mjs you-qwen3.5:4b
```

## Ten system and programming tasks

On a Ryzen 7 8845HS laptop with 16 GB of shared RAM, the best repeated result missed 11 of 30 requests. The current [runner](bench.py) lists the original ten cases and four additions when run as `python3 bench.py` without a model.

| Model | Thinking | Passed | Median | Timeouts |
|---|---|---:|---:|---:|
| Gemma 4 12B | Off | 19/30 | 7.1 s | 2 |
| Qwen3.5 4B | On | 17/30 | 17.6 s | 0 |
| Gemma 4 E4B | On | 13/30 | 15.0 s | 0 |
| Gemma 4 E4B | Off | 3/10 | 2.3 s | 0 |
| LFM2.5 8B-A1B | On | 3/10 | 9.9 s | 0 |
| Ministral 3 8B | Off | 2/10 | 3.4 s | 0 |

Passes required correct content and format. The [three finalists](finals/FINAL.md) ran each task three times. Qwen3.5 4B led on content alone at 23/30. The grep task always used command mode.

## Separate trials

- **[Generated Python](python/results.md)** raised Qwen3.5 9B from 3/10 to 5/10 and lowered Gemma 4 E4B from 5/10 to 3/10 on the same tasks.
- **Qwen3 4B and 8B** passed 1/4 and 2/4 early tasks respectively. The 4B model timed out three times.
- **Qwen3 4B Instruct** returned 119 instead of 87 on the sigil count. No comparable suite score was recorded.
- **Qwen3.5 4B** stayed at [6/14](qwen35/results.md) after prompt and tool changes, despite reducing tool attempts from 42 to 18.
- **Qwen3.5 9B** passed [1/6](qwen35-9b/results.md) through `you` with thinking either off or on. Thinking raised median latency from 4.3 to 82 seconds. With the same evidence and no tools or system prompt, it passed 1/6 off and 0/6 on.
