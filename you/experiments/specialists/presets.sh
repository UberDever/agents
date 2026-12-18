#!/bin/bash
# Keep the original models intact. Reuse their local, text-only GGUF blobs
# without inheriting a vendor's extra system prompt or sampling parameters.
set -eu
cd "$(dirname "$0")/../.."
ollama_local() { /opt/you/node/bin/node app.mjs --tool ollama "$@"; }
dir=$(mktemp -d)
trap 'rm -f "$dir/Modelfile"; rmdir "$dir"' EXIT
preset() {
    local target="you-bench-$1:4b" blob
    if ollama_local show "$target" >/dev/null 2>&1; then
        echo "Keeping existing $target"
        return
    fi
    blob=$(ollama_local show "$2" --modelfile | sed -n 's/^FROM //p')
    test -f "$blob"
    {
        echo "FROM $blob"
        sed '/^FROM /d' experiments/modelfiles/Modelfile.qwen3.5-4b
    } > "$dir/Modelfile"
    ollama_local create "$target" -f "$dir/Modelfile"
}
preset mechanic hf.co/ahtx/AH-Mechanic-1-4B:Q4_K_M
preset smeagle hf.co/Hob-forge/smeagle-4b:Q4_K_M
preset qweble ukuwzi/qweble-sol:latest
