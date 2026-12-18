# Does generating Python help?

On the original ten tasks, Qwen3.5 9B gained two passes and Gemma 4 E4B lost two. Both approaches passed 8 of 20 requests overall.

| Model | Current CLI | Python | Revised Python prompt |
|---|---:|---:|---:|
| Qwen3.5 9B | 3/10 · 13.9 s | 5/10 · 5.9 s | 3/10 · 9.9 s |
| Gemma 4 E4B | 5/10 · 6.1 s | 3/10 · 7.1 s | 4/10 · 9.1 s |

Times are medians across all attempts, including fast failures. Each cell represents one run per task. The first Python case included model loading.

Qwen's Python scripts solved the filename filter, active port, log lines, recursive file search and environment lookup. Gemma solved the last three. All 15 passing scripts across both prompts also passed when replayed with changed inputs.

Neither model solved the sigil count through Python. Gemma read the Go file and printed a guessed 7. Qwen returned a bare 0. Both models sometimes emitted the requested answer instead of a program.

## Method

The [runner](run.py) used the original ten prompts, fixtures and strict checks from [bench.py](../bench.py), with thinking off and a 240-second limit. Each model ran separately. The order of CLI and Python alternated across tasks.

- CLI used regular chat and plain `--code` for grep.
- Python used `--code python` on all ten tasks. The [benchmark](execute.mjs) extracted the quoted heredoc and ran only the Python body in Bubblewrap. It scored stdout directly. The benchmark never ran a generated shell command.
- The second prompt explicitly applied output requirements to the program's stdout. It helped Gemma but hurt Qwen. The CLI keeps the first prompt and rejects bare Python answers before printing. That validation was added after the initial pass. Both passes used the same answer checks.

Raw results for [Qwen](9b.jsonl), [Gemma](e4b.jsonl), [revised Qwen](9b-revised.jsonl) and [revised Gemma](e4b-revised.jsonl) include generated scripts. To repeat, run from `you/experiments` and use a fresh output filename.

```bash
env -i PATH=/usr/bin:/bin LANG=C.UTF-8 python3 -B python/run.py you-qwen3.5:9b /tmp/you-python-9b.jsonl
```
