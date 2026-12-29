#!/usr/bin/env python3
"""Sphinx extension: export Nift page contexts directly during a Sphinx build.

The standard Sphinx HTML build remains the source of truth for autodoc,
gallery execution, syntax highlighting and cross-references. Instead of
scraping the resulting HTML with BeautifulSoup, this extension captures each
page's already-rendered body in the `html-page-context` event, derives
metadata from the doctree/context, and writes the Nift contexts, registry,
search index and assets as build-finished output.
"""
from __future__ import annotations
import html
import json
import os
import re
import shutil
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote

from docutils import nodes

TOP_SECTIONS = [
    ("getting_started", "Getting Started", "getting_started/index"),
    ("gen_modules", "Examples Gallery", "gen_modules/examples_gallery/index"),
    ("api_reference", "API Reference", "api_reference/index"),
    ("data_reference", "Data Reference", "data_reference/index"),
    ("changelog", "Release Notes", "changelog/index"),
    ("contributing", "Contributing", "contributing/index"),
]
UPSTREAM_COMMIT = "07d83bdc2676a75064da77ba6c3f185a9014fcbf"
BASE_URL = "https://nift-experiments.github.io/fastf1-docs"
SECTION_KEYS = {s[0] for s in TOP_SECTIONS}
SEARCH_BODY = '<section id="search-heading"><h1>Search</h1><p>Search the FastF1 documentation.</p></section>\n'
ARTICLE_RE = re.compile(r'<article[^>]*class="[^"]*\bbd-article\b[^"]*"[^>]*>(.*?)</article>', re.S)
TAG_RE = re.compile(r"<[^>]+>")
ASSET_RE = re.compile(r'(?:src|href|data-src)="([^"]+)"')
CSS_URL_RE = re.compile(r'url\((["\']?)([^)"\']+)\1\)')
SUMMARY_RE = re.compile(r"<summary(?P<attrs>[^>]*)>(?P<inner>.*?)</summary>", re.S | re.I)
HREF_RE = re.compile(r'(?P<prefix>\bhref=")(?P<url>[^"]*)(?P<suffix>")', re.I)

FRAGMENT_ALIASES = {
    "/api_reference/api_autogen/fastf1.ergast.interface.ErgastMultiResponse.html": {
        "fastf1.ergast.ErgastMultiResponse": "fastf1.ergast.interface.ErgastMultiResponse",
    },
    "/api_reference/api_autogen/fastf1.ergast.interface.ErgastRawResponse.html": {
        "fastf1.ergast.ErgastRawResponse": "fastf1.ergast.interface.ErgastRawResponse",
    },
    "/api_reference/api_autogen/fastf1.ergast.interface.ErgastResponseMixin.html": {
        "fastf1.ergast.ErgastResponseMixin": "fastf1.ergast.interface.ErgastResponseMixin",
        "fastf1.ergast.ErgastResponseMixin.get_next_result_page": "fastf1.ergast.interface.ErgastResponseMixin.get_next_result_page",
        "fastf1.ergast.ErgastResponseMixin.get_prev_result_page": "fastf1.ergast.interface.ErgastResponseMixin.get_prev_result_page",
    },
    "/api_reference/api_autogen/fastf1.ergast.interface.ErgastResultFrame.html": {
        "fastf1.ergast.ErgastResultFrame": "fastf1.ergast.interface.ErgastResultFrame",
    },
    "/api_reference/api_autogen/fastf1.ergast.interface.ErgastSimpleResponse.html": {
        "fastf1.ergast.ErgastSimpleResponse": "fastf1.ergast.interface.ErgastSimpleResponse",
    },
    "/api_reference/api_autogen/fastf1.get_event.html": {
        "fastf1.events.get_event": "fastf1.get_event",
    },
    "/api_reference/api_autogen/fastf1.get_event_schedule.html": {
        "fastf1.events.get_event_schedule": "fastf1.get_event_schedule",
    },
    "/api_reference/api_autogen/fastf1.get_events_remaining.html": {
        "fastf1.events.get_events_remaining": "fastf1.get_events_remaining",
    },
    "/api_reference/api_autogen/fastf1.get_session.html": {
        "fastf1.events.get_session": "fastf1.get_session",
    },
    "/api_reference/api_autogen/fastf1.get_testing_event.html": {
        "fastf1.events.get_testing_event": "fastf1.get_testing_event",
    },
    "/api_reference/api_autogen/fastf1.get_testing_session.html": {
        "fastf1.events.get_testing_session": "fastf1.get_testing_session",
    },
    "/api_reference/legacy/f1_api.html": {
        "fastf1._api.make_path": "fastf1.api.make_path",
        "fastf1._api.timing_data": "fastf1.api.timing_data",
        "fastf1._api.timing_app_data": "fastf1.api.timing_app_data",
        "fastf1._api.car_data": "fastf1.api.car_data",
        "fastf1._api.position_data": "fastf1.api.position_data",
        "fastf1._api.track_status_data": "fastf1.api.track_status_data",
        "fastf1._api.session_status_data": "fastf1.api.session_status_data",
        "fastf1._api.race_control_messages": "fastf1.api.race_control_messages",
        "fastf1._api.lap_count": "fastf1.api.lap_count",
        "fastf1._api.driver_info": "fastf1.api.driver_info",
        "fastf1._api.weather_data": "fastf1.api.weather_data",
        "fastf1._api.fetch_page": "fastf1.api.fetch_page",
        "fastf1._api.parse": "fastf1.api.parse",
    },
    "/api_reference/logging.html": {
        "fastf1.LoggingManager": "fastf1.logger.LoggingManager",
        "fastf1.LoggingManager.get_child": "fastf1.logger.LoggingManager.get_child",
        "fastf1.LoggingManager.set_level": "fastf1.logger.LoggingManager.set_level",
    },
    "/contributing/contributing.html": {
        "request-a-new-feature": "requesting-a-new-feature",
    },
}


