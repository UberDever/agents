# `you` experiment results

**Failed as a reliable local system assistant.** On a Ryzen 7 8845HS laptop with 16 GB of shared RAM, the best repeated result still missed 11 of 30 requests.

## Ten system and programming tasks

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
