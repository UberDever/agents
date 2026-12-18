# Opt in at the end of .bashrc. Each interactive shell owns its own store.
[[ $- == *i* && ${__you_owner:-} != "$BASHPID" ]] || return 0
if [[ -z ${TMUX_PANE:-} || -z ${TMUX:-} ]] || ! shopt -q promptvars; then
    echo 'you history needs tmux and Bash promptvars' >&2
    return 1
fi

__you_runtime=${XDG_RUNTIME_DIR:-}
if [[ $__you_runtime != /* || ! -d $__you_runtime || ! -O $__you_runtime ||
      $(stat -Lc %a -- "$__you_runtime") != 700 ]]; then
    __you_runtime=/tmp
fi
YOU_HISTORY=$(mktemp -d -- "$__you_runtime/you-XXXXXXXXXX") || return 1
__you_owner=$BASHPID
readonly __you_dir=$YOU_HISTORY
: > "$__you_dir/.session"
__you_tmux=$(tmux -V)
__you_prompt=@1
export YOU_HISTORY YOU_ACTIVE_ID=1
export YOU_HISTORY_COUNT=${YOU_HISTORY_COUNT:-200} YOU_HISTORY_LIMIT=${YOU_HISTORY_LIMIT:-5000}
if [[ -z ${YOU_CONTEXT:-} ]]; then
    export YOU_CONTEXT="$YOU_HISTORY/manual"
    : > "$YOU_CONTEXT"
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

__you_cleanup() {
    local status=$?
    if [[ $BASHPID == "$__you_owner" ]]; then
        command rm -rf -- "${__you_dir:?}"
    fi
    return "$status"
}
# trap -p produces a shell-quoted handler. Keep an existing EXIT handler.
__you_exit=$(trap -p EXIT)
if [[ -n $__you_exit ]]; then
    __you_exit=${__you_exit% EXIT}
    eval "__you_exit=${__you_exit#trap -- }"
fi
trap "__you_cleanup"$'\n'"$__you_exit" EXIT

# PS0 expands once per submitted command, in a command substitution. Capture
# only the command suffix, never write the preceding screen to the store.
__you_begin() {
    [[ ! -e $__you_dir/paused ]] || return 0
    local id=$YOU_ACTIVE_ID screen coords line input= marker="@$YOU_ACTIVE_ID > "
    local pending="$__you_dir/$id.pending"
    mkdir -m 700 -- "$pending" || return
    if [[ $__you_tmux == "tmux 3.2"* ]]; then
        # 3.2 ignores formats in capture-pane ranges and pads joined rows.
        coords=$(tmux display-message -p -t "$TMUX_PANE" '#{history_size} #{cursor_y} #{pane_width} #{cursor_x} #{alternate_on}')
        local history row rest
        read -r history row rest <<< "$coords"
        screen=$(tmux capture-pane -p -J -S -32 -E "$((row - 1))" -t "$TMUX_PANE" | sed 's/ *$//')
        screen="$coords 32"$'\n'$screen
    else
        screen=$(tmux display-message -p -t "$TMUX_PANE" '#{history_size} #{cursor_y} #{pane_width} #{cursor_x} #{alternate_on}' \; \
            capture-pane -p -J -S -32 -E '#{cursor_y}' -t "$TMUX_PANE") || screen=
    fi
    coords=${screen%%$'\n'*}
    while IFS= read -r line; do
        if [[ $line == *"$marker"* ]]; then
            input="$marker${line#*"$marker"}"
        elif [[ -n $input ]]; then
            input+=$'\n'"$line"
        fi
    done <<< "${screen#*$'\n'}"
    printf '%s\0' "$EPOCHREALTIME" "$PWD" "$coords" "$input" > "$pending/start"
}

__you_finish() {
    local status=$? end=$EPOCHREALTIME
    if [[ -d $__you_dir/$YOU_ACTIVE_ID.pending ]]; then
        "$__you_node" "$__you_root/history.mjs" --finish "$status" "$end" || :
        (( ++YOU_ACTIVE_ID ))
    fi
    if [[ -e $__you_dir/paused ]]; then
        __you_prompt='[paused]'
    else
        __you_prompt="@$YOU_ACTIVE_ID"
    fi
    return "$status"
}

PS0="${PS0-}"'$(__you_begin)'
PS1+='${__you_prompt} > '
PS2+='${__you_prompt} | '
PROMPT_COMMAND=(__you_finish "${PROMPT_COMMAND[@]}")
