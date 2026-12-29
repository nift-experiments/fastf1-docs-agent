#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Direct Sphinx-to-Nift export: runs the pinned upstream Sphinx build with the
# nift_export extension, capturing rendered page bodies and doctree metadata
# without parsing the generated HTML with BeautifulSoup.
"${FASTF1_PYTHON:-python3}" scripts/sphinx_direct.py \
  --source "${UPSTREAM_SOURCE:-upstream/docs}" \
  --outdir "${UPSTREAM_HTML_DIR:-upstream-html}" \
  --mode "${MODE:-agent}" \
  ${FRESH_SPHINX:+--fresh} \
  --quiet
"${NIFT_BIN:-nift}" build "$@"
python3 scripts/build_search.py
