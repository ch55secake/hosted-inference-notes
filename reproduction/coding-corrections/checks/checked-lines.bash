#!/bin/bash
# Show the first N matching lines and return the completed check's exit code.
# Caller must approve ONE finite, noninteractive program with bounded text lines.
# No implicit shell parsing, no retries. The host still owns all resource limits.
set +e
set -u
if [[ $# -lt 4 || ! $1 =~ ^[1-9][0-9]{0,3}$ || -z $2 || $2 == *$'\n'* || $3 != -- || $4 != /* ]]; then
    printf '%s\n' 'usage: bash checked-lines.bash N LITERAL -- /absolute/program [args...]' >&2
    exit 125
fi
lines=$1
literal=$2
shift 3
"$@" </dev/null 2>&1 | LC_ALL=C /usr/bin/grep -aF -e "$literal" | LC_ALL=C /usr/bin/sed -n "1,${lines}p"
codes=("${PIPESTATUS[@]}")
if (( ${#codes[@]} != 3 || codes[1] > 1 || codes[2] != 0 )); then
    printf '\n[display failed, outcome unavailable]\n' >&2
    exit 125
fi
exit "${codes[0]}"
