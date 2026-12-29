# FastF1 documentation — agent-optimised

Independent Nift Labs experimental migration. **Unofficial and unaffiliated** with theOehrly/Fast-F1; do not imply affiliation or endorsement.

- Variant: **agent-optimised**
- Upstream: [theOehrly/Fast-F1](https://github.com/theOehrly/Fast-F1) at `07d83bdc2676a75064da77ba6c3f185a9014fcbf`
- Nift: **v4.24.0** (SHA-256 `43f8c7767b05923360f1ea9abf7c6754eb75179188ad608fa379af79aa637b92`)
- Licence: MIT

Agent-optimised Nift publication of the FastF1 documentation with compact page contexts, a single shared template, compact search index and pruned asset publication.

## Architecture

See `MIGRATION.md`, `investigation/BASELINE.md`, `investigation/STATUS.md`, `investigation/KNOWN-DIVERGENCES.md` and `HANDOVER.md`. Read `AGENTS.md` before editing. This repository was initialised with `nift init --migration`.

## Reproduction

```sh
# Nift v4.24.0 and the pinned Sphinx environment (fastf1 venv) are required.
# Round two direct pipeline: upstream Sphinx builds normally with the
# nift_export extension capturing doctree/page context without HTML scraping.
FASTF1_PYTHON=/path/to/venv/bin/python UPSTREAM_SOURCE=/path/to/upstream/docs \
  MODE=mode bash scripts/build_direct.sh --all
python3 scripts/verify.py --upstream-html /path/to/upstream/docs/_build/html  # correctness checks

# Round one legacy HTML extraction pipeline remains available:
# UPSTREAM_HTML_DIR=/path/to/upstream/docs/_build/html bash scripts/build.sh --all
```

Measurement boundaries, raw evidence and benchmark results are recorded in `docs/` and in the operation campaign workspace. Do not compare a Nift publication stage against a dynamic Next.js/Sphinx serving stage without noting the difference.

## Attribution

See `ATTRIBUTION.md`. Upstream licence texts are retained in this repository.
