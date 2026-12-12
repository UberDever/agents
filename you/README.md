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

Regular prompts and `--command` use `you-qwen3:8b` with thinking off. Use `--think` to enable thinking on 8B. Use `--short` or `--short --command` for `you-qwen3:4b-instruct`. Set `LLM_MODEL` to override model selection.

`--think` allows about 12 seconds of streamed reasoning across all turns. Once the budget runs out, the session continues with thinking off. Model loading, tool calls and final output take additional time.

```bash
model=qwen3:8b
/opt/you/node/bin/node app.mjs --tool ollama pull "$model" &&
  /opt/you/node/bin/node app.mjs --tool ollama create "you-$model" -f "Modelfile.${model/:/-}" &&
  LLM_MODEL="you-$model" /opt/you/node/bin/node app.mjs '2+2='
```

Repeat the installation with `model=qwen3:4b-instruct` for `--short`. You can also install `qwen3.5:9b` and select it with `LLM_MODEL=you-qwen3.5:9b`.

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
