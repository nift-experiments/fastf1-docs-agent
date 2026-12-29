#!/usr/bin/env python3
"""Extract Nift content/contexts from an upstream Sphinx HTML build.

Retains upstream Python sources, Sphinx autodoc, sphinx-gallery and plot
generation. This stage converts the generated documentation pages into Nift
published pages with our own layout, navigation, search and assets.
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, shutil, sys, time
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote
from bs4 import BeautifulSoup, Comment

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "https://nift-experiments.github.io/fastf1-docs"
UPSTREAM_COMMIT = "07d83bdc2676a75064da77ba6c3f185a9014fcbf"
MODE_DEFAULT = "faithful"
TOP_SECTIONS = [
    ("getting_started", "Getting Started", "getting_started/index"),
    ("gen_modules", "Examples Gallery", "gen_modules/examples_gallery/index"),
    ("api_reference", "API Reference", "api_reference/index"),
    ("data_reference", "Data Reference", "data_reference/index"),
    ("changelog", "Release Notes", "changelog/index"),
    ("contributing", "Contributing", "contributing/index"),
]


def write_if_changed(path, data):
    data = data.encode("utf-8") if isinstance(data, str) else data
    if path.exists():
        try:
            if path.read_bytes() == data:
                return False
        except OSError:
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp{os.getpid()}")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    return True


def rel_to_url(rel: str) -> str:
    return "/" if rel == "index.html" else "/" + rel


def route_name(rel: str) -> str:
    return "index" if rel == "index.html" else rel[:-5]


def abs_href(base_rel: str, href: str) -> str:
    if not href or href.startswith(("http://", "https://", "mailto:", "tel:", "#", "data:", "javascript:")):
        return href
    base_dir = base_rel.rsplit("/", 1)[0] + "/" if "/" in base_rel else ""
    u = urljoin("/" + base_dir, href)
    return u


def text_of(node) -> str:
    t = node.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", t).replace("¶", "").strip()


def parse_nav_links(soup, base_rel):
    """Parse the pydata section navigation into a nested list."""
    nav = soup.select_one("nav.bd-docs-nav")
    if not nav:
        return []
    root = nav.select_one("div.navbar-nav") or nav
    items = []
    caption = None
    for child in root.children:
        if getattr(child, "name", None) is None:
            continue
        classes = child.get("class") or []
        if child.name == "p" and "caption" in classes:
            caption = text_of(child)
            continue
        if child.name == "ul":
            for li in child.find_all("li", recursive=False):
                items.extend(parse_li(li, base_rel, caption))
    return items


def parse_li(li, base_rel, caption=None):
    a = li.find("a", recursive=False)
    out = []
    if a is not None:
        out.append({"label": text_of(a), "url": abs_href(base_rel, a.get("href", "")), "caption": caption, "children": []})
    nested = li.find("ul")
    if nested:
        children = []
        for sub in nested.find_all("li", recursive=False):
            children.extend(parse_li(sub, base_rel, caption))
        if out:
            out[0]["children"] = children
        else:
            out.extend(children)
    return out


def extract_page(html_path: Path, html_dir: Path, mode: str):
    rel = str(html_path.relative_to(html_dir))
    soup = BeautifulSoup(html_path.read_text(encoding="utf-8", errors="replace"), "lxml")
    article = soup.select_one("article.bd-article")
    body = article.decode_contents() if article else ""
    if rel == "search.html":
        body = '<section id="search-heading"><h1>Search</h1><p>Search the FastF1 documentation.</p></section>\n'
    if article is not None and mode == "agent":
        for c in article.find_all(string=lambda x: isinstance(x, Comment)):
            c.extract()
        body = article.decode_contents().strip()
    h1 = soup.select_one("article.bd-article h1") or soup.select_one("h1")
    title = text_of(h1) if h1 else ""
    if not title:
        title_tag = soup.find("title")
        title = title_tag.get_text()[:title_tag.get_text().find(" —")] if title_tag and " —" in title_tag.get_text() else (title_tag.get_text() if title_tag else rel)
    title = title.replace(" - FastF1", "").replace(" — FastF1", "").strip()
    description = f"{title} — FastF1 documentation (Nift migration experiment)."
    toc = []
    for a in soup.select("nav.bd-toc-nav a"):
        href = a.get("href", "")
        if href.startswith("#"):
            toc.append([href[1:], text_of(a)])
    prev = next_ = None
    pa = soup.select_one("a.left-prev")
    na = soup.select_one("a.right-next")
    if pa:
        prev = [text_of(pa.select_one(".prev-next-title")) if pa.select_one(".prev-next-title") else text_of(pa), abs_href(rel, pa.get("href", ""))]
    if na:
        next_ = [text_of(na.select_one(".prev-next-title")) if na.select_one(".prev-next-title") else text_of(na), abs_href(rel, na.get("href", ""))]
    breadcrumbs = []
    for a in soup.select("nav.bd-breadcrumbs a"):
        label = a.get_text(" ", strip=True) or "Home"
        breadcrumbs.append([label, abs_href(rel, a.get("href", ""))])
    if not breadcrumbs:
        breadcrumbs = [["Home", "/"]]
    first = rel.split("/", 1)[0] if "/" in rel else ""
    section = first if first in {s[0] for s in TOP_SECTIONS} else ("api_reference" if first == "_modules" else "")
    route = rel_to_url(rel)
    headings = []
    if article is not None:
        for h in article.find_all(["h1", "h2", "h3", "h4"]):
            t = h.get_text(" ", strip=True).replace("¶", "").strip()
            if t: headings.append(t)
        full_text = re.sub(r"\s+", " ", article.get_text(" ", strip=True))
    else:
        full_text = ""
    return {
        "rel": rel, "name": route_name(rel), "body": body, "html_title": title,
        "title": title, "description": description, "route": route, "section": section,
        "toc": toc, "prev": prev, "next": next_, "breadcrumbs": breadcrumbs,
        "headings": headings, "snippet": full_text[:1600],
    }


def extract_search_text(body: str, limit: int = 1800) -> str:
    soup = BeautifulSoup(body, "lxml")
    for tag in soup.find_all(["script", "style"]):
        tag.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
    return text[:limit]


def copy_asset_file(src: Path, html_dir: Path, pub: Path, copied: set):
    try:
        rel = src.relative_to(html_dir)
    except ValueError:
        return
    dst = pub / rel
    if str(rel) in copied:
        return
    copied.add(str(rel))
    try:
        st = src.stat()
        if dst.exists():
            dt = dst.stat()
            if dt.st_size == st.st_size and dt.st_mtime_ns == st.st_mtime_ns:
                return
    except OSError:
        pass
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def resolve_asset(base_rel: str, raw: str, html_dir: Path):
    if not raw or raw.startswith(("http://", "https://", "data:", "#", "mailto:", "javascript:")):
        return None
    path = unquote(urlsplit(raw).path)
    if not path:
        return None
    base_dir = base_rel.rsplit("/", 1)[0] + "/" if "/" in base_rel else ""
    resolved = urlsplit(urljoin(base_dir, path)).path.lstrip("/")
    if not resolved or resolved.endswith(".html") or resolved.endswith("/"):
        return None
    target = html_dir / resolved
    if target.is_file():
        return target
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--html-dir", required=True, help="upstream Sphinx HTML build output directory")
    ap.add_argument("--mode", choices=["faithful", "agent"], default=MODE_DEFAULT)
    ap.add_argument("--out", default=str(ROOT / "generated"))
    a = ap.parse_args()
    t0 = time.perf_counter()
    html_dir = Path(a.html_dir).resolve()
    out = Path(a.out)
    ctx_dir = out / "ctx"
    content_dir = ROOT / "content"
    pub = ROOT / "public"
    if not a.staging if hasattr(a, "staging") else False:
        pass
    ctx_dir.mkdir(parents=True, exist_ok=True)
    content_dir.mkdir(parents=True, exist_ok=True)

    html_files = sorted(p for p in html_dir.rglob("*.html") if not str(p.relative_to(html_dir)).startswith(("_static/", ".doctrees/")))
    cache_path = out / "extract-cache.json"
    try:
        cache = json.loads(cache_path.read_text())
    except Exception:
        cache = {"pages": {}, "mode": a.mode}
    if cache.get("mode") != a.mode:
        cache = {"pages": {}, "mode": a.mode}

    # Site navigation
    top_html = (html_dir / "index.html").read_text(encoding="utf-8", errors="replace")
    sections = [{"key": k, "label": label, "url": rel_to_url(idx + ".html"), "index": idx} for k, label, idx in TOP_SECTIONS]
    subtrees = {}
    for key, label, idx in TOP_SECTIONS:
        idx_file = html_dir / (idx + ".html")
        if idx_file.exists():
            soup = BeautifulSoup(idx_file.read_text(encoding="utf-8", errors="replace"), "lxml")
            subtrees[key] = parse_nav_links(soup, idx + ".html")

    site = {
        "title": "FastF1", "tagline": "Formula 1 data analysis documentation",
        "version": "0.1.0.dev1+unknown", "upstream_commit": UPSTREAM_COMMIT,
        "upstream_repo": "https://github.com/theOehrly/Fast-F1",
        "license": "MIT", "base_url": BASE_URL, "nift_version": "4.24.0", "mode": a.mode,
        "sections": sections, "subtrees": subtrees,
    }
    if a.mode == "agent":
        def ctree(items):
            return [[it["label"], it["url"], ctree(it.get("children") or [])] for it in items]
        site = {"t": "FastF1", "tag": "Formula 1 data analysis documentation", "v": site["version"],
                "c": UPSTREAM_COMMIT, "repo": site["upstream_repo"], "lic": "MIT", "base": BASE_URL, "m": a.mode,
                "sec": [[s["key"], s["label"], s["url"]] for s in sections],
                "tree": {k: ctree(v) for k, v in subtrees.items()}}

    tracked = []
    search_entries = []
    referenced_assets = set()
    changed = {"ctx": 0, "content": 0, "meta": 0, "pages_extracted": 0, "pages_cached": 0}
    asset_pattern = re.compile(r'(?:src|href|data-src)="([^"]+)"')
    new_cache_pages = {}
    live_ctx = set(); live_content = set()
    for hp in html_files:
        rel = str(hp.relative_to(html_dir))
        raw = hp.read_bytes()
        sig = hashlib.sha1(raw).hexdigest()
        prev = cache.get("pages", {}).get(rel)
        name = route_name(rel)
        ctx_name = name.replace("/", "__") + ".json"
        content_name = name + ".html"
        if prev and prev.get("sig") == sig and prev.get("mode") == a.mode and (ctx_dir / ctx_name).exists() and (content_dir / content_name).exists():
            changed["pages_cached"] += 1
            tracked.append({"name": name, "title": prev["html_title"], "template": "templates/page.html"})
            search_entries.append(prev["search"])
            for rasset in prev.get("refs", []):
                referenced_assets.add(str(html_dir / rasset))
            new_cache_pages[rel] = prev
            live_ctx.add(ctx_name); live_content.add(content_name)
            continue
        changed["pages_extracted"] += 1
        p = extract_page(hp, html_dir, a.mode)
        if a.mode == "faithful":
            ctx = {
                "title": p["title"], "description": p["description"], "route": p["route"], "path": p["name"],
                "section": p["section"], "breadcrumbs": p["breadcrumbs"], "toc": p["toc"],
                "prev": p["prev"], "next": p["next"], "upstream_commit": UPSTREAM_COMMIT,
                "search_url": "/search.html", "body": p["body"],
            }
        else:
            ctx = {
                "t": p["title"], "d": p["description"], "r": p["route"], "sec": p["section"],
                "bc": p["breadcrumbs"], "toc": p["toc"],
                "pv": p["prev"], "nx": p["next"], "b": p["body"],
            }
        if write_if_changed(ctx_dir / ctx_name, json.dumps(ctx, ensure_ascii=False, separators=(",", ":"))):
            changed["ctx"] += 1
        if write_if_changed(content_dir / content_name, "<!-- Body HTML is rendered from the per-page extracted context. -->\n"):
            changed["content"] += 1
        tracked.append({"name": name, "title": p["html_title"], "template": "templates/page.html"})
        refs = []
        for m in asset_pattern.finditer(p["body"]):
            target = resolve_asset(p["rel"], m.group(1), html_dir)
            if target:
                referenced_assets.add(str(target))
                try: refs.append(str(target.relative_to(html_dir)))
                except ValueError: pass
        if a.mode == "faithful":
            search_entry = {"title": p["title"], "url": p["route"], "section": p["section"],
                            "headings": p["headings"][:16], "text": p["snippet"]}
        else:
            search_entry = [p["title"], p["route"], p["headings"][:12], p["snippet"][:900]]
        search_entries.append(search_entry)
        new_cache_pages[rel] = {"sig": sig, "mode": a.mode, "name": name, "html_title": p["html_title"],
                                "route": p["route"], "section": p["section"], "search": search_entry, "refs": refs}
        live_ctx.add(ctx_name); live_content.add(content_name)
    # prune stale generated pages
    for q in ctx_dir.glob("*.json"):
        if q.name not in live_ctx:
            q.unlink()
    for q in content_dir.glob("*.html"):
        if q.name not in live_content:
            q.unlink()
    out.mkdir(parents=True, exist_ok=True)
    try:
        write_if_changed(cache_path, json.dumps({"mode": a.mode, "pages": new_cache_pages}, ensure_ascii=False, separators=(",", ":")))
    except Exception:
        pass
    # write content/tracked for full (non-staging) prepare
    if not getattr(a, "staging", False):
        pass
    out.mkdir(parents=True, exist_ok=True)
    if write_if_changed(ROOT / ".nift" / "tracked.json", json.dumps({"tracked": tracked}, ensure_ascii=False, indent=2) + "\n"): changed["meta"] += 1
    routes_list = sorted(v["route"] for v in new_cache_pages.values())
    for fname, text in {
        "site.json": json.dumps(site, ensure_ascii=False, separators=(",", ":")),
        "search-entries.json": json.dumps(search_entries, ensure_ascii=False, separators=(",", ":")),
        "routes.json": json.dumps(routes_list, ensure_ascii=False, separators=(",", ":")),
        "stats.json": json.dumps({"pages": len(routes_list), "mode": a.mode, "upstream_commit": UPSTREAM_COMMIT}, indent=2) + "\n",
    }.items():
        if write_if_changed(out / fname, text): changed["meta"] += 1

    # assets
    copied = set()
    if a.mode == "faithful":
        for p in html_dir.rglob("*"):
            if p.is_dir(): continue
            rel = str(p.relative_to(html_dir))
            if rel.startswith(".doctrees/"): continue
            if p.suffix.lower() == ".html": continue
            copy_asset_file(p, html_dir, pub, copied)
    else:
        # agent: copy only files referenced by article HTML plus site favicon/logo as needed
        for target in sorted(referenced_assets):
            copy_asset_file(Path(target), html_dir, pub, copied)
        # also copy assets referenced from copied CSS files (url(...))
        for rel in list(copied):
            if rel.endswith(".css"):
                css = (html_dir / rel).read_text(errors="replace")
                for m in re.finditer(r'url\((["\']?)([^)"\']+)\1\)', css):
                    raw = m.group(2)
                    target = resolve_asset(rel, raw, html_dir)
                    if target: copy_asset_file(target, html_dir, pub, copied)
    rep = {"mode": a.mode, "pages": len(routes_list), "search_entries": len(search_entries),
           "assets_copied": len(copied), "changed": changed, "seconds": round(time.perf_counter() - t0, 3)}
    (out / "extract-report.json").write_text(json.dumps(rep, indent=2) + "\n")
    print(json.dumps(rep))


if __name__ == "__main__":
    main()
