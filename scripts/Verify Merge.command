#!/bin/zsh
cd "${0:A:h}" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if [ -f "engine/merge.py" ]; then
  exec /usr/bin/caffeinate -i /usr/bin/python3 engine/merge.py --verify "$@"
elif [ -f "../engine/merge.py" ]; then
  cd .. || exit 1
  exec /usr/bin/caffeinate -i /usr/bin/python3 engine/merge.py --verify "$@"
else
  exec /usr/bin/caffeinate -i /usr/bin/python3 merge.py --verify "$@"
fi
