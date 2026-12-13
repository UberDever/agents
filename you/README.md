# you

Local terminal assistant for Debian 13 and Devuan 6 on x86-64.
[Benchmarks](benchmarks/README.md) found frequent errors even with relevant tool results. Review commands before running them.

```bash
you 'Explain this build error'
you --no-exec 'Find the build instructions in this project'
you --code 'Print a grep command with line numbers and filenames'
you --code python 'Count the files by extension'
YOU_THINK_SECONDS=60 you --think 'Review app.mjs for bugs'
```

By default, Python runs in Bubblewrap with read-only access to the current directory and your home, including hidden files and credentials. Use `--no-exec` to disable Python. Use `--code` to print Bash without tools or execution.

Gemma 4 12B uses 8,192 tokens. To override it for one request, use `LLM_MODEL=you-qwen3.5:9b you '...'` (16,384 tokens). Thinking is off unless you pass `--think`. Its optional time limit covers streamed reasoning across turns.

Type a correction and press Enter to interrupt generation and keep completed tool results. A blank line resumes the current answer. Run `you --help` for all options.

## Install

Run these commands from `you/`. Use Node 24.12 or later, npm, curl, zstd, Python 3, Bubblewrap and libseccomp2.
To store the installation on `/home`, first create the following symlink if `/opt/you` is absent and `/home` permits execution.

```sh
sudo install -d -m 755 /home/opt/you
sudo ln -sT /home/opt/you /opt/you
```

### Node

Skip the download if a suitable Node and npm are on your PATH.

```sh
archive=node-v24.14.0-linux-x64.tar.xz
curl -fLO "https://nodejs.org/dist/v24.14.0/$archive" &&
  sha256sum -c node.sha256 &&
  sudo install -d -m 755 /opt/you/node &&
  sudo tar -xf "$archive" -C /opt/you/node --strip-components=1 --no-same-owner &&
  rm -- "$archive"
```

### Ollama and dependencies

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

### Model and shell

Start Ollama in a separate terminal for the initial download. Normal prompts start it automatically.

```sh
PATH=/opt/you/node/bin:$PATH node app.mjs --tool ollama serve
```

In the first terminal, install the model.

```sh
node app.mjs --tool ollama pull gemma4:12b &&
  node app.mjs --tool ollama create you-gemma4:12b -f Modelfile.gemma4-12b
```

Add the following to `~/.bashrc`, adjusting the checkout and Node paths if needed.

```bash
you() { /opt/you/node/bin/node ~/dev/agents/you/app.mjs "$@"; }
source ~/dev/agents/you/context.bash
```

For semantic search, run `you --tool gmax add` from the project root. The first index downloads embeddings. Check it with `you --tool gmax status --current`. If watching fails with `EMFILE`, check the per-user inotify limit with `sysctl fs.inotify.max_user_instances`.

## Explicit context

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