def _setup(app):
    app.add_config_value("nift_root", "", "html")
    app.add_config_value("nift_mode", "faithful", "html")
    app.add_config_value("nift_out", "", "html")
    app.connect("html-page-context", _on_page)
    app.connect("build-finished", _on_finish)


def setup(app):
    _setup(app)
    return {"version": "1.0", "parallel_read_safe": True, "parallel_write_safe": False}


def _strip(s: str) -> str:
    return html.unescape(TAG_RE.sub("", s or "")).replace("¶", "").strip()


def _extract_article(body: str) -> str:
    m = ARTICLE_RE.search(body or "")
    return m.group(1) if m else (body or "")


def _ensure_summary_names(body: str) -> str:
    def repl(m):
        attrs, inner = m.group("attrs"), m.group("inner")
        visible = html.unescape(TAG_RE.sub("", inner)).strip()
        if visible or re.search(r"\baria-label(?:ledby)?\s*=", attrs, re.I):
            return m.group(0)
        return f'<summary{attrs} aria-label="Toggle details">{inner}</summary>'
    return SUMMARY_RE.sub(repl, body)


def _fix_fragment_links(body: str, rel: str) -> str:
    if not body or "#" not in body:
        return body

    def repl(m):
        raw = m.group("url")
        if not raw or raw.startswith(("http://", "https://", "mailto:", "tel:", "javascript:", "data:")):
            return m.group(0)
        u = urlsplit(raw)
        if not u.fragment:
            return m.group(0)
        target = urljoin(_route(rel), unquote(u.path)) if u.path else _route(rel)
        target = target.split("#", 1)[0].split("?", 1)[0]
        if target.endswith("/"):
            target += "index.html"
        aliases = FRAGMENT_ALIASES.get(target)
        frag = unquote(u.fragment)
        if not aliases or frag not in aliases:
            return m.group(0)
        base = raw.split("#", 1)[0]
        return m.group("prefix") + base + "#" + aliases[frag] + m.group("suffix")

    return HREF_RE.sub(repl, body)


def _route(rel: str) -> str:
    return "/" if rel == "index.html" else "/" + rel


def _section(rel: str) -> str:
    first = rel.split("/", 1)[0] if "/" in rel else ""
    if first in SECTION_KEYS:
        return first
    return "api_reference" if first == "_modules" else ""


def _abs_href(base_rel: str, href: str) -> str:
    if not href or href.startswith(("http://", "https://", "mailto:", "tel:", "#", "data:", "javascript:")):
        return href
    base_dir = base_rel.rsplit("/", 1)[0] + "/" if "/" in base_rel else ""
    return urljoin("/" + base_dir, href)


def _write_if_changed(path: Path, data) -> bool:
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


