# Local 4B Linux and programming assistants

Compared on 18 December 2026 on a Ryzen 7 8845HS laptop with Radeon 780M graphics and 16 GB of shared RAM. Ollama 0.40.22 reported full GPU residency for all four models.

**Qweble-Sol had the best strict score, 21/24. Smeagle scored 20/24 and took 25% less total time.** The one-point difference is small. Smeagle used one tool call per lookup and had shorter worst-case waits. Both compiled the two Go programs, recalled the exact Python code in both histories and answered all six local lookups correctly.

Try either installed preset for a single request. The default stays on stock Qwen.

```bash
LLM_MODEL=you-bench-qweble:4b you 'How do I take a square root in Lua?'
LLM_MODEL=you-bench-smeagle:4b you 'Locate the installed tar manual with the docs tool'
```

## Round one

Each model received the same 12 requests. Each category contains three tasks. Times in seconds cover the CLI, including tools and retries. They exclude loading and Go compilation.

| Model | Total | Code | Linux | Tools | History | Median | Worst | Sum | Resident GB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Qweble-Sol | 11 | 3 | 2 | 3 | 3 | 1.24 | 13.87 | 38.94 | 3.19 |
| Smeagle | 10 | 3 | 2 | 3 | 2 | 1.54 | 6.85 | 30.73 | 3.19 |
| Qwen3.5 (default) | 10 | 2 | 3 | 3 | 2 | 1.18 | 13.55 | 39.20 | 3.36 |
| AH-Mechanic | 8 | 3 | 2 | 0 | 3 | 1.30 | 4.87 | 21.34 | 3.23 |

Qweble-Sol led. Smeagle won the tie with stock Qwen on total request time. Stock Qwen had a lower median. AH-Mechanic returned shell commands on all three live lookups and never called a tool. Its short times include those failures.

- Only stock Qwen identified the parent directory that denied traversal. All specialists named the child.
- Stock Qwen passed a Go function directly to `http.ListenAndServe`, causing a compiler error. AH-Mechanic compiled but registered no handler, so its server would return 404. The request only required a listener.
- Stock Qwen and Smeagle both knew `go doc` but omitted `fmt` when asked for the command for that package. Both lost the point.
- The configuration lookup took one grep for Smeagle. Qweble-Sol attempted four directory listings before grep, including two blocked duplicates. Stock Qwen made three invalid man calls and one directory listing before grep.

[Round one answers, tool records and timings](round1.jsonl)

## Round two

| Model | Total | Code | Linux | Tools | History | Median | Worst | Sum |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Qweble-Sol | 10 | 3 | 3 | 3 | 1 | 1.36 | 13.44 | 47.48 |
| Smeagle | 10 | 3 | 2 | 3 | 2 | 1.42 | 6.96 | 34.12 |

Both omitted `GOPATH` from `go env GOPATH`. Smeagle diagnosed inode exhaustion when the filesystem had run out of blocks. Qweble-Sol gave the correct Lua function with parentheses, `string.upper()`, losing the point for the name-only request. Both models gave the same directory answer in both rounds, despite the permissions changing.

[Round two answers, tool records and timings](round2.jsonl)

## Across both rounds

| Model | Passes | Median s | Worst s | Total s | Successful tool calls / attempts |
|---|---:|---:|---:|---:|---:|
| Qweble-Sol | 21/24 | 1.30 | 13.87 | 86.42 | 11/15 |
| Smeagle | 20/24 | 1.54 | 6.96 | 64.85 | 6/6 |

Qweble-Sol made nine extra calls across the two rounds. It attempted eight directory listings across two config lookups, four of which the CLI blocked as duplicates. It also used Python to print a Go program before returning it. The CLI offered tools for that prompt because the requested route `/health` looks like a path. Smeagle made no extra calls. All six bubble sorts passed manual review of loop bounds, ordering and swaps.

Across 72 requests there were no timeouts, final-answer retries or fabricated local results presented as observations. AH-Mechanic gave commands instead of observations. All four models reproduced the original Python snippet exactly. These prompts are shorter and more constrained than the earlier benchmark. Scores from the two suites are not directly comparable.

## Method

The CLI ran sequentially, one model at a time, with Q4_K_M weights, 8,192 tokens, temperature zero, thinking off and a 45-second per-request timeout. Each run used a fresh temporary home, project and synthetic history. Tools used the normal CLI routing. Linux diagnoses used fixed command output with tools disabled. The config file, grep and installed documentation tasks required evidence from successful tool calls. Before scoring, a separate `which bash` lookup succeeded on all models except AH-Mechanic, which printed the command.

Each model saw one prompt per task per round. The second round used variants chosen before testing. These are small, related samples. Exact answers allow Markdown code wrappers. Go builds offline with CGO disabled. The Python check uses the syntax tree to identify nested loops, a comparison and writes to adjacent elements. Review the swap and loop bounds manually. Generated programs and shell commands are never run by the grader. The CLI's sandboxed Python tool remains available during inspection.

Resident GB is the Ollama allocation from `/api/ps` after preloading. The default model was already in memory. The recorded preload times include warm loads and should not be compared as cold starts. All models kept their native chat formatting. The three specialist tags reuse the installed GGUF files with the same model parameters as the default preset, omitting vendor system messages. The comparison measures each model inside `you`, which provides read-only tools and no general shell.

## Repeat the comparison

Run from `you/experiments/specialists` with the local Ollama server running. Install the stock `you-qwen3.5:4b` preset from the [setup guide](../../README.md) and pull the three source tags shown below. The setup script creates additional local aliases sharing the installed weights and leaves existing aliases alone. The tests need Go, man pages for tar and sed, and ripgrep. Each output file must be new.

```bash
you --tool ollama pull ukuwzi/qweble-sol:latest
you --tool ollama pull hf.co/Hob-forge/smeagle-4b:Q4_K_M
you --tool ollama pull hf.co/ahtx/AH-Mechanic-1-4B:Q4_K_M
bash presets.sh
python3 run.py 1 new-round1.jsonl
python3 run.py 2 new-round2.jsonl you-bench-smeagle:4b you-bench-qweble:4b
```

The last command repeats the recorded finalists. For a fresh selection, rank by passes and break ties using the sum of request times. Each JSON line records one request, including the answer, tool evidence and timing. Preload and memory fields are repeated for each model within a round.
