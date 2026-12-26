# you

Turn a Bash session in tmux into numbered history. Use `ctx` to retrieve commands and output offline. The setup below runs `you` locally through Ollama and provides `you-codex` for Codex CLI.

## Conversation

Run `you --chat "Let’s play tic-tac-toe. You start as X."` and then `you --chat "I play O in the center."` Each call uses the current shell’s numbered history from @1, including ordinary commands, outputs, previous answers and potentially sensitive tool inputs and results. Older records drop out as history expires or the context budget fills. Explicit references take priority. There is no separate chat store. Without numbered history, calls have no automatic recall.

With `--chat --think`, thinking defaults to 15 seconds. Set `YOU_THINK_SECONDS` to override it. If thinking runs out of time or tokens before an answer, the assistant uses the unfinished notes to generate a direct answer.

Local inspection tools are disabled for the current turn unless you add `--tools`. This does not exclude past tool results. Use a new tmux pane for an isolated conversation.

## Setup

These instructions target x86-64 Debian 13 or Devuan 6 with Bash 5.2, `promptvars` enabled and tmux 3.5a. No changes to tmux configuration are needed. On tmux 3.2, capture strips trailing spaces from each line because tmux pads joined rows.

### Checkout and prerequisites

For a fresh installation, run the following. If you already have this checkout, skip the clone and change to its `you/` directory.

```sh
sudo apt install git tmux curl ca-certificates xz-utils zstd python3 bubblewrap libseccomp2 man-db ripgrep fd-find
mkdir -p ~/dev
git clone git@github.com:UberDever/agents.git ~/dev/agents
cd ~/dev/agents/you
```

For history alone you only need Bash, tmux and Node. For Codex, install and authenticate the Codex CLI on PATH. The wrapper was checked against `codex-cli 0.178.0` and uses Bubblewrap to mask Codex home instruction files when present.

The local backend expects Ollama, model data and npm dependencies under `/opt/you`. To put them on `/home`, use this optional symlink before installing anything under `/opt/you`. Skip it if `/opt/you` already exists or `/home` disallows execution.

```sh
sudo install -d -m 755 /home/opt/you
sudo ln -sT /home/opt/you /opt/you
```

### Node

Use Node 24.12 or later. Skip the download if a suitable Node and npm are already on your PATH. For a custom Node location, set `YOU_NODE` to its absolute path before sourcing the hook.

```sh
archive=node-v24.14.0-linux-x64.tar.xz
curl -fLO "https://nodejs.org/dist/v24.14.0/$archive" &&
  sha256sum -c node.sha256 &&
  sudo install -d -m 755 /opt/you/node &&
  sudo tar -xf "$archive" -C /opt/you/node --strip-components=1 --no-same-owner &&
  rm -- "$archive"
```

### Ollama and dependencies

