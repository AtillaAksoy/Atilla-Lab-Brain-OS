#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 1 ]]; then
    echo "Usage: bash install.sh {codex|claude|antigravity|cursor|generic|all} [local|gdrive] [install options]" >&2
    exit 2
fi
target=$1
shift
if [[ ${1:-} == local || ${1:-} == gdrive ]]; then
    backend=$1
    shift
    set -- --backend "$backend" "$@"
fi
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
health=(doctor)
options=()
home=()
while (( $# )); do
    case "$1" in
        --home) home=(--home "${2:?Missing home}"); shift;;
        --home=*) home=("$1");;
        --workspace) health+=(--workspace "${2:?Missing workspace}"); options+=("$1" "$2"); shift;;
        --workspace=*) health+=("$1"); options+=("$1");;
        *) options+=("$1");;
    esac
    shift
done
for exe in python3 python; do
    if command -v "$exe" >/dev/null && "$exe" -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)' 2>/dev/null; then
        "$exe" -B "$root/scripts/brain_os.py" "${home[@]}" install --target "$target" "${options[@]}"
        exec "$exe" -B "$root/scripts/brain_os.py" "${home[@]}" "${health[@]}"
    fi
done
echo "Python 3.9 or newer required." >&2
exit 1
