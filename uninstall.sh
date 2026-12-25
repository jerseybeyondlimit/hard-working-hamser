#!/bin/sh
set -eu
root=$(CDPATH= cd -P -- "$(dirname -- "$0")" && pwd)
exec sh "$root/install.sh" uninstall "$@"
