(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const root = document.documentElement;
  const savedTheme = localStorage.getItem("fastf1-docs-theme");
  if (savedTheme) root.dataset.theme = savedTheme;
  $("#theme-toggle")?.addEventListener("click", () => {
    const current = root.dataset.theme === "dark" ? "dark" : root.dataset.theme === "light" ? "light" : (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    const next = current === "dark" ? "light" : "dark";
    root.dataset.theme = next; localStorage.setItem("fastf1-docs-theme", next);
  });
  $("#nav-toggle")?.addEventListener("click", () => document.body.classList.toggle("nav-open"));
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  let index = null, loading = null;
  const load = () => index ? Promise.resolve(index) : (loading ||= fetch("/search/index.json").then((r) => r.json()).then((d) => (index = d)));
  function search(q) {
    q = q.trim().toLowerCase();
    if (!q) return [];
    const tokens = q.split(/\s+/), out = [];
    for (const e of index || []) {
      const hay = `${e[0]} ${(e[2] || []).join(" ")} ${e[3] || ""}`.toLowerCase();
      if (!tokens.every((t) => hay.includes(t))) continue;
      let score = 0, title = e[0].toLowerCase();
      if (title === q) score += 100;
      if (title.includes(q)) score += 40;
      for (const h of e[2] || []) if (h.toLowerCase().includes(q)) score += 12;
      for (const t of tokens) { if (title.includes(t)) score += 8; if (hay.includes(t)) score += 1; }
      out.push([score, e]);
    }
    return out.sort((a, b) => b[0] - a[0] || a[1][0].localeCompare(b[1][0])).slice(0, 40).map((x) => x[1]);
  }
  function render(container, statusEl, q, compactMode) {
    if (!container) return;
    const rows = search(q);
    if (!q.trim()) { if (statusEl) statusEl.textContent = `Indexed ${(index || []).length} documentation pages. Type to search.`; container.innerHTML = ""; return; }
    if (statusEl) statusEl.textContent = `${rows.length} result${rows.length === 1 ? "" : "s"} for “${q.trim()}”`;
    container.innerHTML = rows.length ? rows.map((e) => `<a href="${esc(e[1])}"><span class="sr-title">${esc(e[0])}</span>${compactMode ? "" : ""}<p>${esc((e[3] || "").slice(0, 160))}${(e[3] || "").length > 160 ? "…" : ""}</p></a>`).join("") : `<p class="muted">No matching documentation pages.</p>`;
  }
  const dialog = $("#search-dialog"), input = $("#search-input"), results = $("#search-results"), statusEl = $("#search-status");
  async function open() { if (!dialog) return; dialog.hidden = false; input?.focus(); await load(); render(results, statusEl, input?.value || "", true); }
  const close = () => { if (dialog) dialog.hidden = true; };
  $("#search-open")?.addEventListener("click", open);
  $("#search-close")?.addEventListener("click", close);
  dialog?.addEventListener("click", (e) => { if (e.target === dialog) close(); });
  let timer;
  input?.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => load().then(() => render(results, statusEl, input.value, true)), 70); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && !["INPUT", "TEXTAREA"].includes(document.activeElement?.tagName)) { e.preventDefault(); open(); }
    if (e.key === "Escape") close();
  });
  const pageInput = $("#page-search");
  if (pageInput) {
    const pr = $("#page-search-results"), ps = $("#page-search-status");
    const params = new URLSearchParams(location.search);
    if (params.get("q")) pageInput.value = params.get("q");
    load().then(() => render(pr, ps, pageInput.value, true));
    pageInput.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => load().then(() => render(pr, ps, pageInput.value, true)), 70); });
  }
})();