def _state(app):
    if hasattr(app, "_nift_export_state"):
        return app._nift_export_state
    root = Path(app.config.nift_root or os.getcwd()).resolve()
    out = Path(app.config.nift_out or (root / "generated")).resolve()
    out.mkdir(parents=True, exist_ok=True)
    mode = app.config.nift_mode
    cache_path = out / "nift-export-pages.json"
    cache = {"mode": mode, "pages": {}}
    try:
        old = json.loads(cache_path.read_text())
        if old.get("mode") == mode:
            cache = old
    except Exception:
        pass
    st = {"root": root, "out": out, "mode": mode, "cache": cache, "cache_path": cache_path,
          "events": 0, "extracted": 0, "cached": 0, "changed": {"ctx": 0, "content": 0, "meta": 0},
          "live": set(), "t0": time.perf_counter(), "refs": {}}
    app._nift_export_state = st
    return st


def _search_entry(mode, title, route, section, headings, text):
    if mode == "faithful":
        return {"title": title, "url": route, "section": section, "headings": headings[:16], "text": text[:1600]}
    return [title, route, headings[:12], text[:900]]


def _write_page(st, rel: str, title: str, route: str, section: str, body: str, toc, prev, next_, headings, text, refs):
    name = rel[:-5]
    ctx_name = name.replace("/", "__") + ".json"
    content_name = name + ".html"
    if st["mode"] == "faithful":
        ctx = {"title": title, "description": f"{title} — FastF1 documentation (Nift migration experiment).",
               "route": route, "path": name, "section": section, "breadcrumbs": [["Home", "/"]], "toc": toc,
               "prev": prev, "next": next_, "upstream_commit": UPSTREAM_COMMIT,
               "search_url": "/search.html", "body": body}
    else:
        ctx = {"t": title, "d": f"{title} — FastF1 documentation (Nift migration experiment).", "r": route,
               "sec": section, "bc": [["Home", "/"]], "toc": toc, "pv": prev, "nx": next_, "b": body}
    if _write_if_changed(st["out"] / "ctx" / ctx_name, json.dumps(ctx, ensure_ascii=False, separators=(",", ":"))):
        st["changed"]["ctx"] += 1
    if _write_if_changed(st["root"] / "content" / content_name,
                         "<!-- Body HTML is rendered from the per-page extracted context. -->\n"):
        st["changed"]["content"] += 1
    st["live"].add((ctx_name, content_name))
    entry = _search_entry(st["mode"], title, route, section, headings, text)
    st["cache"]["pages"][rel] = {"rel": rel, "name": name, "title": title, "route": route,
                                 "section": section, "headings": headings, "text": text,
                                 "search": entry, "refs": refs}


def _abs_link(rel: str, item):
    if not item:
        return None
    link = item.get("link") or item.get("url") or ""
    title = item.get("title") or ""
    if isinstance(title, str) and "<" in title:
        title = _strip(title)
    return [title, _abs_href(rel, link)]


def _toc_pairs(toc_html: str):
    out = []
    if not toc_html:
        return out
    for m in re.finditer(r'<a[^>]*href="#([^"]+)"[^>]*>(.*?)</a>', toc_html, re.S):
        out.append([m.group(1), _strip(m.group(2))])
    return out


def _on_page(app, pagename, templatename, context, doctree):
    st = _state(app)
    st["events"] += 1
    rel = pagename + ".html"
    # genindex, py-modindex and search are generated pages; handle them at build-finished.
    if pagename in ("genindex", "py-modindex", "search"):
        return
    body = _extract_article(context.get("body") or "")
    if not body:
        return
    if st["mode"] == "agent":
        body = _ensure_summary_names(body)
    body = _fix_fragment_links(body, rel)
    title = _strip(context.get("title") or "") or _strip(pagename.rsplit("/", 1)[-1])
    route = _route(rel)
    section = _section(rel)
    toc = _toc_pairs(context.get("toc") or "")
    prev = _abs_link(rel, context.get("prev"))
    next_ = _abs_link(rel, context.get("next"))
    headings = []
    text = ""
    if doctree is not None:
        try:
            for node in doctree.findall(nodes.title):
                t = re.sub(r"\s+", " ", node.astext()).replace("¶", "").strip()
                if t:
                    headings.append(t)
            text = re.sub(r"\s+", " ", doctree.astext()).strip()
        except Exception:
            headings = [_strip(m.group(1)) for m in re.finditer(r"<h[1-4][^>]*>(.*?)</h[1-4]>", body, re.S)]
            text = re.sub(r"\s+", " ", _strip(body))
    if not text:
        headings = [_strip(m.group(1)) for m in re.finditer(r"<h[1-4][^>]*>(.*?)</h[1-4]>", body, re.S)]
        text = re.sub(r"\s+", " ", _strip(body))
    refs = []
    for m in ASSET_RE.finditer(body):
        raw = m.group(1)
        if raw and not raw.startswith(("http://", "https://", "data:", "#", "mailto:", "javascript:")):
            href = _abs_href(rel, raw)
            refs.append(urlsplit(href).path.lstrip("/"))
    _write_page(st, rel, title, route, section, body, toc, prev, next_, headings, text, refs)


