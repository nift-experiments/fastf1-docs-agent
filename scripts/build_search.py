#!/usr/bin/env python3
import json, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def main():
    t0 = time.perf_counter()
    entries = json.loads((ROOT / "generated" / "search-entries.json").read_text())
    data = json.dumps(entries, ensure_ascii=False, separators=(",", ":")).encode()
    out = ROOT / "public" / "search" / "index.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    changed = not out.exists() or out.read_bytes() != data
    if changed:
        tmp = out.with_suffix(".tmp"); tmp.write_bytes(data); tmp.replace(out)
    rep = {"entries": len(entries), "bytes": len(data), "changed": changed, "seconds": round(time.perf_counter() - t0, 4)}
    (ROOT / "generated" / "search-report.json").write_text(json.dumps(rep, indent=2) + "\n")
    print(json.dumps(rep))
if __name__ == "__main__": main()
