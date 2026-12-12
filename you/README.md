# Set up `you`

Run every command from the repository’s `you/` directory.
These commands target x86-64 Debian 13 (Trixie) and Devuan 6 (Excalibur).

## 0. Choose the installation directory (optional)

If you want to keep `/opt/you` on the `/home` partition, create a symlink before installation.
Ensure `/home` permits execution and `/opt/you` does not already exist.

```sh
sudo install -d -m 755 /home/opt/you
sudo ln -sT /home/opt/you /opt/you
df -h /opt/you # verify
```

## 1. Set up Node

```sh
(
  set -e
  export PATH=/usr/local/bin:/usr/bin:/bin
  if version=$(node -p 'process.versions.node' 2>/dev/null) &&
     dpkg --compare-versions "$version" ge 24.12.0 &&
     npm --version >/dev/null 2>&1; then
    echo "Using $(command -v node) (Node $version)"
  else
    archive=node-v24.14.0-linux-x64.tar.xz
    curl -fLO "https://nodejs.org/dist/v24.14.0/$archive"
    sha256sum -c node.sha256
    sudo install -d -m 755 /opt/you/node
    sudo tar -xf "$archive" -C /opt/you/node --strip-components=1 --no-same-owner
    rm -- "$archive"
    echo "Installed /opt/you/node/bin/node ($(/opt/you/node/bin/node --version))"
  fi
)
```

GitHub lists **v0.40.22** as the latest stable Ollama release. I verified the SHA-256 checksum against the official release. The new archive uses Zstandard compression and includes a separate `llama-server` runtime.

I preserved the CPU-only installation, directory layout, and server commands. I did not modify any files or run the installation.

## 2. Install Ollama and test it locally

### Create the directories

Make `/opt/you/data/ollama` owned by the current user to run Ollama without `sudo`,
while keeping `you` root-friendly for service management.

```sh
sudo install -d -m 755 /opt/you/ollama /opt/you/data
sudo install -d -m 700 -o "$(id -un)" -g "$(id -gn)" /opt/you/data/ollama
```

### Download and verify the CPU runtime

```sh
# command -v zstd >/dev/null || sudo apt-get install -y zstd # maybe would need this
archive=ollama-linux-amd64.tar.zst
curl -fL -o "$archive" "https://github.com/ollama/ollama/releases/download/v0.40.22/$archive" &&
  echo "6145ff43ff5238ad5ff4ddec271f45ab87e6f068dd6be8c288b95417e78c4bc2  $archive" | sha256sum -c - &&
  sudo tar --zstd -xf "$archive" -C /opt/you/ollama --no-same-owner &&
  rm -- "$archive"
```

### Start the server and call its API

```sh
HOME=/opt/you/data/ollama \
OLLAMA_HOST=127.0.0.1:11434 \
OLLAMA_KEEP_ALIVE=-1 \
OLLAMA_MAX_LOADED_MODELS=1 \
OLLAMA_NUM_PARALLEL=1 \
OLLAMA_NO_CLOUD=1 \
OLLAMA_IGPU_ENABLE=1 \
/opt/you/ollama/bin/ollama serve
```

Leave that terminal open. In a second terminal, call the server with an HTTP GET request:

```sh
curl -fsS http://127.0.0.1:11434/api/version # {"version":"0.40.22"}
```

## 3. Install GrepMax and test a search


These examples use the bundled Node from step 1. If step 1 selected a system Node, use its bin directory as the first entry in each `PATH` below. Replace `/opt/you/node/bin/npm` with the your system npm.

### Install the dependencies

```sh
/usr/bin/sudo /usr/bin/install -m 644 "$PWD/package.json" "$PWD/package-lock.json" /opt/you/ &&
  /usr/bin/sudo /usr/bin/env PATH=/opt/you/node/bin:/usr/local/bin:/usr/bin:/bin \
    ONNXRUNTIME_NODE_INSTALL=skip \
    /opt/you/node/bin/npm ci --prefix /opt/you --cache /opt/you/npm-cache &&
  /usr/bin/sudo /usr/bin/install -d -m 700 \
    -o "$(/usr/bin/id -un)" -g "$(/usr/bin/id -gn)" /opt/you/data/grepmax
```

### Index a project and search it

Note that the first index downloads embedding models and requires network access.

```sh
PATH=/opt/you/node/bin:/usr/local/bin:/usr/bin:/bin GMAX_HOME=/opt/you/data/grepmax \
  /opt/you/node_modules/.bin/gmax --version

PATH=/opt/you/node/bin:/usr/local/bin:/usr/bin:/bin GMAX_HOME=/opt/you/data/grepmax \
  /opt/you/node_modules/.bin/gmax add

PATH=/opt/you/node/bin:/usr/local/bin:/usr/bin:/bin GMAX_HOME=/opt/you/data/grepmax \
  /opt/you/node_modules/.bin/gmax status --current

PATH=/opt/you/node/bin:/usr/local/bin:/usr/bin:/bin GMAX_HOME=/opt/you/data/grepmax \
  /opt/you/node_modules/.bin/gmax "Where does the assistant register its tools?" --agent
```

