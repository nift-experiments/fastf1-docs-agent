#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ "${SKIP_EXTRACT:-0}" != "1" ]; then
  python3 scripts/extract.py --html-dir "${UPSTREAM_HTML_DIR:-upstream-html}" --mode agent
fi
"${NIFT_BIN:-nift}" build "$@"
