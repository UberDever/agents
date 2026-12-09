# SKILL: Environment-backed arrays and maps (Bash, jq 1.6+).
# Source this file, then use array NAME OP ... or map NAME OP ... .
# Collections are exported JSON strings; elements and keys are strings only.
# Mutate in the current shell, not a subshell/pipeline. Child changes do not propagate.
# Unset collections are empty. Use ordinary writable scalar names; __ec_* is reserved.
# Status: 0 success, 1 missing / false, 2 invalid input / storage / jq error.
#
# CRUD (array indices are zero-based; deletion shifts subsequent elements):
#   array FILES init a b;           map STATE init model qwen mode chat
#   array FILES push c d;           map STATE set model llama
#   array FILES get 0 value;        map STATE get model value
#   array FILES set 0 z;            map STATE set mode think
#   array FILES insert 1 x;        map STATE has model
#   array FILES del 1;              map STATE del mode
#   array FILES pop                # Remove last element, no output.
#   array FILES clear;             map STATE clear
#
# Inspect / print:
#   array FILES len;               map STATE len
#   array FILES has 0              # Test index existence via exit status.
#   map STATE get model            # Prints a JSON-encoded string.
#   map STATE get model value && printf '%s\n' "$value"  # Raw text.
#   array FILES json;              map STATE json         # Compact JSON.
#   printf '%s\n' "$FILES" "$STATE"                      # Stored JSON.
#   map STATE len count            # get/len/json accept an output variable.
#
# Iterate (NUL-delimited; preserves empty strings, whitespace and newlines):
#   while IFS= read -r -d '' value; do
#       printf '%s\n' "$value"
#   done < <(array FILES items)
#   while IFS= read -r -d '' key && IFS= read -r -d '' value; do
#       printf '%s=%s\n' "$key" "$value"
#   done < <(map STATE entries)
#   mapfile -d '' -t keys < <(map STATE keys)
#
# Prefer output variables over $(...) for raw values; quote all expansions.
# Keep state small (OS environment size limits); never store NUL bytes.

__ec_error() { printf 'env-collections: %s\n' "$*" >&2; return 2; }

__ec_name_ok() {
    [[ $1 =~ ^[a-zA-Z_][a-zA-Z_0-9]*$ && $1 != __ec_* ]]
}

__ec_index_ok() { [[ $1 =~ ^(0|[1-9][0-9]*)$ ]]; }

__ec_store() {
    local __ec_new
    if __ec_new=$(jq -ces --args "$1" -- "${@:2}" <<< "$__ec_json"); then
        printf -v "$__ec_name" '%s' "$__ec_new" && export "$__ec_name" || return 2
    else
        local __ec_status=$?
        [[ $__ec_status == 4 ]] && return 1
        return 2
    fi
}

__ec_query() {
    local __ec_out=$1 __ec_filter=$2 __ec_value __ec_status
    shift 2
    if [[ -n $__ec_out ]]; then
        __ec_name_ok "$__ec_out" || { __ec_error 'invalid output variable'; return 2; }
        # Sentinel preserves trailing newlines in the result.
        if __ec_value=$(jq -rjes --args "$__ec_filter" -- "$@" <<< "$__ec_json" && printf '\001'); then
            printf -v "$__ec_out" '%s' "${__ec_value%$'\001'}" || return 2
        else
            __ec_status=$?
            [[ $__ec_status == 1 || $__ec_status == 4 ]] && return 1
            return 2
        fi
    else
        if jq -cres --args "$__ec_filter" -- "$@" <<< "$__ec_json"; then return 0; else
            __ec_status=$?
            [[ $__ec_status == 1 || $__ec_status == 4 ]] && return 1
            return 2
        fi
    fi
}

__ec_test() { __ec_query '' "$@" >/dev/null; }

