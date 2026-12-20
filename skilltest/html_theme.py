"""Shared look and helpers for every Tameshi HTML report.

A report supplies only its data and a small script that builds its sections.
Change the look here once and all reports follow.
"""

import html
import json

THEME_CSS = r"""
:root{
  color-scheme:dark;
  --bg:#0d1117;--panel:#161b22;--ink:#e6edf7;--mute:#8b96ab;--rule:#262f3f;
  --blue:#4c8dff;--blue2:#1f4fbf;--good:#3fb950;--warn:#e3b341;--bad:#f85149;
  --c-baseline:#8b96ab;--c-skill:#4c8dff;--c-control:#c084fc;
  --mono:ui-monospace,"SF Mono","JetBrains Mono",Menlo,Consolas,"Liberation Mono",monospace;
}
:root[data-theme="light"]{
  color-scheme:light;
  --bg:#ffffff;--panel:#f6f8fa;--ink:#1f2328;--mute:#59636e;--rule:#d0d7de;
  --blue:#1f5fd6;--blue2:#9db8ee;--good:#1a7f37;--warn:#9a6700;--bad:#cf222e;
  --c-baseline:#59636e;--c-skill:#1f5fd6;--c-control:#8250df;
}
*{box-sizing:border-box}
[hidden]{display:none!important}
html{background:var(--bg);scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:13px/1.55 var(--mono);
  -webkit-font-smoothing:antialiased}
::selection{background:var(--blue);color:#fff}
.wrap{max-width:1100px;margin:0 auto;padding:0 20px}
.mute{color:var(--mute)}
a{color:var(--blue)}

/* header */
.top{position:sticky;top:0;z-index:20;background:var(--bg);border-bottom:1px solid var(--rule)}
.bar-row{display:flex;align-items:center;justify-content:space-between;gap:14px;padding:10px 0;flex-wrap:wrap}
.cmd{overflow-wrap:anywhere}
.cmd .p{color:var(--good);font-weight:700;margin-right:8px}
.cmd .n{color:var(--blue);font-weight:700}
.actions{display:flex;gap:6px}
.btn{font:inherit;font-size:12px;padding:4px 10px;background:transparent;color:var(--ink);
  border:1px solid var(--rule);border-radius:4px;cursor:pointer}
.btn:hover{border-color:var(--blue);color:var(--blue)}
.btn:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible,
th button:focus-visible,tr.run:focus-visible,.nav a:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
.nav{display:flex;gap:18px;overflow-x:auto;padding:0 0 8px}
.nav a{color:var(--mute);text-decoration:none;white-space:nowrap}
.nav a:hover{color:var(--blue)}

/* summary */
.hero{padding:26px 0 8px}
.summary{font-size:15px;line-height:1.7}
.summary .ok{color:var(--good)}.summary .no{color:var(--bad)}.summary .wn{color:var(--warn)}
.summary b{font-weight:700}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1px;
  background:var(--rule);border:1px solid var(--rule);margin:18px 0 6px}
.stat{background:var(--bg);padding:10px 12px;min-width:0}
.stat .l{color:var(--mute);font-size:11px;text-transform:uppercase;letter-spacing:.08em}
.stat .v{font-size:20px;font-weight:700;overflow-wrap:anywhere}
.stat .s{color:var(--mute);font-size:11px}
.stat.good .v{color:var(--good)}.stat.warn .v{color:var(--warn)}.stat.bad .v{color:var(--bad)}

/* sections */
.sec{padding-top:34px;scroll-margin-top:84px}
.sec h2{margin:0 0 4px;font-size:14px;color:var(--blue);display:flex;gap:10px;align-items:baseline}
.sec h2::before{content:"##";color:var(--mute)}
.anchor{color:var(--mute);text-decoration:none;opacity:0}
.sec h2:hover .anchor,.anchor:focus-visible{opacity:1}
.cap{margin:0 0 12px;color:var(--mute)}
.note{color:var(--mute);padding:8px 0}

/* bars */
.tb{white-space:pre;letter-spacing:0}
.tb .on{color:var(--blue)}.tb .off{color:var(--rule)}
.tb.good .on{color:var(--good)}.tb.warn .on{color:var(--warn)}.tb.bad .on{color:var(--bad)}
.rows{display:grid;gap:6px}
.row{display:grid;grid-template-columns:minmax(110px,200px) auto 1fr;gap:14px;align-items:center}
.row .name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.row .num{color:var(--mute)}
.tag::before{content:"\25A0";margin-right:6px;color:var(--chip,var(--mute))}
.tag{font-weight:700}
.ok{color:var(--good)}.no{color:var(--bad)}.wn{color:var(--warn)}
.badge{font-weight:700}
.badge::before{content:"\25CF";margin-right:6px}

/* tables */
.toolbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0 12px}
input[type=search],select{font:inherit;font-size:12px;padding:5px 9px;background:var(--panel);color:var(--ink);
  border:1px solid var(--rule);border-radius:4px}
input[type=search]{flex:1 1 220px;min-width:180px}
.toolbar .count{margin-left:auto;color:var(--mute)}
.scroll{overflow-x:auto}
table.tbl{width:100%;border-collapse:collapse;min-width:640px}
table.tbl th{text-align:left;padding:0;border-bottom:1px solid var(--rule);color:var(--mute);
  font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.08em}
table.tbl th button{all:unset;box-sizing:border-box;display:block;width:100%;padding:7px 12px 7px 0;
  cursor:pointer;white-space:nowrap}
table.tbl th button:hover{color:var(--blue)}
table.tbl td{padding:7px 12px 7px 0;border-bottom:1px solid var(--rule);vertical-align:top}
td.n,th.n{text-align:right}
tr.run{cursor:pointer}
tr.run:hover td{background:var(--panel)}
tr.run[aria-expanded="true"] td{background:var(--panel)}
.caret{display:inline-block;width:14px;color:var(--mute)}
tr[aria-expanded="true"] .caret{color:var(--blue)}
tr.detail>td{background:var(--panel);padding:14px 16px 18px;border-bottom:1px solid var(--rule)}
.more{display:block;margin:14px auto}

/* folds, code, key-values */
details.fold{border:1px solid var(--rule);border-radius:4px;margin:8px 0;background:var(--bg)}
details.fold>summary{cursor:pointer;padding:7px 10px;list-style:none;display:flex;gap:8px;align-items:center}
details.fold>summary::-webkit-details-marker{display:none}
details.fold>summary::before{content:"\25B8";color:var(--mute)}
details.fold[open]>summary::before{content:"\25BE";color:var(--blue)}
details.fold>summary .meta{margin-left:auto;color:var(--mute)}
details.fold>.body{padding:0 10px 10px}
.codewrap{position:relative}
.codewrap .btn{position:absolute;top:6px;right:6px;background:var(--bg)}
pre.code{margin:0;padding:12px 14px;background:var(--panel);border-left:3px solid var(--blue);
  white-space:pre-wrap;overflow-wrap:anywhere;max-height:460px;overflow:auto;font:inherit;font-size:12px}
pre.code.err{border-left-color:var(--bad);color:var(--bad)}
dl.kv{display:grid;grid-template-columns:minmax(120px,max-content) 1fr;gap:4px 20px;margin:0}
dl.kv dt{color:var(--mute)}
dl.kv dd{margin:0;overflow-wrap:anywhere;min-width:0}
dl.kv dl.kv{padding-left:12px;border-left:1px solid var(--rule)}
ul.plain{margin:0;padding-left:18px}
ul.files{margin:0;padding:10px 10px 10px 28px;background:var(--panel);border-left:3px solid var(--blue);
  max-height:300px;overflow:auto}
.stack>*+*{margin-top:12px}

@media (max-width:700px){
  .wrap{padding:0 12px}
  .row{grid-template-columns:90px auto 1fr;gap:8px}
  .summary{font-size:14px}
}
@media print{
  .top{position:static}.actions,.toolbar,.more,.nav{display:none!important}
  .anchor{display:none}
  :root{--bg:#fff;--panel:#f6f8fa;--ink:#000;--rule:#ccc}
}
"""

