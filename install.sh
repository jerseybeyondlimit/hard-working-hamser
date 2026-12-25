#!/bin/sh
set -eu
root=$(CDPATH= cd -P -- "$(dirname -- "$0")" && pwd)
if command -v python3 >/dev/null 2>&1 && python3 -I -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
  exec python3 -B "$root/tools/install.py" "$@"
fi
if command -v uv >/dev/null 2>&1; then
  exec uv run --no-project --python 3.12 python -B "$root/tools/install.py" "$@"
fi
printf '%s\n' '安装助手需要 Python 3.9+ 或 uv。也可以按 AI_INSTALL.md 校验并直接解压免编译包。' >&2
exit 1