__ec_collection() {
    (( $# >= 3 )) || { __ec_error 'expected TYPE NAME OP [ARGS...]'; return 2; }
    local __ec_type=$1 __ec_name=$2 __ec_op=$3 __ec_json __ec_empty __ec_filter
    shift 3
    __ec_name_ok "$__ec_name" || { __ec_error 'invalid collection name'; return 2; }
    case $__ec_type in array) __ec_empty='[]';; object) __ec_empty='{}';; esac
    __ec_json=${!__ec_name-$__ec_empty}
    # Collections contain strings only. Reject corrupted or incompatible state.
    __ec_filter="if length == 1 then .[0] else error(\"expected one JSON value\") end | if type == \"$__ec_type\" and all(.[]; type == \"string\" and (contains(\"\\u0000\") | not)) and (if type == \"object\" then all(keys[]; contains(\"\\u0000\") | not) else true end) then . else error(\"invalid collection\") end | "
    case $__ec_op in
        init|clear)
            if [[ $__ec_op == clear && $# != 0 ]]; then return 2; fi
            __ec_json=$__ec_empty
            if [[ $__ec_type == array ]]; then
                __ec_store '$ARGS.positional' "$@"
            else
                (( $# % 2 == 0 )) || { __ec_error 'map init expects key/value pairs'; return 2; }
                __ec_store 'reduce range(0; ($ARGS.positional|length); 2) as $i ({}; .[$ARGS.positional[$i]] = $ARGS.positional[$i+1])' "$@"
            fi
            ;;
        json|len)
            (( $# <= 1 )) || return 2
            if [[ $__ec_op == json ]]; then
                __ec_query "${1-}" "$__ec_filter."
            else
                __ec_query "${1-}" "$__ec_filter length"
            fi
            ;;
        get|has|set|del|insert)
            case $__ec_op in
                get) (( $# == 1 || $# == 2 )) || return 2;;
                has|del) (( $# == 1 )) || return 2;;
                set|insert) (( $# == 2 )) || return 2;;
            esac
            if [[ $__ec_type == array ]]; then
                __ec_index_ok "$1" || { __ec_error 'expected nonnegative decimal index'; return 2; }
                __ec_filter+='($ARGS.positional[0] | tonumber) as $k | '
            else
                __ec_filter+='$ARGS.positional[0] as $k | '
            fi
            case $__ec_op in
                get) __ec_query "${2-}" "$__ec_filter if has(\$k) then .[\$k] else empty end" "$1";;
                has) __ec_test "$__ec_filter has(\$k)" "$1";;
                set)
                    if [[ $__ec_type == array ]]; then __ec_filter+='if has($k) then .[$k] = $ARGS.positional[1] else empty end';
                    else __ec_filter+='.[$k] = $ARGS.positional[1]'; fi
                    __ec_store "$__ec_filter" "$@";;
                del) __ec_store "$__ec_filter if has(\$k) then del(.[\$k]) else empty end" "$1";;
                insert)
                    [[ $__ec_type == array ]] || return 2
                    __ec_store "$__ec_filter if \$k <= length then .[:\$k] + [\$ARGS.positional[1]] + .[\$k:] else empty end" "$@";;
            esac
            ;;
        push)
            [[ $__ec_type == array ]] || return 2
            __ec_store "$__ec_filter . + \$ARGS.positional" "$@";;
        pop)
            [[ $__ec_type == array && $# == 0 ]] || return 2
            __ec_store "$__ec_filter if length > 0 then .[:-1] else empty end";;
        keys|items|entries)
            (( $# == 0 )) || return 2
            case $__ec_op in
                keys) [[ $__ec_type == object ]] || return 2; __ec_filter+='keys_unsorted[]';;
                items) [[ $__ec_type == array ]] || return 2; __ec_filter+='.[]';;
                entries) [[ $__ec_type == object ]] || return 2; __ec_filter+='to_entries[] | .key, .value';;
            esac
            # NUL-delimited iteration, including empty and multiline strings.
            jq -rjs "$__ec_filter | ., \"\\u0000\"" <<< "$__ec_json" || return 2
            ;;
        *) __ec_error "unknown operation: $__ec_op";;
    esac
}

array() { __ec_collection array "$@"; }
map()   { __ec_collection object "$@"; }