THEME_JS = r"""
"use strict";
const PAYLOAD = JSON.parse(document.getElementById("report-data").textContent);
const META = PAYLOAD.meta || {};
const data = PAYLOAD.data;
const $ = (s, r = document) => r.querySelector(s);

/* DOM helper: text only, never innerHTML */
function h(tag, props, ...kids) {
  const n = document.createElement(tag);
  if (props) for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k === "class") n.className = v;
    else if (k === "text") n.textContent = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid == null || kid === false) continue;
    n.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return n;
}

/* formatting */
const NA = "\u2014";
const num = v => (typeof v === "number" && isFinite(v) ? v : null);
const obj = v => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const fmtInt = n => (num(n) === null ? NA : n.toLocaleString());
const fmtTok = n => {
  if (num(n) === null) return NA;
  const a = Math.abs(n);
  if (a >= 1e9) return (n / 1e9).toFixed(1) + "B";
  if (a >= 1e6) return (n / 1e6).toFixed(1) + "M";
  if (a >= 1e3) return (n / 1e3).toFixed(1) + "K";
  return String(Math.round(n));
};
const fmtPct = (a, b) => (b ? (100 * a / b).toFixed(1) + "%" : NA);
const fmtDur = s => {
  if (num(s) === null) return NA;
  if (s < 1) return Math.round(s * 1000) + "ms";
  if (s < 60) return s.toFixed(2) + "s";
  const t = Math.round(s);
  return Math.floor(t / 60) + "m" + String(t % 60).padStart(2, "0") + "s";
};
const fmtDate = v => {
  if (!v) return NA;
  const d = new Date(v);
  return isNaN(d) ? String(v) : d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
};
const rateCls = (a, b) => (!b ? "" : a / b >= 0.8 ? "good" : a / b >= 0.5 ? "warn" : "bad");

/* components */
function tbar(value, max, cls, width) {
  width = width || 24;
  let f = max > 0 ? Math.round(width * Math.max(0, Math.min(1, value / max))) : 0;
  if (value > 0 && f < 1) f = 1;
  return h("span", { class: "tb " + (cls || "") },
    h("span", { class: "on", text: "\u2588".repeat(f) }),
    h("span", { class: "off", text: "\u2591".repeat(width - f) }));
}
function rows(entries) {
  if (!entries.length) return note("Nothing recorded.");
  const max = Math.max(...entries.map(e => e[1]));
  return h("div", { class: "rows" }, entries.map(([name, value, label, cls]) =>
    h("div", { class: "row" },
      typeof name === "string" ? h("div", { class: "name", title: name, text: name }) : h("div", null, name),
      tbar(value, max, cls),
      h("div", { class: "num", text: label }))));
}
const note = t => h("div", { class: "note", text: t });
const CONDS = ["baseline", "skill", "control"];
function tag(c) {
  const s = h("span", { class: "tag", text: c || "unknown" });
  s.style.setProperty("--chip", `var(--c-${CONDS.includes(c) ? c : "baseline"})`);
  return s;
}
const badge = (ok, yes, no) => h("span", { class: "badge " + (ok ? "ok" : "no"), text: ok ? (yes || "PASS") : (no || "FAIL") });

function stats(items) {
  return h("div", { class: "stats" }, items.map(([l, v, s, c]) =>
    h("div", { class: "stat " + (c || "") },
      h("div", { class: "l", text: l }), h("div", { class: "v", text: v }),
      s ? h("div", { class: "s", text: s }) : null)));
}
function kv(pairs) {
  return h("dl", { class: "kv" }, pairs.map(([k, v]) =>
    [h("dt", { text: k }), h("dd", null, v && v.nodeType ? v : String(v))]));
}
function tree(v, depth = 0) {
  if (v === null || v === undefined) return h("span", { class: "mute", text: "none" });
  if (typeof v !== "object") return h("span", { text: String(v) });
  const entries = Array.isArray(v) ? v.map((x, i) => [i, x]) : Object.entries(v);
  if (!entries.length) return h("span", { class: "mute", text: Array.isArray(v) ? "empty list" : "empty" });
  if (depth >= 3) return code(JSON.stringify(v, null, 2));
  if (Array.isArray(v) && v.every(x => x === null || typeof x !== "object"))
    return h("ul", { class: "plain" }, v.map(x => h("li", { text: String(x) })));
  return h("dl", { class: "kv" },
    entries.map(([k, x]) => [h("dt", { text: String(k) }), h("dd", null, tree(x, depth + 1))]));
}
function copyButton(getText) {
  const b = h("button", { class: "btn", type: "button", text: "copy" });
  b.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(getText()); b.textContent = "copied"; }
    catch { b.textContent = "failed"; }
    setTimeout(() => (b.textContent = "copy"), 1400);
  });
  return b;
}
function code(text, err) {
  return h("div", { class: "codewrap" }, copyButton(() => text),
    h("pre", { class: "code" + (err ? " err" : ""), text }));
}
function fold(title, content, opts) {
  opts = opts || {};
  return h("details", { class: "fold", open: opts.open }, h("summary", null, title,
    opts.meta ? h("span", { class: "meta", text: opts.meta }) : null), h("div", { class: "body" }, content));
}
function section(id, title, caption, ...body) {
  return h("section", { id, class: "sec", "data-title": title },
    h("h2", null, title, h("a", { class: "anchor", href: "#" + id, "aria-label": "Link to " + title, text: "#" })),
    caption ? h("p", { class: "cap", text: caption }) : null, ...body);
}
function mount(summaryNodes, sectionNodes) {
  $("#summary").replaceChildren(...summaryNodes);
  const nav = $("#nav"), main = $("#sections");
  for (const s of sectionNodes) {
    main.append(s);
    nav.append(h("a", { href: "#" + s.id, text: s.dataset.title }));
  }
  if (location.hash) {
    const t = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (t) t.scrollIntoView();
  }
}

/* chrome: command line, theme, download, shortcuts, print */
(function chrome() {
  document.title = META.title || document.title;
  const cmd = $("#cmd");
  cmd.append(h("span", { class: "p", text: "$" }));
  const parts = String(META.command || "tameshi").split(" ");
  cmd.append(h("span", { class: "n", text: parts[0] }), " " + parts.slice(1).join(" "));

  const root = document.documentElement;
  let theme = "dark";
  try { theme = localStorage.getItem("tameshi-theme") || "dark"; } catch {}
  const apply = t => { root.setAttribute("data-theme", t); $("#theme").textContent = t === "dark" ? "light" : "dark"; };
  apply(theme);
  $("#theme").addEventListener("click", () => {
    theme = theme === "dark" ? "light" : "dark";
    apply(theme);
    try { localStorage.setItem("tameshi-theme", theme); } catch {}
  });

  $("#download").addEventListener("click", () => {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = h("a", { href: url, download: META.download || "tameshi-report.json" });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  document.addEventListener("keydown", e => {
    const s = $("#search");
    if (e.key === "/" && s && !/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName)) {
      e.preventDefault(); s.focus(); s.scrollIntoView({ block: "center" });
    }
  });
  window.addEventListener("beforeprint", () => document.querySelectorAll("details").forEach(d => (d.open = true)));
})();
"""