def _fallback_page(rel: str, html_dir: Path, mode: str):
    if rel == "search.html":
        body = SEARCH_BODY
        title = "Search"
    else:
        raw = (html_dir / rel).read_text(encoding="utf-8", errors="replace")
        m = ARTICLE_RE.search(raw)
        body = m.group(1) if m else ""
        hm = re.search(r"<h1[^>]*>(.*?)</h1>", body or raw, re.S)
        title = _strip(hm.group(1)) if hm else rel[:-5].rsplit("/", 1)[-1]
    if mode == "agent":
        body = _ensure_summary_names(body)
    body = _fix_fragment_links(body, rel)
    route = _route(rel)
    section = _section(rel)
    headings = [_strip(m.group(1)) for m in re.finditer(r"<h[1-4][^>]*>(.*?)</h[1-4]>", body, re.S)]
    text = re.sub(r"\s+", " ", _strip(body))
    return title, route, section, body, [], None, None, headings, text


def _copy_asset(src: Path, html_dir: Path, pub: Path, copied: set) -> int:
    try:
        rel = str(src.relative_to(html_dir))
    except ValueError:
        return 0
    if rel in copied:
        return 0
    copied.add(rel)
    dst = pub / rel
    try:
        st = src.stat()
        if dst.exists():
            dt = dst.stat()
            if dt.st_size == st.st_size and dt.st_mtime_ns == st.st_mtime_ns:
                return 0
    except OSError:
        pass
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return 1


def _copy_assets(st, app, html_dir: Path):
    pub = st["root"] / "public"
    copied = set()
    n = 0
    if st["mode"] == "faithful":
        for p in html_dir.rglob("*"):
            if p.is_dir():
                continue
            rel = str(p.relative_to(html_dir))
            if rel.startswith(".doctrees/") or p.suffix.lower() == ".html":
                continue
            n += _copy_asset(p, html_dir, pub, copied)
    else:
        refs = []
        for meta in st["cache"]["pages"].values():
            refs.extend(meta.get("refs") or [])
        for rel in refs:
            target = html_dir / rel
            if target.is_file():
                n += _copy_asset(target, html_dir, pub, copied)
        for rel in list(copied):
            if rel.endswith(".css"):
                css = (html_dir / rel).read_text(errors="replace")
                for m in CSS_URL_RE.finditer(css):
                    raw = m.group(2)
                    if raw.startswith(("data:", "http://", "https://", "#")):
                        continue
                    parent = rel.rsplit("/", 1)[0] + "/" if "/" in rel else ""
                    target = (html_dir / urlsplit(urljoin(parent, raw)).path.lstrip("/"))
                    if target.is_file():
                        n += _copy_asset(target, html_dir, pub, copied)
    return n


def _site_json(app, st):
    def rec(doc):
        out = []
        for child in app.env.toctree_includes.get(doc, []):
            title = app.env.titles.get(child)
            label = title.astext() if title is not None else child
            out.append({"label": label, "url": _route(child + ".html"), "children": rec(child)})
        return out
    sections = [{"key": k, "label": label, "url": _route(idx + ".html"), "index": idx} for k, label, idx in TOP_SECTIONS]
    subtrees = {k: rec(idx) for k, _, idx in TOP_SECTIONS}
    site = {"title": "FastF1", "tagline": "Formula 1 data analysis documentation",
            "version": "0.1.0.dev1+unknown", "upstream_commit": UPSTREAM_COMMIT,
            "upstream_repo": "https://github.com/theOehrly/Fast-F1",
            "license": "MIT", "base_url": BASE_URL, "nift_version": "4.24.0", "mode": st["mode"],
            "sections": sections, "subtrees": subtrees}
    if st["mode"] == "agent":
        def ctree(items):
            return [[it["label"], it["url"], ctree(it.get("children") or [])] for it in items]
        site = {"t": "FastF1", "tag": "Formula 1 data analysis documentation", "v": site["version"],
                "c": UPSTREAM_COMMIT, "repo": site["upstream_repo"], "lic": "MIT", "base": BASE_URL, "m": st["mode"],
                "sec": [[s["key"], s["label"], s["url"]] for s in sections],
                "tree": {k: ctree(v) for k, v in subtrees.items()}}
    return site


