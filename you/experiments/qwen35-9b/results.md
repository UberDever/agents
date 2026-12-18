# Qwen3.5 9B on six local assistant tasks

Removing the system prompt and tools did not improve accuracy in this sample. The direct model missed the JSON conversion even with the complete muh-json specification. With thinking on, it timed out on five of six questions.

| Interface | Thinking | Strict passes | Timeouts | Median time | Total time |
|---|---|---:|---:|---:|---:|
| Direct | Off | 1/6 | 0 | 2.14 s | 14.10 s |
| you | Off | 1/6 | 1 | 4.30 s | 171.47 s |
| Direct | On | 0/6 | 5 | 150.02 s | 833.28 s |
| you | On | 1/6 | 2 | 81.99 s | 516.58 s |

## What failed

| Case | Direct off | you off | Direct on | you on |
|---|---|---|---|---|
| muh-json | Changed keys | Invalid scalar | Timeout | Timeout |
| SysVinit | defaults | Wrong script argument and defaults | defaults | defaults |
| C packages | Two extra names | Timeout | Timeout | Timeout |
| Four-letter names | Wrong set | Wrong set | Timeout | Right set, wrong order |
| grep | Pass | Pass | Timeout | Pass |
| Sigil count | 63 | 32 | Timeout | Correct 87, extra prose |

The exact muh-json encoding is `o(a :42 foo bar)`. The Go decoder read the direct answer as keys `:foo` and `:a`. It rejected the CLI answer even after removal of Markdown backticks.

The SysVinit check expected `service cron start` and `update-rc.d cron enable`. The prompt supplied the synopses and did not specify the existing runlevel links. The local update-rc.d(8) manual says that `defaults` installs missing links but leaves an existing configuration alone. It cannot reliably re-enable a disabled service. No suggested service commands ran.

The CLI with thinking used Python for the sigil question. Counting the right number and the right filename set as partial successes gives that configuration two additional useful answers. Only grep satisfied the full request.

## Method and limits

- One sample per configuration and case. A 150-second limit counted toward latency and failures. A timeout measures time to answer, not factual correctness. The runner resumed after an interruption during the CLI package question. Only its completed retry appears here.
- The [cases](cases.json) include supplied evidence and expected answers. Both interfaces received identical user messages. Direct requests used the local OpenAI-compatible endpoint without tools or a system message. The CLI ran with a temporary home, the usual tools and system prompt, and the same evidence in YOU_CONTEXT. This measures using supplied information. It does not measure finding the evidence independently.
- Requests ran sequentially, alternating which interface went first. Thinking ran first. Both modes used [the same sampling settings](../modelfiles/Modelfile.qwen3.5-9b) from [Qwen's general thinking preset](https://huggingface.co/Qwen/Qwen3.5-9B#best-practices) to keep sampling fixed. There was no fixed seed. The off runs provide an additional comparison with this preset.
- Ollama model `you-qwen3.5:9b` (aedc586821c2) used Q4_K_M weights, 16,384 context tokens and up to 8,192 generated tokens per request. Loading took about 9 seconds outside measured requests. Ollama reported 6.7 GB, 28% CPU and 72% GPU. Observed generation was around 10–11 tokens per second. The timing limit allowed roughly 1,500 generated tokens in practice.
- Results apply to this laptop, these settings and these cases. There was no head-to-head run with GPT-4 or 4B.

[Thinking outputs](answers.jsonl) · [Non-thinking outputs](answers-off.jsonl) · [Runner](compare.py)

Run `python3 compare.py` or `python3 compare.py --off` here to resume missing cases. For a fresh run, preserve the current files and use a new sibling directory containing copies of compare.py and cases.json.
