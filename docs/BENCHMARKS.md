# Benchmark summary — FastF1 documentation (agent-optimised)

Linode g8-dedicated-16-4 (4 vCPU, 16 GiB, us-sea), Nift v4.24.0, same upstream/source pins.

- Compact per-page contexts, single shared template, compact 4-field search entries (139,618 bytes vs 215,054 faithful), referenced-only assets (93 vs 295), identical 170 routes and all anchors/signatures/content.
- Complete cold from extracted Sphinx HTML 5.75 s (extract 5.60 s, Nift 0.112 s, search 0.040 s); Nift-only full render 0.107 s median (min 0.097 / max 0.108), 15.6 MiB tree RSS. Warm 0.430 s; no-op 25.8 ms; targeted 13.6 ms; content edit 26.3 ms; template edit 0.138 s; batch 27.0 ms. Output 270 files, 7,207,422 bytes (52% smaller than faithful).
- Verification: 170 routes, 916 anchors, 209 signatures, 0 issues; negative 6/6; axe 0; Lighthouse 100 accessibility.
- Nift render 0.107 s and warm publication 0.430 s beat 1.80 s; complete build including Sphinx (~143 s) does not.
- Infrastructure: shared campaign instance, $0.79 total compute.
