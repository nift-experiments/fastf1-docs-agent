# Benchmark summary — FastF1 documentation (agent-optimised)

## Round two (primary) — Operation 1.80 direct Sphinx export

Linode g8-dedicated-16-4 (4 dedicated vCPU, 16 GiB, us-sea), Sphinx 8.2.3, FastF1 upstream `07d83bdc...`, docs data `8397bc42...`, Nift v4.24.0.

- Direct Sphinx-to-Nift pipeline (`scripts/sphinx_direct.py` + `scripts/nift_export.py`): Sphinx still runs upstream autodoc/gallery/theme; the extension captures rendered bodies and doctree metadata without parsing generated HTML, exporting compact agent contexts/assets/search records directly.
- Direct warm complete publication: **6.389 s median** (6.069-11.485 s range across 3 runs); RST edit 6.549 s; Nift-only full render 0.103 s; no-op 24.9 ms; content edit 25.4 ms; template edit 141 ms. Output 264 files / 7.14 MB.
- Direct pipeline verification: 170/170 routes, 916 anchors, 209 API signatures, 0 migration missing fragments, 0 broken links, 30 inherited upstream missing-fragment references.
- Complete source-to-HTML cold publication remains dominated by upstream Sphinx gallery execution (round-one 137.29 s); direct export adds ~0.15 s and eliminates the round-one HTML extraction stage.

- Evidence: `benchmarks/r2-fastf1.json`, `benchmarks/r2-fastf1-verify-*.json`, `generated/sphinx-direct-report.json`.

## Round one (historical archive)


Linode g8-dedicated-16-4 (4 vCPU, 16 GiB, us-sea), Nift v4.24.0, same upstream/source pins.

- Compact per-page contexts, single shared template, compact 4-field search entries (139,618 bytes vs 215,054 faithful), referenced-only assets (93 vs 295), identical 170 routes and all anchors/signatures/content.
- Complete cold from extracted Sphinx HTML 5.75 s (extract 5.60 s, Nift 0.112 s, search 0.040 s); Nift-only full render 0.107 s median (min 0.097 / max 0.108), 15.6 MiB tree RSS. Warm 0.430 s; no-op 25.8 ms; targeted 13.6 ms; content edit 26.3 ms; template edit 0.138 s; batch 27.0 ms. Output 270 files, 7,207,422 bytes (52% smaller than faithful).
- Verification: 170 routes, 916 anchors, 209 signatures, 0 issues; negative 6/6; axe 0; Lighthouse 100 accessibility.
- Nift render 0.107 s and warm publication 0.430 s beat 1.80 s; complete build including Sphinx (~143 s) does not.
- Infrastructure: shared campaign instance, $0.79 total compute.

## Round three

- Direct Sphinx export; warm complete no-change 6.52 s (Sphinx 6.48 s, Nift 0.01 s); RST edit 6.66 s; template edit 113 ms.
- Accessibility defects fixed (theme/nav/search accessible names, summary labels, contrast, upstream theme shell unwrap); 30 inherited fragments corrected locally with manifest; axe-zero on all four sampled routes; verification passes 170/170 routes, 916 anchors, 209 signatures.
- Evidence: benchmarks/r3-fastf1.json, verification/r3-verify-fastf1.json.
