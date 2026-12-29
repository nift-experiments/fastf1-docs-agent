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
# Nift v4.24.0 is required; set NIFT_BIN if it is not on PATH.
bash scripts/build.sh          # or the commands documented in HANDOVER.md
python3 scripts/verify.py      # correctness checks
```

Measurement boundaries, raw evidence and benchmark results are recorded in `docs/` and in the operation campaign workspace. Do not compare a Nift publication stage against a dynamic Next.js/Sphinx serving stage without noting the difference.

## Attribution

See `ATTRIBUTION.md`. Upstream licence texts are retained in this repository.
