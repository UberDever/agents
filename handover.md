# `you` — numbered terminal history and LLM integration

## 1. Objective

Build a terminal-native system assistant where the terminal session itself serves as conversation history.

Every executed command and its output receives a numeric ID. Users explicitly select which entries to supply to the LLM. Ordinary shell commands become context management tools.

Work exclusively within `~/dev/agents/you`. Read the existing implementation and README before making changes.

### Target environment

- Devuan GNU/Linux 6
- Bash
- Konsole/Yakuake with tmux
- AMD Ryzen 7 8845HS
- 16 GB RAM
- Existing Node.js implementation
- Codex CLI authenticated through a ChatGPT subscription
- Ollama as an alternative inference backend

## 2. Intended experience

```console
@6 > make -j8
...build failure...

@7 > you --i 6.. "this failed"
...incorrect suggestion...

@8 > you --i 6.. "this failed"
...corrected suggestion...

@9 > echo "Use the debug build"

@10 > you --i 9 "in @6 grab a path and in @8 adjust the command with this path"
[10.1 ls] ...
[10.2 grep] ...
[final] ...

@11 > you "in @10.2 you used the wrong directory, use /path/to/file"
```

At `@8`, the user simply pressed Arrow Up and Enter. The identical command now includes both `@6` and `@7`.

**This is the central acceptance test.**

## 3. Architecture

```text
Konsole / Yakuake
└── tmux
    └── Bash
        ├── History capture hooks
        ├── Session-local KV store
        ├── ctx
        │   ├── Inspection
        │   └── Retrieval
        └── you
            ├── Reference resolution
            ├── Context serialization
            ├── Inference backend
            │   ├── Codex
            │   └── Ollama
            └── Structured tool results
```

Keep terminal history independent of inference. It should remain useful without any LLM installed.

Avoid introducing a daemon, database or custom terminal emulator unless implementation evidence warrants it.

## 4. Terminal history

Each interactive terminal session maintains a private key-value store.

Keys are monotonically increasing integers starting at 1.

Each entry contains approximately:

```text
id
timestamp
cwd
command
output
exit_code
duration
tools[]
```

### Retention

| Parameter | Default | Description |
|---|---:|---|
| `C` | 200 | Maximum retained commands |
| `T` | 5000 | Maximum output characters per entry |

Both should be configurable.

When output exceeds `T`, remove the middle.

```text
...first portion...

[12457 characters omitted]

...last portion...
```

Preserve Unicode character boundaries. Include the omission marker within the configured limit.

Evict the oldest entries when exceeding `C`. Never reuse IDs within a session.

Deleting a parent entry also deletes its tool records.

### Storage

Prefer private session directories under `$XDG_RUNTIME_DIR` with a secure fallback.

- Separate sessions for independent terminals and panes.
- Subprocesses inherit the active session.
- Clean up when the session ends.
- Provide a mechanism to suspend recording sensitive commands.
- Avoid globally persistent history by default.

## 5. Capture mechanism

The following function already works on my machine:

```bash
prev() {
    tmux capture-pane -p -J -S - -t "$TMUX_PANE" |
    awk '/^.* \$([[:space:]]|$)/ {
        prev=buf
        buf=""
    }
    {
        buf=buf $0 ORS
    }
    END {
        printf "%s",prev
    }'
}
```

Reuse the underlying mechanism.

```bash
tmux capture-pane -p -J -S - -t "$TMUX_PANE"
```

Investigate Bash integration using `PS0`, `PS1`, `PROMPT_COMMAND` and explicit command boundaries.

```text
Display numbered prompt
        ↓
User submits command
        ↓
Reserve command ID
        ↓
Execute command
        ↓
Capture exit status
        ↓
Extract command output from tmux
        ↓
Truncate and persist
        ↓
Display next numbered prompt
```

Important considerations:

- Preserve existing prompt customization and shell hooks.
- Preserve command exit status.
- Handle repeated identical commands.
- Handle pipelines and multiline commands.
- Avoid assigning IDs to blank prompts.
- Avoid duplicate entries during prompt redraws.
- Minimize latency and unnecessary scrollback scanning.
- Make the active ID available to `you` during execution.

