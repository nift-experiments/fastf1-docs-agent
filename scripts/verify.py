#!/usr/bin/env python3
"""Comprehensive correctness verification for the FastF1 Nift documentation."""
from __future__ import annotations
import argparse, hashlib, json, re, sys, time
from collections import Counter
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]


def rel_pages(dir_: Path):
    out = {}
    for p in dir_.rglob("*.html"):
        rel = str(p.relative_to(dir_))
        if rel.startswith(("_static/", ".doctrees/")):
            continue
        url = "/" if rel == "index.html" else "/" + rel
        out[url] = p
    return out


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def article_of(path: Path):
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "lxml")
    if path.name == "search.html" or path.name == "index.html" and "upstream" in str(path):
        art = soup.select_one("article.bd-article")
    else:
        art = soup.select_one("article.bd-article") or soup.select_one("article.doc-content")
    return soup, art


def resolve_href(page_url: str, href: str, root: Path):
    if not href or href.startswith(("http://", "https://", "mailto:", "tel:", "javascript:", "data:")):
        return None, None
    u = urlsplit(href)
    path = unquote(u.path)
    frag = u.fragment
    if not path:
        target = page_url
    else:
        target = urljoin(page_url, path)
    target = target.split("#")[0].split("?")[0]
    if target.endswith("/"):
        target += "index.html"
    file = root / target.lstrip("/")
    return (target, file, frag) if True else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upstream-html", default=str(ROOT / "upstream-html"))
    ap.add_argument("--out", default=str(ROOT / "verification-report.json"))
    a = ap.parse_args()
    t0 = time.perf_counter()
    up_dir = Path(a.upstream_html)
    pub = ROOT / "public"
    up = rel_pages(up_dir)
    out = rel_pages(pub)
    issues = []
    missing = sorted(set(up) - set(out))
    extra = sorted(set(out) - set(up))
    if missing: issues.append(f"missing routes: {len(missing)}")
    if extra: issues.append(f"extra routes: {len(extra)}")

    ids_missing = []; ids_extra = []; sig_mismatch = []; text_mismatch = []; img_mismatch = []; link_mismatch = []
    anchor_total = 0; sig_total = 0; code_total = 0; checked_pages = 0
    broken_out = set(); broken_up = set()
    fragment_missing_out = set(); fragment_missing_up = set()
    id_cache = {}
    def file_ids(path):
        key = str(path)
        if key not in id_cache:
            try:
                id_cache[key] = set(re.findall(r'\bid="([^"]+)"', path.read_text(encoding="utf-8", errors="replace")))
            except Exception:
                id_cache[key] = set()
        return id_cache[key]
    for url in sorted(set(up) & set(out)):
        if url == "/search.html":
            continue
        up_soup, up_art = article_of(up[url])
        out_soup, out_art = article_of(out[url])
        if up_art is None or out_art is None:
            issues.append(f"article missing: {url}")
            continue
        checked_pages += 1
        up_ids = {el.get("id") for el in up_art.find_all(id=True)}
        out_ids = {el.get("id") for el in out_art.find_all(id=True)}
        anchor_total += len(up_ids)
        if up_ids - out_ids: ids_missing.append((url, sorted(up_ids - out_ids)[:5]))
        if out_ids - up_ids: ids_extra.append((url, sorted(out_ids - up_ids)[:5]))
        up_sigs = [norm_text(dt.get_text(" ")) for dt in up_art.select("dl.py dt.sig")]
        out_sigs = [norm_text(dt.get_text(" ")) for dt in out_art.select("dl.py dt.sig")]
        sig_total += len(up_sigs)
        if up_sigs != out_sigs:
            sig_mismatch.append((url, len(up_sigs), len(out_sigs)))
        up_text = norm_text(up_art.get_text(" "))
        out_text = norm_text(out_art.get_text(" "))
        if up_text != out_text:
            text_mismatch.append(url)
        code_total += len(up_art.select("pre"))
        up_imgs = sorted(up_art.select("img") and [i.get("src") for i in up_art.find_all("img")])
        out_imgs = sorted(out_art.select("img") and [i.get("src") for i in out_art.find_all("img")])
        if up_imgs != out_imgs: img_mismatch.append(url)
        # link checks
        for root_dir, art, broken_set, frag_set in ((up_dir, up_art, broken_up, fragment_missing_up), (pub, out_art, broken_out, fragment_missing_out)):
            for el in art.find_all(["a", "link", "script", "img"], href=True) + art.find_all(["a", "link", "script", "img"], src=True):
                raw = el.get("href") or el.get("src")
                if not raw or raw.startswith(("http://", "https://", "mailto:", "tel:", "javascript:", "data:")):
                    continue
                target = urljoin(url, unquote(urlsplit(raw).path)) if urlsplit(raw).path else url
                if target.endswith("/") and not Path(target.lstrip("/")).suffix:
                    target += "index.html"
                f = root_dir / target.lstrip("/")
                if not f.exists():
                    broken_set.add(target)
                elif urlsplit(raw).fragment:
                    frag = unquote(urlsplit(raw).fragment)
                    if frag and frag not in file_ids(f):
                        frag_set.add(target + "#" + frag)
    if ids_missing: issues.append(f"pages with missing anchors/ids: {len(ids_missing)}")
    if ids_extra: issues.append(f"pages with extra anchors/ids: {len(ids_extra)}")
    if sig_mismatch: issues.append(f"API signature mismatches: {len(sig_mismatch)}")
    if text_mismatch: issues.append(f"content text mismatches: {len(text_mismatch)}")
    if img_mismatch: issues.append(f"image reference mismatches: {len(img_mismatch)}")
    new_broken = sorted(broken_out - broken_up)
    new_frag = sorted(fragment_missing_out - fragment_missing_up)
    if new_broken: issues.append(f"migration-introduced broken links: {len(new_broken)}")
    if new_frag: issues.append(f"migration-introduced missing fragments: {len(new_frag)}")
    # search index
    search_file = pub / "search" / "index.json"
    search_entries = []
    if not search_file.exists():
        issues.append("search index missing")
    else:
        search_entries = json.loads(search_file.read_text())
        if len(search_entries) != len(out):
            issues.append(f"search entry count {len(search_entries)} != pages {len(out)}")
        raw = search_file.read_text().lower()
        for needle, expect in [("get_session", "/api_reference/api_autogen/fastf1.get_session.html"), ("telemetry", "/api_reference/telemetry.html"), ("plot_driver_styling", "/gen_modules/examples_gallery/general/plot_driver_styling.html")]:
            hit = expect in raw or expect[1:] in raw
            if not hit: issues.append(f"search index missing expected route for {needle}")
    html_files = list(pub.rglob("*.html"))
    size_bytes = sum(p.stat().st_size for p in pub.rglob("*") if p.is_file())
    rep = {
        "ok": not issues, "issues": issues,
        "upstream_routes": len(up), "output_routes": len(out), "missing": len(missing), "extra": len(extra),
        "checked_pages": checked_pages, "anchors_checked": anchor_total, "api_signatures_checked": sig_total,
        "code_blocks": code_total,
        "ids_missing_pages": ids_missing[:10], "ids_extra_pages": ids_extra[:10],
        "signature_mismatches": sig_mismatch[:10], "text_mismatches": text_mismatch[:10], "image_mismatches": img_mismatch[:10],
        "broken_links_output": len(broken_out), "broken_links_upstream": len(broken_up),
        "migration_broken_links": new_broken[:20], "inherited_broken_links_sample": sorted(broken_up)[:20],
        "fragment_missing_output": len(fragment_missing_out), "fragment_missing_upstream": len(fragment_missing_up),
        "migration_missing_fragments": new_frag[:20],
        "search_entries": len(search_entries), "search_bytes": search_file.stat().st_size if search_file.exists() else 0,
        "html_files": len(html_files), "output_bytes": size_bytes,
        "seconds": round(time.perf_counter() - t0, 3),
    }
    Path(a.out).write_text(json.dumps(rep, indent=2) + "\n")
    print(json.dumps({k: rep[k] for k in ("ok", "issues", "upstream_routes", "output_routes", "checked_pages", "anchors_checked", "api_signatures_checked", "broken_links_output", "broken_links_upstream", "migration_broken_links", "inherited_broken_links_sample", "search_entries", "seconds")}, indent=2))
    if issues: sys.exit(1)

if __name__ == "__main__":
    main()
