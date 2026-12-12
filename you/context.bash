# Source from ~/.bashrc.
if [[ $- == *i* && -z ${YOU_CONTEXT:-} ]]; then
    YOU_CONTEXT=$(mktemp /tmp/you-context-XXXXXXXX) || return 1
    export YOU_CONTEXT
fi

ctx() {
    cat >> "${YOU_CONTEXT:?Context not initialized}"
}