_PAGE = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark light">
<title>__TITLE__</title>
<style>__CSS__</style>
</head>
<body>
<header class="top">
  <div class="wrap">
    <div class="bar-row">
      <div id="cmd" class="cmd"></div>
      <div class="actions">
        <button id="theme" class="btn" type="button">light</button>
        <button id="download" class="btn" type="button">download json</button>
      </div>
    </div>
    <nav id="nav" class="nav" aria-label="Sections"></nav>
  </div>
</header>
<main class="wrap">
  <div class="hero"><div id="summary"></div></div>
  <div id="sections"></div>
  <div style="height:72px"></div>
</main>
<script id="report-data" type="application/json">__DATA__</script>
<script>__JS__</script>
<script>
__SCRIPT__
</script>
</body>
</html>
"""


def _safe_json(value):
    text = json.dumps(value, ensure_ascii=False, default=str)
    return (
        text
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def build_page(*, title, command, download, data, script):
    """Return a complete, self-contained HTML document.

    data    -- the report data (embedded as JSON, rendered as text only)
    script  -- JavaScript that builds the report using the helpers in THEME_JS
               and finishes by calling mount(summaryNodes, sectionNodes)
    """
    payload = _safe_json({
        "meta": {"title": title, "command": command, "download": download},
        "data": data,
    })

    # The payload goes in last so report data can never be mistaken for a
    # template placeholder.
    page = (
        _PAGE
        .replace("__TITLE__", html.escape(title))
        .replace("__CSS__", THEME_CSS)
        .replace("__JS__", THEME_JS)
        .replace("__SCRIPT__", script)
    )
    return page.replace("__DATA__", payload)