# Dory 2.0 4B BF16 on CPU

On 25 December 2026 Dory passed 25/64 probes with two loops. Keep Qwen as the local default. Even excluding lookups, Dory passed 23/48 compared with 29/48 for [archived Qwen](../specialists/probes64.md). The runs used different backends, hardware paths and CLI revisions, so the scores compare practical configurations. They do not isolate model quality.

| Configuration | Linux | Code | History | Lookup | Median | Total |
|---|---:|---:|---:|---:|---:|---:|
| Dory BF16 CPU | 8/16 | 6/16 | 9/16 | 2/16 | 6.38 s | 1062.52 s |
| Stock Qwen3.5 Q4_K_M GPU | 9/16 | 6/16 | 14/16 | 10/16 | 1.80 s | 209.75 s |

All 12 Dory timeouts were lookups. The 45-second deadline includes processing tool schemas and results. Some requests were still processing input at cancellation. The grader requires tool evidence where specified. For example, Dory returned the right path on lookup_binary but skipped which. To audit [the saved answers](probes64.jsonl), run `python3 ../specialists/compare64.py probes64.jsonl` from this directory.

## Throughput

Mean of two [uncached trials](speed.jsonl) per setting on llama-server /completion. Each prompt repeated a single word (test or word) 256 times, giving 257 input tokens. Each trial generated 128 tokens with EOS ignored and temperature zero. Model loading is excluded.

| Loops | Input tokens/s | Output tokens/s |
|---:|---:|---:|
| 1 | 37.92 | 7.76 |
| 2 | 27.78 | 5.33 |
| 3 | 20.15 | 4.21 |
| 4 | 15.41 | 3.30 |

Used [NVIDIA BF16 GGUF](https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF) with [llama.cpp revision c7a2009](https://github.com/shan18/llama.cpp/tree/c7a2009584dce855eb7dece379010e89f1ceb521), CPU only, eight generation and batch threads, 8192 context, one slot, per-loop KV, context shift and reasoning off. For quality, a temporary copy of app.mjs pointed the stock 4B preset at the local server with alias dory and omitted reasoning_effort. The existing run.measure and probes64 cases ran sequentially once. Other loop counts were timed only.
