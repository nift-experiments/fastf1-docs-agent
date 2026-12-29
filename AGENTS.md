# AGENTS.md — FastF1 documentation — agent-optimised

<!-- nift:migration:start -->
This repository contains an experimental Nift v4.24.0 migration project.
Read `MIGRATION.md`, `HANDOVER.md`, `README.md` and this file before making changes.
<!-- nift:migration:end -->

## Project-specific instructions

- Independent Nift Labs experiment; never imply affiliation with theOehrly/Fast-F1 or Formula One.
- Official Nift v4.24.0 only (SHA-256 `43f8c7767b05923360f1ea9abf7c6754eb75179188ad608fa379af79aa637b92`). Do not modify Nift core.
- Upstream pinned commit: `07d83bdc2676a75064da77ba6c3f185a9014fcbf`. Do not substitute moving HEAD without updating provenance and re-running verification.
- Variant: **agent-optimised**. Preserve equivalent functionality/content within the documented divergences; do not silently switch variant intent.
- Generated inputs (`generated/`, `content/` where generated, upstream HTML/data caches) and output (`public/` pages) are reproducible; do not commit large generated outputs or raw upstream datasets.
- Separate preparation/extraction/bundling stages from Nift rendering in measurements; report each stage explicitly.
- Run the repository verification script and `nift build` before checkpoint commits. Update `HANDOVER.md` and `investigation/STATUS.md` after meaningful checkpoints.
- Do not declare completion without clean-checkout verification and comparison against the pinned upstream baseline.
- Offline tests must use the synthetic recorded fixtures. Never load-test public live timing services.
- Record new divergences in `investigation/KNOWN-DIVERGENCES.md`; classify inherited upstream defects separately from migration-induced defects.
