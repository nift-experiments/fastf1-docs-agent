#!/usr/bin/env python3
"""Negative controls for FastF1 documentation verification: inject defects, expect detection, restore exactly."""
import argparse, hashlib, json, re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PUB = ROOT / "public"

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upstream-html", default=str(ROOT / "upstream-html"))
    a = ap.parse_args()
    def verify():
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f: out = f.name
        p = subprocess.run([sys.executable, str(ROOT / "scripts" / "verify.py"), "--upstream-html", a.upstream_html, "--out", out], cwd=ROOT, text=True, capture_output=True)
        try: rep = json.loads(Path(out).read_text())
        except Exception: rep = {"issues": [p.stderr[-500:]]}
        Path(out).unlink(missing_ok=True)
        return p.returncode, rep
    results = []; failures = []
    def scenario(name, path, mutate):
        before = path.read_bytes(); h = sha(path)
        rc, _ = verify()
        path.write_bytes(mutate(before))
        bad_rc, bad = verify()
        path.write_bytes(before)
        restored = sha(path) == h
        after_rc, after = verify()
        ok = bad_rc != 0 and restored and after_rc == 0
        results.append({"name": name, "detected": bad_rc != 0, "issues": bad.get("issues", [])[:3], "restored_exactly": restored, "baseline_ok_after": after_rc == 0, "ok": ok})
        if not ok: failures.append(name)
    session = PUB / "api_reference" / "session.html"
    scenario("emptied page output", session, lambda raw: b"")
    # delete a route file properly
    route = PUB / "api_reference" / "telemetry.html"
    orig = route.read_bytes(); h0 = sha(route)
    rc0, _ = verify()
    route.unlink(); bad_rc, bad = verify(); route.write_bytes(orig)
    restored = sha(route) == h0; after_rc, _ = verify()
    results.append({"name": "missing route file", "detected": bad_rc != 0, "issues": bad.get("issues", [])[:3], "restored_exactly": restored, "baseline_ok_after": after_rc == 0, "ok": bad_rc != 0 and restored and after_rc == 0})
    if not (bad_rc != 0 and restored and after_rc == 0): failures.append("missing route file")
    scenario("removed API anchor id", session, lambda raw: raw.replace(b'id="fastf1.core.Session"', b'id="removed-anchor"', 1))
    scenario("altered API signature text", session, lambda raw: raw.replace(b'<span class="pre">Session</span>', b'<span class="pre">Sesion</span>', 1))
    index = PUB / "index.html"
    scenario("broken internal link", index, lambda raw: raw.replace(b'href="getting_started/index.html"', b'href="getting_started/missing.html"', 1))
    search = PUB / "search" / "index.json"
    def corrupt(raw):
        data = json.loads(raw); return json.dumps(data[:-1]).encode()
    scenario("search index entry count", search, corrupt)
    rep = {"ok": not failures, "scenarios": results, "failures": failures}
    (ROOT / "verification").mkdir(exist_ok=True)
    (ROOT / "verification" / "negative-controls.json").write_text(json.dumps(rep, indent=2) + "\n")
    print(json.dumps({"ok": rep["ok"], "failures": failures, "detected": [s["detected"] for s in results], "names": [s["name"] for s in results]}, indent=2))
    if failures: sys.exit(1)

if __name__ == "__main__":
    main()
