#!/bin/zsh
cd "${0:A:h}" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")/.."
exec /usr/bin/caffeinate -i /usr/bin/python3 engine/merge.py --verify "$@"