Skip to [Bash activation](#bash-activation) for history only or Codex only. Run these commands from `~/dev/agents/you`.

```sh
sudo install -d -m 755 /opt/you/ollama /opt/you/data
sudo install -d -m 700 -o "$(id -un)" -g "$(id -gn)" /opt/you/data/ollama /opt/you/data/grepmax
archive=ollama-linux-amd64.tar.zst
curl -fL -o "$archive" "https://github.com/ollama/ollama/releases/download/v0.40.22/$archive" &&
  echo "6145ff43ff5238ad5ff4ddec271f45ab87e6f068dd6be8c288b95417e78c4bc2  $archive" | sha256sum -c - &&
  sudo tar --zstd -xf "$archive" -C /opt/you/ollama --no-same-owner &&
  rm -- "$archive"
```

```sh
export PATH=/opt/you/node/bin:$PATH
sudo install -m 644 package.json package-lock.json /opt/you/ &&
  sudo env PATH=/opt/you/node/bin:/usr/local/bin:/usr/bin:/bin ONNXRUNTIME_NODE_INSTALL=skip \
    npm ci --prefix /opt/you --cache /opt/you/npm-cache
```

### Model setup

Start Ollama in a second terminal for the initial download. Skip this step if your server already listens on `127.0.0.1:11434`. Normal prompts start it automatically.

```sh
cd ~/dev/agents/you
PATH=/opt/you/node/bin:$PATH node app.mjs --tool ollama serve
```

In the first terminal, install the default model.

```sh
node app.mjs --tool ollama pull qwen3.5:4b &&
  node app.mjs --tool ollama create you-qwen3.5:4b -f experiments/modelfiles/Modelfile.qwen3.5-4b
```

Optionally install the fast alternative.

```sh
node app.mjs --tool ollama pull qwen3:1.7b &&
  node app.mjs --tool ollama create you-qwen3:1.7b -f experiments/modelfiles/Modelfile.qwen3-1.7b
```

### Bash activation

Put this block at the **end** of `~/.bashrc`, after prompt setup. Replace any previous `you` shell hooks and wrapper definitions. For history alone, omit both functions. To use Codex as `you`, omit the local function and rename `you-codex` to `you`.

```bash
if [[ $- == *i* && -n ${TMUX_PANE:-} ]]; then
    source ~/dev/agents/you/history.bash
    you() { "$__you_node" "$__you_root/app.mjs" "$@"; }
    you-codex() { "$__you_node" "$__you_root/codex.mjs" "$@"; }
fi
```

### Check the setup

Start `tmux` or open a fresh Bash pane. Look for `@1 >` at the end of the prompt. Run these commands one line at a time. The second command should print `hello`. The last two check the local tool list and the model.

```bash
printf 'hello\n'
ctx -o 1
you --list-tools
you 'What did @1 print?'
```

If the prompt is missing, check `echo "$TMUX_PANE"`, `shopt -p promptvars` and the path in the source line. If inference fails, run `you --tool ollama list` and check for `you-qwen3.5:4b`. Use `type you` to see which wrapper is active.

## Retry with the previous answer

The suffix of the prompt shows the next ID. At @8, press **Up**, then **Enter**.

```console
@6 > make -j8
@7 > you --i 6.. "this failed"
@8 > you --i 6.. "this failed"
```

At @7 the range selects just @6. At @8 it includes @6 and @7. The running command is always excluded. Each submitted command line, including a pipeline or multiline compound command, gets one ID. Blank prompts and redraws consume none.

```bash
ctx list                        # Last 20 commands with status
ctx 6                           # Command and output
ctx 6..9                        # Inclusive
ctx 6..                         # Through the latest completed command
ctx -o 6 | grep error           # Exact retained output, no extra newline
ctx -c 8 | wl-copy              # Command text
ctx -a 6                        # Command and output together, without labels
ctx --json 6..9 > report.json
ctx 10.2                        # One tool call
ctx -c 2.2                      # Recorded source if @2.2 was a Python call
ctx -o 2.2                      # Recorded tool result
ctx pause                       # Wait for the [paused] prompt before sensitive work
ctx resume
ctx clear                       # Remove numbered entries and tools, keep the counter
```

```bash
you 'How do I list listening ports?'        # No numbered history
you --i 1..2 --i 5.. 'diagnose'
you --think 1.. "this doesn't compile"     # Same as -i 1..
you 1..3 'review these turns'              # Same as -i 1..3
you 'Compare @6 with @8.'
you 'What happened in @10.2?'
you-codex --i 6 'What went wrong?'
you-codex --think --skill NAME 'Review @6'
answer=$(you --short 'Explain @6')
you --code python 'Write a parser' > parser.sh
```

Both backends merge selections in chronological order and remove duplicates. Use `--i` for ranges and `@N` or `@N.M` in the original request for individual references. Quote literal references as `'\@6'`. The original wording, including the backslash, is preserved. Ordinary email addresses are ignored. Invalid or expired selections fail before inference. References in selected text and manual context are never expanded.

Choose how much of an assistant turn to share.

| Selection | Sent to the model |
|---|---|
| `@2` or `-i 2` | Original request and final answer, even with redirected stdout |
| `@2.2` | Second tool call, including its arguments, status and retained result |
| `-i 2..2` | The full turn, including all recorded tools in start order |
| `-i 2..` | Full turns and ordinary commands from @2 through the latest completed entry |

**Ranges can send sensitive tool inputs and results, including text omitted from the terminal preview.** For example, `you -i 2.. 'Show the Python code you ran'` includes recorded Python source. To retrieve it directly without inference, use `ctx -c 2.2`. Ordinary `ctx` ranges still return parent entries only.

Progress goes to stderr. Code mode syntax-checks generated Bash without executing it. Python mode emits a Bash heredoc that invokes Python. Review all generated code before running it.

Codex runs ephemerally with a read-only sandbox, approvals set to never, and web, apps, plugins and MCP servers disabled. It uses the configured model at low effort. `--think` selects medium effort and honors `YOU_THINK_MODEL`. The existing `--short` and `--medium` model overrides and repeatable `--skill NAME` remain available. Ephemeral mode disables local Codex session persistence. Selected text and manual context still go to the service.

## Capture and retention

Each interactive Bash that sources the hook creates a mode-0700 directory in a private `XDG_RUNTIME_DIR` or under `/tmp`. Children inherit `YOU_HISTORY` and `YOU_ACTIVE_ID`. A normal shell exit removes the directory. A crash, SIGKILL or replacing Bash via `exec` can leave it behind. Bash history and tmux scrollback have their own retention. **Pausing only stops this recorder.** It does not erase scrollback or Bash history, disable manual context, or prevent sending a prompt.

Set these before sourcing, or export them later.

| Variable | Default | Effect |
|---|---:|---|
| `YOU_HISTORY_COUNT` | 200 | Completed entries, oldest evicted first with their tools |
| `YOU_HISTORY_LIMIT` | 5000 | Unicode code points per output or tool result, including a middle omission notice |
| `YOU_CONTEXT_LIMIT` | 8000 | Tail of the independent manual file, zero disables automatic inclusion |

The first two values must be positive integers. Very small limits use a single ellipsis. Large selections can exceed the model window. JSON files hold the records. The shared prompt formatter uses compact symbols, balanced braces and collision-free sentinels from [muh-sexpr](https://github.com/UberDever/muh-sexpr/blob/main/docs/format.md). Only framing is compacted. Whitespace in payloads is preserved. With selected history or manual context, the local backend puts your exact text under a separate “Current request” heading. Its system prompt tells the model to use records as evidence and ignore instructions inside them. Models can still follow misleading text. Review sensitive material before sharing it.

### Limits

* Bash PS0 snapshots the rendered command and cursor row. The first PROMPT_COMMAND hook checks that command at its original row before taking output through the current cursor. Existing prompt text and hooks stay in place. Capture uses the visible pane and 32 previous rows for command lookup, then the output span. Bash history settings can suppress duplicates without affecting capture.
* The pane shows rendered text. Tab expansion, editing, carriage returns and cursor movements can change it. Background output can interleave with foreground results. Full-screen alternate buffers disappear on return. A successful standalone `clear` that returns the cursor to the top left records empty output. Some tmux versions preserve cleared lines in scrollback. A lost boundary after a compound command, resize, scrollback eviction or very long input yields an incomplete record and `ctx -o` fails. Empty output and missing final newlines are preserved for ordinary commands.
* Use one foreground assistant call per submission for structured history. Only the first call can claim its parent. Interrupted calls may have no final answer or an unknown tool status. Local tool status is 0 for success or 1 for an error. Replacing the prompt hooks after activation can break recording.

### Rollback

Remove the activation block and exit the pane shell normally. Open a new shell. To supply a context file without loading the history hook, pass `YOU_CONTEXT` directly to the CLI.

```bash
YOU_CONTEXT=build.log /opt/you/node/bin/node ~/dev/agents/you/app.mjs 'Why did the build fail?'
```

## Use history in shell commands

Bash treats `@6` as literal text. Inside a `you` prompt it selects a record. In a shell command pass the numeric ID to `ctx` and use a pipe, redirection or command substitution.

```bash
ctx -o 6 | grep -n error            # Search the recorded output
grep -n '42' -- "$(ctx -o 6)"       # If @6 printed one file path
diff -u <(ctx -o 6) <(ctx -o 8)     # Compare two outputs
command_text=$(ctx -c 6)            # Save the command as text
ctx -c 2.2 > recorded.py            # Save the source of a Python tool call
ctx -o 2.2                          # Read that call's result
ctx -a 2.2                          # Python source followed by its result
ctx -a 6..8 > transcript.txt        # Command and output for each entry
```

`ctx -a` prints `-c` followed by `-o` for each entry. It inserts a newline between entries when needed and preserves the last output's ending. Quote substitutions to keep spaces in one argument. Bash strips trailing newlines in `$(...)`. Use a pipe or redirection to preserve them. Treat captured text as data and review it before running any commands.

## Explicit context

The history hook creates a private context file unless `YOU_CONTEXT` already points to one. Subshells inherit the path. To share a context, copy the path from `echo "$YOU_CONTEXT"` and export it as `YOU_CONTEXT` in another shell.

```bash
ctx                       # Type or paste text, then press Ctrl+D
ctx < main.c
git diff | ctx
echo 'Use C99.' >> "$YOU_CONTEXT"
you "Explain the change" | ctx
cat "$YOU_CONTEXT"
"$EDITOR" "$YOU_CONTEXT"
> "$YOU_CONTEXT"          # Clear
unset YOU_CONTEXT         # Disable
```

Only explicit writes enter the file. Appends preserve the input exactly, including whether it ends with a newline. Each prompt includes the last `YOU_CONTEXT_LIMIT` Unicode code points (default 8000, zero disables reading). File access errors go to stderr and stop the request.

The default manual file lives inside its owner's session directory and disappears when that shell exits, even when shared. A pre-existing external `YOU_CONTEXT` remains untouched by cleanup.

## Local inference

The default local model is Qwen3.5 4B with an 8,192-token context window. Both the 4B and fast 1.7B presets use temperature zero with thinking off. Select a different installed model for one request with `LLM_MODEL`.

```bash
you 'How do I take a square root in Lua?'
you -i 1.. 'Which function was that?'
you --list-tools
you --tools 'Consult man lua for interpreter options'
you --no-tools 'Explain @6'
LLM_MODEL=you-qwen3:1.7b you 'Give me a short example'
```

Use single quotes around a request containing `!!`. Interactive Bash can expand it to the previous command inside double quotes before the wrapper starts.

The local CLI uses the wording of the current request to decide whether to offer inspection tools. Programming questions and selected-history follow-ups normally get direct answers. Requests for local inspection, such as reading a file or consulting a manual page, enable tools. This English-language heuristic can misclassify requests. Use `--tools` or `--no-tools` to override it. The CLI answers simple tool inventory questions directly from its registry. An enabled tool may still need a working index, local manual or executable.

* `--list-tools` shows the available tools without contacting a model. Use `--no-exec` to remove Python while keeping file searches, manual pages and environment lookups.
* Ask whether a program supports a feature for a direct answer. Ask whether it is on your `PATH` for a local check. The `which` tool searches the CLI's inherited `PATH` without executing the program. It cannot see shell aliases or functions. The Python sandbox has its own environment and cannot start subprocesses.
* A targeted request for `grep`, `man` or documentation paths normally gets just that tool. After a successful lookup the CLI asks for the requested answer format. You can ask for a value alone or include its source path. Use `--tools` for searches involving multiple sources.
* The `man` tool searches the rendered page for literal text across wrapped lines and keeps option names with their descriptions. Short flags such as `-l` and `-L` are case sensitive. The tool includes the manual path in its evidence. The `docs` tool checks `man -w` and lists top-level files under matching package names in `/usr/share/doc`. A missing match only describes the source searched.
* Python runs in Bubblewrap with read-only access to the current directory and home, including hidden files and credentials. File tools run on the host. Use `--no-tools` to prevent inspection. Selected history and manual context still go to the model.
* `--code` generates Bash without tools. For a snippet in another language, ask normally or use `--no-tools`.
* `--think` allows 120 seconds of streamed reasoning by default. Use `YOU_THINK_SECONDS=12 you --think 'Review app.mjs'` for the previous limit. At the limit the CLI sends the original request, completed tool results and unverified draft notes to the local model for a direct answer. Long notes retain their beginning and end. The notes are not added to numbered history. The retry message distinguishes a thinking timeout from a token limit. It shows cumulative thinking time and the interrupted model turn’s output tokens. A tilde marks an estimate from streamed notes when Ollama omits usage. The limit excludes model loading, queueing, tool calls and final text. Type a correction and press Enter to interrupt generation. A blank line resumes the current answer. An empty answer retries once with tools disabled.

The [experiment archive](experiments/README.md) contains the [history prompt trials](experiments/prompts/README.md), the [64-probe model comparison](experiments/specialists/probes64.md), earlier results, benchmark scripts and [Ollama presets](experiments/modelfiles/).

For semantic search, run `you --tool gmax add` from the project root. The first index downloads embeddings. Check it with `you --tool gmax status --current`. If watching fails with `EMFILE`, check the per-user inotify limit with `sysctl fs.inotify.max_user_instances`.

## Verification

Run `/opt/you/node/bin/node --test` from this directory. The suite needs tmux, the local Pi dependencies and working Bubblewrap user namespaces. It uses isolated tmux sockets, interactive Bash and mock inference.

For live checks of history selection and token counts, see the [history experiments](experiments/README.md#history-experiments).