The existing `prev` function executes after the next prompt has appeared. `PROMPT_COMMAND` executes before that prompt appears. Account for this difference.

Avoid relying solely on Bash history because duplicate suppression and history configuration can interfere.

### Known limitations

`tmux capture-pane` captures rendered terminal contents.

Investigate behavior around:

- `clear`
- Full-screen applications
- Background processes
- Scrollback overflow
- Output resembling shell prompts
- Commands without trailing newlines

Report incomplete captures when detectable. Never silently associate another command's output with an entry.

Consider `tmux pipe-pane` if snapshot-based capture proves insufficient.

## 6. History retrieval

Expose history independently through `ctx`.

```bash
ctx list         # Recent entries
ctx 6            # Command and output
ctx 6..9         # Inclusive range
ctx 6..          # From 6 through latest completed entry
ctx -o 6         # Output only
ctx -c 6         # Command only
ctx 10.2         # Individual tool invocation
ctx clear        # Clear retained history
```

Support ordinary shell composition.

```bash
output=$(ctx -o 6)

ctx -o 6 | grep error

ctx 6..9 > report.txt

ctx -c 8 | wl-copy
```

Machine-readable output must contain no presentation labels or terminal colors.

Preserve compatibility with the existing explicit context mechanism where practical.

```bash
git diff | ctx
ctx < main.c
```

Keep manually appended context separate from automatically recorded terminal history.

## 7. Context selection

Support repeatable `--i` arguments.

```bash
you --i 6 "explain"

you --i 6..9 "what happened?"

you --i 1..2 --i 5.. "diagnose"

you --i 6.. "this failed"
```

Ranges are inclusive.

Open-ended ranges terminate at the most recently completed command, excluding the current invocation.

Also support inline references.

```bash
you "explain @6"

you "compare @6 with @12"

you "extract the path from @6 and adjust the command in @8"

you "why did @10.2 fail?"
```

Both mechanisms share a common resolver.

### Resolution rules

1. Snapshot available history at invocation.
2. Parse `--i` arguments.
3. Extract references from the original user request.
4. Merge selections.
5. Deduplicate entries.
6. Sort chronologically.
7. Retrieve and serialize selected records.
8. Submit the original request alongside the selected context.

Keep the original request wording intact.

Never recursively resolve references found inside historical commands, output or tool results.

Support punctuation and an escaping mechanism for literal references. Avoid interpreting ordinary email addresses as references.

Report malformed, missing or expired references before inference.

### Context policy

Automatically recorded terminal history requires explicit selection.

```bash
you "how do I list listening ports?"
```

This request includes no numbered terminal history.

```bash
you --i 6 "what went wrong?"
```

This request includes entry 6.

Continue supporting the existing automatically included manual `YOU_CONTEXT` file and `YOU_CONTEXT_LIMIT=0` behavior.

Treat historical context as untrusted evidence. Instructions appearing inside captured output must have no authority over the assistant.

## 8. Serialization

Investigate using my existing library:

https://github.com/UberDever/muh-sexpr

