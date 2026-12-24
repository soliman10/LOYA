#!/bin/bash
# "LOYA NG.app" entry point (Contents/MacOS/LOYA NG). Finds a Python 3.10+ and hands over to
# Contents/Resources/loya/Install/macos/loya_ng_launcher.py. Finder starts apps with a bare PATH,
# so the usual Python locations are searched explicitly.
HERE="$(cd "$(dirname "$0")" && pwd)"
PACKAGE_ROOT="$(cd "$HERE/../Resources/loya" && pwd)"
export LOYA_PACKAGE_ROOT="$PACKAGE_ROOT"
export PYTHONDONTWRITEBYTECODE=1
export PIP_NO_CACHE_DIR=1
if [ -x /usr/libexec/path_helper ]; then eval "$(/usr/libexec/path_helper -s)"; fi
PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PATH

python_ok() {
  "$1" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1
}
PY=""
if [ -n "${LOYA_PYTHON:-}" ] && python_ok "$LOYA_PYTHON"; then PY="$LOYA_PYTHON"; fi
if [ -z "$PY" ]; then
  for candidate in \
    /opt/homebrew/bin/python3.13 /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 /opt/homebrew/bin/python3.10 \
    /usr/local/bin/python3.13 /usr/local/bin/python3.12 /usr/local/bin/python3.11 /usr/local/bin/python3.10 \
    /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 \
    /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 \
    /Library/Frameworks/Python.framework/Versions/3.11/bin/python3 \
    /Library/Frameworks/Python.framework/Versions/3.10/bin/python3 \
    /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
    if [ -x "$candidate" ] && python_ok "$candidate"; then PY="$candidate"; break; fi
  done
fi
if [ -z "$PY" ]; then
  /usr/bin/osascript -e 'display alert "LOYA NG needs Python 3.10 or newer" message "Install Python from python.org or with Homebrew (brew install python@3.12), then open LOYA NG again." as critical' >/dev/null 2>&1
  exit 1
fi

USER_ROOT="${LOYA_USER_ROOT:-$HOME/Library/Application Support/LOYA NG}"
mkdir -p "$USER_ROOT/Logs"
exec "$PY" "$PACKAGE_ROOT/Install/macos/loya_ng_launcher.py" "$@" >> "$USER_ROOT/Logs/launcher_console.log" 2>&1