def _on_finish(app, exception):
    if exception:
        return
    st = _state(app)
    root, out, mode = st["root"], st["out"], st["mode"]
    html_dir = Path(app.builder.outdir).resolve()
    # Handle generated pages (search, indices and viewcode module sources).
    special_rels = {"search.html", "genindex.html", "py-modindex.html"}
    for p in html_dir.rglob("*.html"):
        rel = str(p.relative_to(html_dir))
        if rel.startswith("_modules/"):
            special_rels.add(rel)
    for rel in sorted(special_rels):
        if not (html_dir / rel).is_file():
            continue
        title, route, section, body, toc, prev, next_, headings, text = _fallback_page(rel, html_dir, mode)
        refs = [urlsplit(_abs_href(rel, m.group(1))).path.lstrip("/") for m in ASSET_RE.finditer(body)
                if m.group(1) and not m.group(1).startswith(("http://", "https://", "data:", "#", "mailto:", "javascript:"))]
        _write_page(st, rel, title, route, section, body, toc, prev, next_, headings, text, refs)
        st["extracted"] += 1
    # Completeness guard: any upstream page without a context falls back to its HTML.
    rels = sorted(str(p.relative_to(html_dir)) for p in html_dir.rglob("*.html")
                  if not str(p.relative_to(html_dir)).startswith(("_static/", ".doctrees/")))
    for rel in rels:
        if rel not in st["cache"]["pages"]:
            title, route, section, body, toc, prev, next_, headings, text = _fallback_page(rel, html_dir, mode)
            refs = [urlsplit(_abs_href(rel, m.group(1))).path.lstrip("/") for m in ASSET_RE.finditer(body)
                    if m.group(1) and not m.group(1).startswith(("http://", "https://", "data:", "#", "mailto:", "javascript:"))]
            _write_page(st, rel, title, route, section, body, toc, prev, next_, headings, text, refs)
            st["extracted"] += 1
    pages = st["cache"]["pages"]
    # drop stale pages
    for rel in list(pages):
        if rel not in rels:
            pages.pop(rel, None)
    keep_ctx = {pages[r]["name"].replace("/", "__") + ".json" for r in rels if r in pages}
    keep_content = {pages[r]["name"] + ".html" for r in rels if r in pages}
    for q in (out / "ctx").glob("*.json"):
        if q.name not in keep_ctx:
            q.unlink()
    for q in (root / "content").glob("*.html"):
        if q.name not in keep_content:
            q.unlink()
    _write_if_changed(st["cache_path"], json.dumps(st["cache"], ensure_ascii=False, separators=(",", ":")))
    tracked = [{"name": pages[r]["name"], "title": pages[r]["title"], "template": "templates/page.html"} for r in rels if r in pages]
    if _write_if_changed(root / ".nift" / "tracked.json",
                         json.dumps({"tracked": tracked}, ensure_ascii=False, indent=2) + "\n"):
        st["changed"]["meta"] += 1
    search_entries = [pages[r]["search"] for r in rels if r in pages]
    routes = sorted(pages[r]["route"] for r in rels if r in pages)
    site = _site_json(app, st)
    for fname, text in {
        "site.json": json.dumps(site, ensure_ascii=False, separators=(",", ":")),
        "search-entries.json": json.dumps(search_entries, ensure_ascii=False, separators=(",", ":")),
        "routes.json": json.dumps(routes, ensure_ascii=False, separators=(",", ":")),
        "stats.json": json.dumps({"pages": len(routes), "mode": mode, "upstream_commit": UPSTREAM_COMMIT}, indent=2) + "\n",
    }.items():
        if _write_if_changed(out / fname, text):
            st["changed"]["meta"] += 1
    assets = _copy_assets(st, app, html_dir)
    total = len(rels)
    st["extracted"] = max(st["extracted"], total - st["cached"])
    st["cached"] = max(0, total - st["extracted"])
    rep = {"mode": mode, "pages": total, "search_entries": len(search_entries),
           "assets_copied": assets, "changed": st["changed"], "events": st["events"],
           "pages_extracted": st["extracted"], "pages_cached": st["cached"],
           "seconds": round(time.perf_counter() - st["t0"], 3)}
    (out / "extract-report.json").write_text(json.dumps(rep, indent=2) + "\n")
    print("NIFT_EXPORT " + json.dumps(rep))