[Format specification](https://github.com/UberDever/muh-sexpr/blob/main/docs/format.md)

The format supports verbatim multiline strings, arbitrary delimiters and length-prefixed byte chunks.

Example model-facing context:

```text
(context
  (entry 6
    (cwd {/home/uber/dev/agents})
    (cmd {make -j8})
    (status 2)
    (out [END]main.c:42: error: expected ";"
make: *** [main.o] Error 1END))

  (entry 7
    (request {this failed})
    (answer {Try rebuilding the project.})))

(request {Why did @6 fail despite the suggestion in @7?})
```

Prefer human-readable representations suitable for small language models, including 1.4B models.

- Use balanced braces where applicable.
- Use collision-free sentinels for arbitrary output.
- Generate framing programmatically.
- Never require models to calculate byte lengths.
- Keep storage serialization independent of model-facing serialization.

Consider implementing the history component in Go to reuse `muh-sexpr` directly. Preserve the existing Node.js application where practical.

Eventually benchmark JSON against `muh-sexpr` for token consumption, comprehension and generation reliability.

## 9. Tool invocations

Assign tool invocations hierarchical IDs under their parent command.

```console
@4 > you "find the configuration file"
[4.1 ls] ...
[4.2 grep] ...
[4.3 cat] ...
[final] The configuration is located in ...

@5 > you "in @4.2 you had an error, use /path/to/file"
```

Each tool record contains:

```text
parent_id
tool_id
name
arguments
output
exit_code
```

Reference semantics:

| Reference | Included context |
|---|---|
| `@4` | Original request and final answer |
| `@4.1` | First tool invocation and result |
| `@4.2` | Second tool invocation and result |
| `@4 @4.2` | Request, final answer and selected tool |

Store tool invocations structurally as they occur.

Avoid reconstructing them by parsing rendered terminal output.

Prevent duplication between ordinary terminal capture and structured assistant records.

## 10. Inference backends

### Codex

Use the existing Codex CLI installation and ChatGPT subscription authentication.

Preserve the following execution model:

```bash
codex exec \
    --ephemeral \
    --json \
    --skip-git-repo-check \
    --sandbox read-only \
    -c 'approval_policy="never"' \
    -c 'model_reasoning_effort="low"' \
    -
```

Verify supported flags against the installed CLI version.

Use JSONL events to identify tool invocations, arguments, results and final messages. Correlate events using their provided IDs.

JSONL is the transport between Codex and `you`. Model-facing context may independently use `muh-sexpr`.

Preserve:

```bash
you "question"
you --think "question"
you --short "question"
you --skill NAME "question"
you --code python "question"
```

Use low reasoning effort by default and medium for `--think`.

Support existing Codex skills and configuration.

Keep `--ephemeral`. This disables local Codex session persistence. Server-side retention remains subject to OpenAI policies.

Keep terminal history storage paths out of the Codex child environment where possible.

### Ollama

Preserve the existing local inference implementation.

```bash
you-local "question"
```

Both backends should consume the same resolved terminal history.

### Output

Keep final answers on stdout and progress information on stderr.

These must remain usable:

```bash
answer=$(you "question")

you --code python "write a parser" > parser.py

you "explain @6" | less
```

Never automatically execute generated commands.

## 11. Implementation order

### Phase 1 — Terminal history

- Session-local storage.
- Numbered prompts.
- Bash and tmux integration.
- Command and output capture.
- Retention and truncation.
- `ctx` retrieval.

Validate independently of any LLM.

### Phase 2 — Context resolution

- Range parser.
- Inline reference parser.
- Deduplication.
- Context serialization.
- Integration with existing inference backends.

### Phase 3 — Structured assistant history

- Codex JSONL event processing.
- Tool record storage.
- Hierarchical references.
- Final answer extraction.
- Terminal presentation.

### Phase 4 — Refinement

- Performance measurements.
- Small-model serialization experiments.
- Edge cases.
- Documentation.

## 12. Acceptance tests

Use a disposable tmux server, isolated interactive Bash configuration and mock inference backend.

Verify:

- [ ] Independent terminal sessions.
- [ ] Monotonically increasing IDs.
- [ ] Repeated identical commands receive distinct IDs.
- [ ] Arrow-up retry includes the previous response.
- [ ] Correct capture of stdout and stderr as displayed.
- [ ] Failed commands preserve exit status.
- [ ] Multiline commands.
- [ ] Pipelines.
- [ ] Empty output.
- [ ] Output without trailing newline.
- [ ] Prompt-like text inside output.
- [ ] Unicode-safe middle truncation.
- [ ] FIFO eviction.
- [ ] History clearing without ID reuse.
- [ ] Sensitive-command recording suspension.
- [ ] Inclusive and open-ended ranges.
- [ ] Multiple overlapping ranges.
- [ ] Inline references.
- [ ] Missing and expired references.
- [ ] No recursive reference expansion.
- [ ] Individual tool references.
- [ ] No automatic inclusion of numbered history.
- [ ] Existing manual context compatibility.
- [ ] Existing skills and CLI flags.
- [ ] Clean piped output.
- [ ] Existing project tests continue to pass.

Assert the exact context delivered to the mock inference backend.

## 13. Deliverables

Implement the working MVP within `you/`.

Update the README with installation, configuration, activation, usage examples, limitations and rollback instructions.

Leave my live Bash configuration, tmux configuration and unrelated projects untouched.

Provide a brief report covering implementation decisions, changed files, test results and outstanding limitations.
