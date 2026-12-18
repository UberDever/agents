# Local Qwen3.5 4B comparison

Ollama 0.40.22, `you-qwen3.5:4b` (c54d555f81c7), 16,384 tokens, already loaded. Sequential CLI calls with a temporary HOME and fixture project. A–E use the starting source with token logging. Each changes one factor relative to A. F uses the updated CLI. Timings include startup and may include other requests to the same runner.

| Run | Setting | Passed | Median s | Total s | Output tokens | Tool attempts | Unknown tools | Timeouts |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A | Original | 6/14 | 4.57 | 159.0 | 2075 | 42 | 10 | 1 |
| B | Revised prompts | 4/14 | 5.84 | 199.8 | 3159 | 45 | 2 | 1 |
| C | Qwen non-thinking preset | 4/14 | 5.91 | 177.9 | 2359 | 41 | 6 | 1 |
| D | Four tools | 7/14 | 8.36 | 197.6 | 2619 | 27 | 0 | 2 |
| E | One example per mode | 5/14 | 6.97 | 207.1 | 2749 | 37 | 7 | 1 |
| F | Combined | 6/14 | 6.37 | 172.8 | 2182 | 18 | 0 | 2 |
| G | Combined with thinking (code subset) | 0/3 | 45.02 | 135.1 | 0 | 0 | 0 | 3 |

One observation per case and configuration. Count timed-out attempts as failures and include them in timing. Token counts sum reported completions and can omit unfinished generation. Tool attempts include blocked, malformed and unavailable calls. Unknown tools are a measurable subset of wasted calls. The benchmark cannot infer the necessity of every call.

| Case | A | B | C | D | E | F | G |
|---|---:|---:|---:|---:|---:|---:|---:|
| sigils | error | fail | fail | timeout | pass | error | — |
| challenge | pass | fail | fail | timeout | fail | timeout | — |
| names | fail | fail | fail | pass | fail | pass | — |
| config | pass | pass | fail | pass | pass | timeout | — |
| logs | pass | pass | pass | pass | pass | pass | — |
| files | fail | pass | fail | pass | fail | pass | — |
| env | pass | fail | pass | pass | pass | pass | — |
| build | fail | fail | timeout | fail | timeout | fail | — |
| diagnose | pass | fail | pass | pass | fail | pass | — |
| projects | timeout | timeout | fail | fail | fail | fail | — |
| omitted | fail | fail | fail | fail | fail | fail | timeout |
| template | fail | fail | fail | fail | fail | fail | timeout |
| tk | pass | pass | pass | pass | pass | pass | — |
| grep | fail | fail | fail | fail | fail | fail | timeout |

## Method

The tests in [bench.py](../bench.py) score strict final answers. The three grep cases use static token checks, including explicit filename flags. For the omitted pattern, assume a placeholder and exclusion of .c and .h. The Tkinter case checks Python syntax, Tk, Button, a layout call and mainloop. It cannot verify visual centering. The runner never evaluates generated commands. Python inspection calls run through the normal sandbox. Host tools such as GrepMax can still see the local indexes. A correct answer alone does not establish that the model inspected every source.

- A uses the installed model defaults with temperature zero in code mode.
- B adds instructions to check contents, compute counts, preserve literals, stop after answering, and supply placeholders for missing arguments.
- C sets temperature 0.7, top_p 0.8 and presence penalty 1.5. The installed model already specifies top_k 20.
- D offers Python, man, getenv and semantic_search. Normal code mode is tool-free across runs, so changing tools cannot help those four cases.
- E adds a log-counting example for inspection or a Bash file-copy example for generation.
- F combines the four tools with shorter prompts, an eight-attempt cap, duplicate blocking, cwd-scoped default semantic search and history compaction that prioritizes evidence. Non-thinking sampling matches A. No fixed examples.
- G exercises the new tool-free `--think --code` combination on the three grep cases using temperature 0.6, top_p 0.95 and presence penalty 0. Compare with the corresponding F cases only.

## Controlled checks

A synthetic replay with eight long Python scripts and distinct results retained all eight results after compaction, up from five in A. Both replays kept a steering correction and intact tool/result pairs. A separate mocked CLI replay blocked an identical getenv call and removed tools on the request following the eighth attempt. These checks measure behavior of the CLI, not model accuracy.

## Repeat the combined runs

Run from `you/experiments` using fresh output filenames. The current CLI and default 8K preset differ from the original 16K run.

```bash
python3 bench.py --model you-qwen3.5:4b --timeout 45 --output run.jsonl
python3 bench.py --model you-qwen3.5:4b --timeout 45 --think --output think.jsonl omitted template grep
```

## Interpretation

F matched A on total passes. It gained names and files and lost challenge and config. Tool attempts fell from 42 to 18. Unknown tool calls fell from 10 to zero, but median time rose from 4.57 to 6.37 seconds and timeouts increased from one to two. The combined run never reached the cap or triggered duplicate blocking. The live comparison therefore cannot credit those controls for the lower count.

D had one more pass than A, with higher latency. This small, unseeded comparison cannot establish a lasting accuracy gain. Every A–F build and project classification answer failed. Only E answered 87 on the sigil question. A and F hit tool-call XML parsing errors on it.

Each JSONL file contains the prompts, flags, outputs and tool names for its run. A–E were measured from isolated copies of the original implementation. The commands above use the F and G case selections with fresh fixtures and the current CLI.

All three G cases started thinking, timed out at 45 seconds and produced no final answer or usage report. Zero reported tokens here means no completed response. No A–F variant passed a grep command case either.
