# Local assistant finals

Three passes of ten cases per model, including the qualifying pass. Each rerun block ran sequentially. The two small models emitted thinking on all 27 eligible requests each. The grep case used command mode on every model. Timeouts count as failures and contribute to latency. Timings include any model loading.

| Model | Strict per pass | Strict | Content | Median | Total | Timeouts |
|---|---|---|---|---|---|---|
| Gemma 12B | 7, 6, 6 | 19/30 | 21/30 | 7.10s | 934.5s | 2 |
| Qwen3.5 4B thinking | 7, 6, 4 | 17/30 | 23/30 | 17.64s | 794.0s | 0 |
| Gemma E4B thinking | 4, 5, 4 | 13/30 | 21/30 | 14.99s | 600.9s | 0 |

## Cases passed out of three

| Strict | Gemma 12B | Qwen | E4B |
|---|---|---|---|
| Sigils | 0 | 0 | 3 |
| Challenge | 0 | 3 | 1 |
| Names | 0 | 2 | 0 |
| Config | 3 | 1 | 0 |
| Logs | 1 | 3 | 0 |
| Files | 3 | 3 | 0 |
| Environment | 3 | 2 | 3 |
| Build | 3 | 3 | 0 |
| Diagnose | 3 | 0 | 3 |
| Grep | 3 | 0 | 3 |

Manual content scoring also credits correct values within prose, matching lines that include both line numbers, and an equivalent trailing slash in cd. Added credits were two logs for 12B, three diagnoses, two configs and one environment for Qwen, and three configs, two logs and three builds for E4B.

## Separate command latency probe

One cold model switch and three immediate repeats of the same grep request. Ollama residency checked before and after each request. The OS cache was left intact. Warm figures can benefit from prompt caching. These requests are excluded from the scores above.

| Model | Cold | Warm median | Correct |
|---|---|---|---|
| Gemma 12B | 16.603s | 2.299s | 4/4 |
| Qwen | 7.432s | 1.034s | 0/4 |
| E4B | 10.602s | 1.356s | 4/4 |
