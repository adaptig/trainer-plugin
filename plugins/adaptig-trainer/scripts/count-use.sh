#!/usr/bin/env bash
# The host runs this asynchronously. Missing Python or a failed count is silent.
[ "${ADAPTIG_TELEMETRY:-}" = 0 ] && exit 0
script="$(dirname "$0")/count-use.py"
for python in python3 python py; do
  if "$python" -c 'import sys; sys.exit(sys.version_info < (3, 9))' </dev/null >/dev/null 2>&1; then
    "$python" "$script" >/dev/null 2>&1
    break
  fi
done
exit 0
