# Source from ~/.bashrc for manual context alone, or source history.bash.
if [[ $- == *i* && -z ${YOU_CONTEXT:-} ]]; then
    YOU_CONTEXT=$(mktemp /tmp/you-context-XXXXXXXX) || return 1
    export YOU_CONTEXT
fi

__you_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
__you_node=${YOU_NODE:-/opt/you/node/bin/node}
[[ -x $__you_node ]] || __you_node=node

ctx() {
    if (( $# == 0 )); then
        cat >> "${YOU_CONTEXT:?Context not initialized}"
    else
        "$__you_node" "$__you_root/history.mjs" "$@"
    fi
}
