#!/usr/bin/env python3
"""Run the upstream Sphinx HTML build with the direct Nift export extension.

The upstream sources, autodoc, gallery and theme remain unchanged. This
wrapper appends our Nift export extension through Sphinx's programmatic API
without modifying the upstream repository.
"""
from __future__ import annotations
import argparse
import io
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="upstream docs directory (containing conf.py)")
    ap.add_argument("--outdir", default="", help="upstream Sphinx HTML output directory")
    ap.add_argument("--doctreedir", default="", help="Sphinx doctree cache directory")
    ap.add_argument("--mode", choices=["faithful", "agent"], default="faithful")
    ap.add_argument("--out", default=str(ROOT / "generated"), help="Nift generated directory")
    ap.add_argument("--fresh", action="store_true", help="force a fresh Sphinx environment")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    src = Path(a.source).resolve()
    outdir = Path(a.outdir).resolve() if a.outdir else src / "_build" / "html"
    doctrees = Path(a.doctreedir).resolve() if a.doctreedir else outdir / ".doctrees"
    sys.path.insert(0, str(ROOT / "scripts"))
    sys.path.insert(0, str(src))
    sys.path.insert(0, str(src / "extensions"))
    old_cwd = os.getcwd()
    os.chdir(src)
    try:
        ns = {"__file__": str(src / "conf.py")}
        code = compile((src / "conf.py").read_text(), str(src / "conf.py"), "exec")
        exec(code, ns)
        exts = list(ns.get("extensions", []))
        if "nift_export" not in exts:
            exts.append("nift_export")
        from sphinx.application import Sphinx
        t0 = time.perf_counter()
        status = io.StringIO()
        warnings = io.StringIO()
        app = Sphinx(srcdir=str(src), confdir=str(src), outdir=str(outdir), doctreedir=str(doctrees),
                     buildername="html",
                     confoverrides={"extensions": exts, "nift_root": str(ROOT), "nift_mode": a.mode,
                                    "nift_out": str(Path(a.out).resolve())},
                     status=status, warning=warnings, freshenv=a.fresh, verbosity=0)
        app.build()
        wall = round(time.perf_counter() - t0, 3)
        rep = {"mode": a.mode, "source": str(src), "outdir": str(outdir), "seconds": wall,
               "status_tail": status.getvalue()[-1200:], "warnings_tail": warnings.getvalue()[-800:]}
        Path(a.out).mkdir(parents=True, exist_ok=True)
        (Path(a.out) / "sphinx-direct-report.json").write_text(json.dumps(rep, indent=2) + "\n")
        if not a.quiet:
            print(json.dumps({"mode": a.mode, "seconds": wall, "outdir": str(outdir)}))
    finally:
        os.chdir(old_cwd)


if __name__ == "__main__":
    main()