> [!CAUTION]
> On Linux, GrepMax can finish indexing and then hang when it starts watching for file changes. Searches can report `Daemon search failed: timeout`.
> One confirmed cause is exhaustion of the inotify instances shared by processes under your user ID. In that case, even a fresh process gets `EMFILE` from `inotify_init1()`.
>
> Check the limit with `/usr/sbin/sysctl fs.inotify.max_user_instances`.
> `printf '%s\n' 'fs.inotify.max_user_instances = 256' |
/usr/bin/sudo /usr/bin/tee /etc/sysctl.d/99-you-grepmax.conf`
> to increase the limit.

## 4. Install a model

Regular prompts and `--command` use `you-ministral-3:8b` with thinking off. Use `--short` or `--short --command` for `you-qwen3:4b-instruct`. Set `LLM_MODEL` to override model selection. For native thinking, select a model that supports it, for example `LLM_MODEL=you-gemma4:12b you --think "your request"`.

`--think` has no default time limit. Set `YOU_THINK_SECONDS` to a positive number to cap streamed reasoning across turns. The app checks elapsed time as reasoning arrives. Model loading, tool calls and final output take additional time. Reaching the time or token limit stops the request without restarting it. The model's context and output limits still apply.

```bash
model=qwen3:8b
/opt/you/node/bin/node app.mjs --tool ollama pull "$model" &&
  /opt/you/node/bin/node app.mjs --tool ollama create "you-$model" -f "Modelfile.${model/:/-}" &&
  LLM_MODEL="you-$model" /opt/you/node/bin/node app.mjs '2+2='
```

Repeat the installation with `model=qwen3:4b-instruct` for `--short`. You can also install `qwen3.5:9b` and select it with `LLM_MODEL=you-qwen3.5:9b`.

## Select skills

Normal and thinking prompts use ASD-STE100, minimal implementation guidance, debugging guidance for failures, and verification for local claims. Caveman replaces ASD-STE100 when selected. Use `--no-skills` to skip defaults. Command mode skips defaults automatically.

For the 8K model window, each request includes up to 5,000 UTF-8 bytes of tool text, newest results first, with up to 3,000 bytes per result plus truncation notices. Direct output bypasses this limit. Pi reserves 4,096 tokens when estimating answer space. For local Ollama, `you` raises small output caps to 1,024 tokens (512 in command mode). This does not increase the 8K window. Long prompts, collected context and many tool turns can still exceed the window.

Tool status lines include the JSON arguments on stderr. These may contain sensitive search strings or paths. The model receives tool calls and results within the current invocation. An empty final response triggers one retry with thinking off and the original tools available. Build answers are buffered to check simple literal `cd` destinations before printing. An unverifiable directory uses the same retry. This check does not validate or run the rest of the command.

Use `you --skills` to list the instructions. Repeat `--skill NAME` to combine skills for one invocation.

```bash
you --skill caveman 'Explain the error'
you --think --skill asd-ste100 --skill verification-before-completion 'Find the documented build command in this project'
YOU_THINK_SECONDS=60 you --think --skill systematic-debugging 'Diagnose the failure'
```

These compact adaptations of `../agents/skills` fit the local context window. Choose `asd-ste100` for plain technical English or `caveman` for terse answers. Use `ponytail` for minimal solutions, `systematic-debugging` for diagnosis, and `verification-before-completion` for evidence checks. Raw tool output bypasses rewriting.

## Explicit context

Add this line to `~/.bashrc`:

```bash
source ~/dev/agents/you/context.bash
```

Each interactive Bash shell creates a private temporary file when it starts without an inherited context. Subshells inherit the path. To share a context, copy the path from `echo "$YOU_CONTEXT"` and export it as `YOU_CONTEXT` in another shell.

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

Temporary files follow the system's /tmp cleanup policy and can survive shell exit. Shells never delete a shared file on exit.

## Local system benchmark

Run from the repository root with Python 3 and the installed Node runtime.
Listing cases starts no inference. Supplying a model runs each selected case in
a separate `you` invocation against a disposable project and isolated context.

```bash
python3 bench.py
python3 bench.py --model you-gemma4:12b sigils challenge names grep
python3 bench.py --model you-gemma4:12b --repeat 3 --output gemma.jsonl
python3 bench.py --model you-ministral-3:8b --repeat 3 --output ministral.jsonl
python3 bench.py --model you-gemma4:12b --think --repeat 3 --output thinking.jsonl sigils challenge
```

The runner checks file discovery, log and configuration reading, exported
variables, build and grep commands, compiler diagnostics, byte counting and
resistance to misleading context. It compares stdout with strict expected
answers. Extra prose can fail an otherwise correct answer. Inspect failures
in the optional JSONL file, which must be a new path. Generated commands are
never executed. The temporary project is a fixture, not a filesystem sandbox.

Each row includes wall time (including model loading), tool names, retries,
exit status and answer. Compare the same cases in the same order. Keep the
first run separate when measuring warm latency. Run one model at a time.
The 240-second per-case timeout can be changed with `--timeout SECONDS`.
The runner clears `YOU_THINK_SECONDS` for consistency. The grep case always
uses `--command`, which forces temperature zero even during a thinking run.
Any failed case makes the runner exit with status 1.
