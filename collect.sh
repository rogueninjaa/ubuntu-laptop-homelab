#!/bin/sh
# Keep the original entry point and default SSH alias.
set -eu
umask 077
folder=$(CDPATH='' cd -P -- "$(dirname -- "$0")" && pwd)
exec python3 "$folder/audit.py" collect "$@"
