
import csv
import json
from pathlib import Path
import tempfile

from skilltest.orchestration.report_export import (
    export_orchestration_html,
)
from skilltest.html_theme import build_page
from skilltest.orchestration.analysis_html_builder import _ANALYSIS_SCRIPT

def load_analysis_report(report_path):
    report_path = Path(report_path).expanduser()

    with report_path.open("r", encoding="utf-8") as file:
        report = json.load(file)

    if report.get("report_type") != "analysis":
        raise ValueError(
            f"Not an analysis report: {report_path}"
        )

    return report

def _load_agent_details(report):
    enriched_report = dict(report)
    enriched_agents = []

    for agent in report.get("agents", []):
        enriched_agent = dict(agent)

        enriched_agent["response"] = None
        enriched_agent["tool_calls"] = []

        result_file = agent.get("result_file")

        if result_file:
            try:
                with Path(result_file).expanduser().open(
                    "r", encoding="utf-8"
                ) as file:
                    result = json.load(file)

                if isinstance(result, dict):
                    enriched_agent["response"] = result.get("response")
                    tool_calls = result.get("tool_calls", [])
                    enriched_agent["tool_calls"] = (
                        tool_calls if isinstance(tool_calls, list) else []
                    )

            except (
                OSError,
                json.JSONDecodeError,
                UnicodeDecodeError,
                TypeError,
                ValueError,
            ):
                pass

        enriched_agents.append(enriched_agent)

    enriched_report["agents"] = enriched_agents
    return enriched_report

def _output_path(report_path, output_format, output_path=None):
    if output_path is not None:
        path = Path(output_path).expanduser()
    else:
        path = Path(report_path).expanduser().with_name(
            f"{Path(report_path).stem}.export.{output_format}"
        )

    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def export_analysis_json(report_path, output_path=None):
    report = _load_agent_details(load_analysis_report(report_path))
    output = _output_path(report_path, "json", output_path)

    with output.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=2, ensure_ascii=False)
        file.write("\n")

    return output


def build_analysis_text_report(report):
    agents = report.get("agents", [])

    lines = [
        "TAMESHI ANALYSIS REPORT",
        "=" * 32,
        f"Run ID: {report.get('run_id', '')}",
        f"Status: {report.get('status', '')}",
        f"Started: {report.get('started_at', '')}",
        f"Generated: {report.get('generated_at', '')}",
        "",
        "SUMMARY",
        "-" * 32,
        f"Total agents: {report.get('total_agents', len(agents))}",
        f"Completed: {report.get('completed', 0)}",
        f"Failed: {report.get('failed', 0)}",
        f"Execution success rate: {report.get('success_rate', 0):.1f}%",
        (
            "Total duration: "
            f"{report.get('total_duration_seconds', 0):.2f}s"
            if report.get("total_duration_seconds") is not None
            else "Total duration: unavailable"
        ),
        f"Input tokens: {report.get('input_tokens', '—')}",
        f"Output tokens: {report.get('output_tokens', '—')}",
        f"Total tokens: {report.get('total_tokens', '—')}",
        "",
        "AGENT RESULTS",
        "-" * 32,
    ]

    for agent in agents:
        lines.extend([
            "",
            f"Agent: {agent.get('agent_id', '')}",
            f"Provider: {agent.get('provider', '')}",
            f"Model: {agent.get('model', '')}",
            f"Status: {agent.get('status', '')}",
            f"Failure category: {agent.get('failure_category') or '—'}",
            (
                f"Duration: {agent['duration_seconds']:.2f}s"
                if agent.get("duration_seconds") is not None
                else "Duration: unavailable"
            ),
            f"Input tokens: {agent.get('input_tokens') if agent.get('input_tokens') is not None else '—'}",
            f"Output tokens: {agent.get('output_tokens') if agent.get('output_tokens') is not None else '—'}",
            f"Total tokens: {agent.get('total_tokens') if agent.get('total_tokens') is not None else '—'}",
            f"Result file: {agent.get('result_file') or '—'}",
        ])

        if agent.get("error"):
            lines.append(f"Error: {agent['error']}")
        if agent.get("response"):
            lines.extend([
                "Response:",
                agent["response"],
            ])

        tool_calls = agent.get("tool_calls", [])
        if tool_calls:
            lines.append(f"Tool calls ({len(tool_calls)}):")

            for index, tool_call in enumerate(tool_calls, start=1):
                lines.extend([
                    f"  {index}. {tool_call.get('name', 'Unknown tool')}",
                    "     Details: "
                    + json.dumps(tool_call, ensure_ascii=False),
                ])    

    return "\n".join(lines) + "\n"


def export_analysis_txt(report_path, output_path=None):
    report = _load_agent_details(load_analysis_report(report_path))
    output = _output_path(report_path, "txt", output_path)

    output.write_text(
        build_analysis_text_report(report),
        encoding="utf-8",
    )

    return output


def export_analysis_csv(report_path, output_path=None):
    report = _load_agent_details(load_analysis_report(report_path))
    output = _output_path(report_path, "csv", output_path)

    fieldnames = [
        "run_id",
        "run_status",
        "total_agents",
        "completed",
        "failed",
        "success_rate",
        "total_duration_seconds",
        "summary_input_tokens",
        "summary_output_tokens",
        "summary_total_tokens",
        "agent_id",
        "provider",
        "model",
        "status",
        "failure_category",
        "duration_seconds",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "error",
        "result_file",
        "response",
        "tool_calls",
    ]

    agents = report.get("agents", [])

    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for agent in agents or [{}]:
            writer.writerow({
                "run_id": report.get("run_id"),
                "run_status": report.get("status"),
                "total_agents": report.get("total_agents", len(agents)),
                "completed": report.get("completed", 0),
                "failed": report.get("failed", 0),
                "success_rate": report.get("success_rate"),
                "total_duration_seconds": report.get(
                    "total_duration_seconds"
                ),
                "summary_input_tokens": report.get("input_tokens"),
                "summary_output_tokens": report.get("output_tokens"),
                "summary_total_tokens": report.get("total_tokens"),
                "agent_id": agent.get("agent_id"),
                "provider": agent.get("provider"),
                "model": agent.get("model"),
                "status": agent.get("status"),
                "failure_category": agent.get("failure_category"),
                "duration_seconds": agent.get("duration_seconds"),
                "input_tokens": agent.get("input_tokens"),
                "output_tokens": agent.get("output_tokens"),
                "total_tokens": agent.get("total_tokens"),
                "error": agent.get("error"),
                "result_file": agent.get("result_file"),
                "response": agent.get("response"),
                "tool_calls": json.dumps(
                    agent.get("tool_calls", []),
                    ensure_ascii=False,
                ),
            })

    return output


def export_analysis_html(report_path, output_path=None):
    report = _load_agent_details(load_analysis_report(report_path))
    output = _output_path(report_path, "html", output_path)

    run_id = report.get("run_id") or ""
    page = build_page(
        title="Tameshi Analysis Report",
        command=f"tameshi analysis show {run_id}".strip(),
        download="analysis-report.json",
        data=report,
        script=_ANALYSIS_SCRIPT,
    )

    output.write_text(page, encoding="utf-8")
    return output

# def export_analysis_html(report_path, output_path=None):
#     report = _load_agent_details(load_analysis_report(report_path))
#     output = _output_path(report_path, "html", output_path)

#     payload = json.dumps(report, ensure_ascii=False, default=str)
#     payload = (
#         payload
#         .replace("<", "\\u003c")
#         .replace(">", "\\u003e")
#         .replace("&", "\\u0026")
#     )

#     template = r"""<!DOCTYPE html>
# <html lang="en">
# <head>
# <meta charset="utf-8">
# <meta name="viewport" content="width=device-width, initial-scale=1">
# <title>Tameshi Analysis Report</title>
# <style>
# :root{
#   color-scheme:light;
#   --bg:#efeadf;--panel:#f7f3ea;--ink:#171510;--mute:#7b7464;
#   --rule:#cdc5b2;--rule2:#ddd6c4;
#   --acc:#d9421c;--good:#2f6b3a;--warn:#a8741a;--bad:#d9421c;
#   --serif:"Iowan Old Style","Palatino Linotype",Palatino,"Book Antiqua",Georgia,serif;
#   --mono:ui-monospace,"SF Mono","JetBrains Mono",Menlo,Consolas,monospace;
# }
# @media (prefers-color-scheme:dark){
#   :root:not([data-theme="light"]){
#     color-scheme:dark;
#     --bg:#12110e;--panel:#1a1814;--ink:#ece6d6;--mute:#908875;
#     --rule:#3a362c;--rule2:#2a2720;
#     --acc:#ff6a3d;--good:#6fbf80;--warn:#e0a640;--bad:#ff6a3d;
#   }
# }
# :root[data-theme="dark"]{
#   color-scheme:dark;
#   --bg:#12110e;--panel:#1a1814;--ink:#ece6d6;--mute:#908875;
#   --rule:#3a362c;--rule2:#2a2720;
#   --acc:#ff6a3d;--good:#6fbf80;--warn:#e0a640;--bad:#ff6a3d;
# }
# *{box-sizing:border-box}
# [hidden]{display:none!important}
# html{background:var(--bg)}
# body{margin:0;background:var(--bg);color:var(--ink);
#   font:15px/1.55 var(--serif);-webkit-font-smoothing:antialiased}
# .wrap{max-width:1240px;margin:0 auto;padding:0 28px}
# .mono{font-family:var(--mono);font-size:12.5px}
# .mute{color:var(--mute)}
# .eyebrow,.lbl{font:600 11px/1.3 var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--mute)}
# ::selection{background:var(--acc);color:#fff}

# .mast{border-top:6px solid var(--ink)}
# .mast-bar{display:flex;justify-content:space-between;align-items:center;gap:16px;
#   flex-wrap:wrap;padding:12px 0;border-bottom:1px solid var(--rule)}
# .actions{display:flex;gap:8px}
# .btn{font:600 11px/1 var(--mono);letter-spacing:.12em;text-transform:uppercase;
#   padding:8px 11px;background:transparent;color:var(--ink);border:1px solid var(--ink);
#   cursor:pointer;border-radius:0}
# .btn:hover{background:var(--ink);color:var(--bg)}
# .btn:focus-visible,input:focus-visible,select:focus-visible,.tabs button:focus-visible,
# tr.run:focus-visible,th button:focus-visible,.seg button:focus-visible{
#   outline:2px solid var(--acc);outline-offset:2px}
# h1{font:400 clamp(38px,6.5vw,80px)/.95 var(--serif);letter-spacing:-.025em;margin:28px 0 14px}
# h1 em{font-style:italic;color:var(--acc)}
# .finding{max-width:54ch;font:italic 400 clamp(18px,2.2vw,24px)/1.35 var(--serif);margin:0 0 30px}

# .figs{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
#   border-top:2px solid var(--ink);border-bottom:1px solid var(--rule)}
# .fig-n{padding:16px 18px;border-left:1px solid var(--rule)}
# .fig-n:first-child{border-left:0;padding-left:0}
# .fig-n .v{font:400 clamp(28px,3.4vw,44px)/1.05 var(--serif);letter-spacing:-.02em;
#   font-variant-numeric:tabular-nums;margin:6px 0 2px}
# .fig-n .s{font:12px var(--mono);color:var(--mute)}
# .fig-n.good .v{color:var(--good)}.fig-n.warn .v{color:var(--warn)}.fig-n.bad .v{color:var(--bad)}

# .tabs{display:flex;gap:26px;margin:26px 0 28px;border-bottom:1px solid var(--rule);overflow-x:auto}
# .tabs button{font:600 12px/1 var(--mono);letter-spacing:.12em;text-transform:uppercase;
#   background:none;border:0;color:var(--mute);padding:0 0 12px;cursor:pointer;white-space:nowrap;
#   border-bottom:3px solid transparent;margin-bottom:-1px}
# .tabs button i{font-style:normal;color:var(--acc);margin-right:8px}
# .tabs button:hover{color:var(--ink)}
# .tabs button[aria-selected="true"]{color:var(--ink);border-bottom-color:var(--acc)}

# .cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:40px 48px}
# .fig{min-width:0;border-top:2px solid var(--ink);padding-top:10px}
# .fig h2{font:400 22px/1.2 var(--serif);margin:4px 0 2px}
# .fig .cap{margin:0 0 18px;font:italic 14px var(--serif);color:var(--mute)}
# .empty{padding:22px 0;color:var(--mute);font:italic 14px var(--serif)}

# .rows{display:grid;gap:15px}
# .row{display:grid;grid-template-columns:minmax(90px,170px) 1fr minmax(70px,auto);gap:14px;align-items:center}
# .row .name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font:13px var(--mono)}
# .row .num{font:13px var(--mono);text-align:right;font-variant-numeric:tabular-nums}
# .bar{height:7px;background:var(--rule2)}
# .bar span{display:block;height:100%;background:var(--ink)}
# .bar.good span{background:var(--good)}.bar.warn span{background:var(--warn)}.bar.bad span{background:var(--bad)}
# .bar.acc span{background:var(--acc)}

# .toolbar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:16px}
# input[type=search],select{font:13px var(--mono);padding:9px 11px;border:1px solid var(--ink);
#   background:transparent;color:var(--ink);border-radius:0}
# select option{background:var(--bg);color:var(--ink)}
# input[type=search]{flex:1 1 260px;min-width:200px}
# .toolbar .count{margin-left:auto;font:12px var(--mono);color:var(--mute)}

# .scroll{overflow-x:auto}
# table.ledger{width:100%;border-collapse:collapse;min-width:860px}
# table.ledger th{text-align:left;padding:0;border-top:2px solid var(--ink);border-bottom:1px solid var(--ink);
#   font:600 11px var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--mute)}
# table.ledger th button{all:unset;box-sizing:border-box;display:block;width:100%;padding:11px 12px 11px 0;
#   cursor:pointer;white-space:nowrap}
# table.ledger th button:hover{color:var(--ink)}
# table.ledger td{padding:12px 12px 12px 0;border-bottom:1px solid var(--rule2);vertical-align:middle}
# table.ledger tr.run{cursor:pointer}
# table.ledger tr.run:hover td,table.ledger tr.run[aria-expanded="true"] td{background:var(--panel)}
# table.ledger tr.run[aria-expanded="true"] td:first-child{box-shadow:inset 3px 0 var(--acc);padding-left:10px}
# td.n{text-align:right;font-family:var(--mono);font-size:13px;font-variant-numeric:tabular-nums}
# .res{font:700 12px var(--mono);letter-spacing:.08em;text-transform:uppercase}
# .res.ok{color:var(--good)}.res.no{color:var(--bad)}.res.other{color:var(--warn)}
# .res::before{content:"\25A0";margin-right:6px}
# .caret{display:inline-block;width:14px;color:var(--mute);transition:transform .15s}
# tr[aria-expanded="true"] .caret{transform:rotate(90deg);color:var(--acc)}
# tr.detail>td{background:var(--panel);padding:20px 20px 24px}

# .seg{display:flex;gap:22px;margin-bottom:16px;border-bottom:1px solid var(--rule);flex-wrap:wrap}
# .seg button{font:600 11px var(--mono);letter-spacing:.12em;text-transform:uppercase;background:none;
#   border:0;color:var(--mute);padding:0 0 9px;cursor:pointer;border-bottom:2px solid transparent;margin-bottom:-1px}
# .seg button[aria-selected="true"]{color:var(--ink);border-bottom-color:var(--acc)}
# .panel-head{display:flex;gap:10px;align-items:center;justify-content:space-between;margin-bottom:10px}
# pre.code{margin:0;padding:14px 16px;border-left:3px solid var(--ink);background:var(--bg);
#   font:12.5px/1.6 var(--mono);white-space:pre-wrap;overflow-wrap:anywhere;max-height:440px;overflow:auto}
# pre.code.err{border-left-color:var(--bad);color:var(--bad)}
# dl.kv{display:grid;grid-template-columns:minmax(130px,max-content) 1fr;gap:8px 24px;margin:0}
# dl.kv dt{font:600 11px var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--mute);padding-top:3px}
# dl.kv dd{margin:0;overflow-wrap:anywhere;min-width:0;font-size:14px}
# dl.kv dl.kv{padding-left:14px;border-left:1px solid var(--rule)}
# ul.plain{margin:0;padding-left:18px}

# @media (max-width:760px){
#   .wrap{padding:0 16px}
#   .cols{grid-template-columns:1fr}
#   .row{grid-template-columns:96px 1fr auto}
# }
# @media print{
#   .actions,.toolbar,.tabs{display:none!important}
#   [hidden]{display:block!important}
#   body{background:#fff;color:#000}
# }
# </style>
# </head>
# <body>

# <header class="mast">
#   <div class="wrap">
#     <div class="mast-bar">
#       <span class="eyebrow">Tameshi &middot; Analysis ledger</span>
#       <span id="meta" class="eyebrow"></span>
#       <div class="actions">
#         <button id="theme" class="btn" type="button">Theme: Auto</button>
#         <button id="download" class="btn" type="button">Download JSON</button>
#       </div>
#     </div>
#     <h1>Tameshi <em>analysis</em> report</h1>
#     <p id="finding" class="finding"></p>
#     <section id="figs" class="figs" aria-label="Key figures"></section>
#   </div>
# </header>

# <main class="wrap">
#   <nav class="tabs" role="tablist" aria-label="Report sections">
#     <button id="tab-overview" role="tab" type="button" data-view="overview"><i>01</i>Overview</button>
#     <button id="tab-agents" role="tab" type="button" data-view="agents"><i>02</i>Agents <span class="mute" id="n-agents"></span></button>
#     <button id="tab-records" role="tab" type="button" data-view="records"><i>03</i>Records</button>
#   </nav>

#   <section id="view-overview"><div class="cols" id="overview-grid"></div></section>

#   <section id="view-agents" hidden>
#     <div class="toolbar">
#       <input id="search" type="search" placeholder="Search agents  ( press / )" aria-label="Search agents">
#       <select id="provider" aria-label="Provider"><option value="">All providers</option></select>
#       <select id="model" aria-label="Model"><option value="">All models</option></select>
#       <select id="status" aria-label="Status"><option value="">Any status</option></select>
#       <button id="reset" class="btn" type="button">Reset</button>
#       <span class="count" id="count"></span>
#     </div>
#     <div class="scroll">
#       <table class="ledger">
#         <thead><tr id="head"></tr></thead>
#         <tbody id="body"></tbody>
#       </table>
#     </div>
#   </section>

#   <section id="view-records" hidden><div class="cols" id="records-grid"></div></section>
#   <div style="height:64px"></div>
# </main>

# <script id="report-data" type="application/json">__DATA__</script>
# <script>
# "use strict";

# const data = JSON.parse(document.getElementById("report-data").textContent);
# const $ = (s, r = document) => r.querySelector(s);

# /* DOM helper: text only, never innerHTML */
# function h(tag, props, ...kids) {
#   const n = document.createElement(tag);
#   if (props) for (const [k, v] of Object.entries(props)) {
#     if (v == null || v === false) continue;
#     if (k === "class") n.className = v;
#     else if (k === "text") n.textContent = v;
#     else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
#     else n.setAttribute(k, v === true ? "" : v);
#   }
#   for (const kid of kids.flat(Infinity)) {
#     if (kid == null || kid === false) continue;
#     n.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
#   }
#   return n;
# }

# /* formatting */
# const NA = "\u2014";
# const num = v => (typeof v === "number" && isFinite(v) ? v : null);
# const fmtInt = n => (num(n) === null ? NA : n.toLocaleString());
# const fmtTok = n => {
#   if (num(n) === null) return NA;
#   const a = Math.abs(n);
#   if (a >= 1e9) return (n / 1e9).toFixed(1) + "B";
#   if (a >= 1e6) return (n / 1e6).toFixed(1) + "M";
#   if (a >= 1e3) return (n / 1e3).toFixed(1) + "K";
#   return String(Math.round(n));
# };
# const fmtDur = s => {
#   if (num(s) === null) return NA;
#   if (s < 1) return Math.round(s * 1000) + " ms";
#   if (s < 60) return s.toFixed(2) + " s";
#   const t = Math.round(s);
#   return Math.floor(t / 60) + "m " + String(t % 60).padStart(2, "0") + "s";
# };
# const fmtDate = v => {
#   if (!v) return NA;
#   const d = new Date(v);
#   return isNaN(d) ? String(v) : d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
# };
# const rateCls = r => (r == null ? "" : r >= 0.8 ? "good" : r >= 0.5 ? "warn" : "bad");
# const statusCls = s => (s === "completed" ? "ok" : s === "failed" ? "no" : "other");
# const runCls = s => (s === "completed" ? "good" : s === "failed" ? "bad" : s === "partial" ? "warn" : "");

# /* normalise */
# const agents = (Array.isArray(data.agents) ? data.agents : []).map((a, i) => {
#   a = a && typeof a === "object" ? a : {};
#   const o = {
#     i, a,
#     id: String(a.agent_id ?? "agent-" + (i + 1)),
#     provider: a.provider ?? "",
#     model: a.model ?? "",
#     file: a.result_file ?? "",
#     status: String(a.status ?? "unknown"),
#     failure_category: String(a.failure_category ?? ""),
#     duration: num(a.duration_seconds),
#     input: num(a.input_tokens), output: num(a.output_tokens), total: num(a.total_tokens),
#     error: a.error ? String(a.error) : ""
#     response: a.response == null ? "" : String(a.response),
#     tool_calls: Array.isArray(a.tool_calls) ? a.tool_calls : [],
#   };
#   o.search = [
#     o.id, o.provider, o.model, o.file, o.status,
#     o.failure_category, o.error, o.response,
#     ...o.tool_calls.map(call => call.name ?? "")
#   ].join(" ").toLowerCase();
#   return o;
# });

# const sum = f => {
#   const k = agents.map(x => x[f]).filter(v => v != null);
#   return k.length ? k.reduce((s, v) => s + v, 0) : null;
# };
# const total = num(data.total_agents) ?? agents.length;
# const completed = num(data.completed) ?? agents.filter(x => x.status === "completed").length;
# const failed = num(data.failed) ?? agents.filter(x => x.status === "failed").length;
# const other = Math.max(0, total - completed - failed);
# const successPct = num(data.success_rate) ?? (total ? 100 * completed / total : 0);
# const duration = num(data.total_duration_seconds);
# const inTok = num(data.input_tokens) ?? sum("input");
# const outTok = num(data.output_tokens) ?? sum("output");
# const totTok = num(data.total_tokens) ?? sum("total");
# const runStatus = String(data.status ?? "unknown");

# /* components */
# function bar(value, max, cls) {
#   const f = h("span");
#   let w = max > 0 ? Math.max(0, Math.min(100, 100 * value / max)) : 0;
#   if (value > 0 && w < 1.5) w = 1.5;
#   f.style.width = w + "%";
#   return h("div", { class: "bar " + (cls || "") }, f);
# }
# let figNo = 0;
# const figure = (title, caption, ...body) =>
#   h("div", { class: "fig" },
#     h("div", { class: "lbl", text: "Fig. " + (++figNo) }),
#     h("h2", { text: title }),
#     caption ? h("p", { class: "cap", text: caption }) : null, body);
# const empty = t => h("div", { class: "empty", text: t });
# const status = s => h("span", { class: "res " + statusCls(s), text: s });

# function barList(entries, cls) {
#   if (!entries.length) return empty("Nothing recorded.");
#   const max = Math.max(...entries.map(e => e[1]));
#   return h("div", { class: "rows" }, entries.map(([name, value, label, c]) =>
#     h("div", { class: "row" },
#       h("div", { class: "name", title: String(name), text: name }),
#       bar(value, max, c || cls),
#       h("div", { class: "num", text: label }))));
# }

# function tree(v, depth = 0) {
#   if (v === null || v === undefined) return h("span", { class: "mute", text: "none" });
#   if (typeof v !== "object") return h("span", { text: String(v) });
#   const entries = Array.isArray(v) ? v.map((x, i) => [i, x]) : Object.entries(v);
#   if (!entries.length) return h("span", { class: "mute", text: Array.isArray(v) ? "empty list" : "empty" });
#   if (depth >= 3) return h("pre", { class: "code", text: JSON.stringify(v, null, 2) });
#   if (Array.isArray(v) && v.every(x => x === null || typeof x !== "object"))
#     return h("ul", { class: "plain" }, v.map(x => h("li", { text: String(x) })));
#   return h("dl", { class: "kv" },
#     entries.map(([k, x]) => [h("dt", { text: String(k) }), h("dd", null, tree(x, depth + 1))]));
# }

# function copyButton(getText) {
#   const b = h("button", { class: "btn", type: "button", text: "Copy" });
#   b.addEventListener("click", async () => {
#     try { await navigator.clipboard.writeText(getText()); b.textContent = "Copied"; }
#     catch { b.textContent = "Failed"; }
#     setTimeout(() => (b.textContent = "Copy"), 1400);
#   });
#   return b;
# }

# /* masthead */
# (function masthead() {
#   $("#meta").textContent = runStatus + "  \u00b7  " + String(data.run_id ?? "").slice(0, 24);

#   let t;
#   if (!total) t = "No agents were recorded in this analysis run.";
#   else {
#     t = `This analysis run is ${runStatus}: ${completed} of ${total} agent${total === 1 ? "" : "s"} completed` +
#         (failed ? `, ${failed} failed` : "") + (other ? `, ${other} other` : "") +
#         ` (${successPct.toFixed(1)}% success)`;
#     if (duration != null) t += ` in ${fmtDur(duration)}`;
#     t += totTok != null ? `, using ${fmtTok(totTok)} tokens.` : ".";
#   }
#   $("#finding").textContent = t;

#   const ratio = total ? successPct / 100 : null;
#   const items = [
#     ["Status", runStatus.toUpperCase(), "run state", runCls(runStatus)],
#     ["Agents", fmtInt(total), `${completed} completed`, ""],
#     ["Execution success rate", total ? successPct.toFixed(1) + "%" : NA, `${completed} of ${total}`, rateCls(ratio)],
#     ["Failed", fmtInt(failed), other ? `${other} other` : "agents", failed ? "bad" : ""],
#     ["Duration", fmtDur(duration), "total", ""],
#     ["Tokens", fmtTok(totTok), `${fmtTok(inTok)} in \u00b7 ${fmtTok(outTok)} out`, ""]
#   ];
#   $("#figs").append(...items.map(([l, v, s, c]) =>
#     h("div", { class: "fig-n " + c },
#       h("div", { class: "lbl", text: l }),
#       h("div", { class: "v", text: v }),
#       h("div", { class: "s", text: s }))));
#   $("#n-agents").textContent = agents.length;
# })();

# /* overview */
# (function overview() {
#   const g = $("#overview-grid");

#   const outcomes = [["completed", completed, "good"], ["failed", failed, "bad"]];
#   if (other) outcomes.push(["other", other, "warn"]);
#   g.append(figure("Outcome", "How many agents finished in each state.",
#     total ? barList(outcomes.map(([n, v, c]) => [n, v, `${v}/${total}`, c]), "") : empty("No agents recorded.")));

#   const maxTok = Math.max(inTok || 0, outTok || 0, totTok || 0);
#   g.append(figure("Token ledger", "Input, output and total tokens for the run.",
#     maxTok ? barList([
#       ["input", inTok || 0, fmtInt(inTok)],
#       ["output", outTok || 0, fmtInt(outTok)],
#       ["total", totTok || 0, fmtInt(totTok), "acc"]
#     ], "") : empty("No token usage recorded.")));

#   const byTok = agents.filter(x => x.total != null).sort((a, b) => b.total - a.total).slice(0, 12);
#   g.append(figure("Tokens by agent", "Total tokens per agent, largest first.",
#     byTok.length ? barList(byTok.map(x => [x.id, x.total, fmtTok(x.total)]), "") : empty("No token usage recorded.")));

#   const byDur = agents.filter(x => x.duration != null).sort((a, b) => b.duration - a.duration).slice(0, 12);
#   g.append(figure("Time by agent", "Wall-clock duration per agent, slowest first.",
#     byDur.length ? barList(byDur.map(x => [x.id, x.duration, fmtDur(x.duration)]), "") : empty("No duration data recorded.")));
# })();

# /* agents table */
# const state = { q: "", provider: "", model: "", status: "", key: "id", dir: 1 };
# const open = new Set();
# const cols = [
#   ["id", "Agent"], ["pm", "Provider \u00b7 model"], ["file", "Result file"],
#   ["status", "Status"], ["failure_category", "Failure category"], ["duration", "Time"], ["total", "Tokens"]
# ];
# const getter = {
#   id: r => r.id, pm: r => (r.provider + " " + r.model).trim(), file: r => r.file,
#   status: r => r.status, failure_category: r => r.failure_category, duration: r => r.duration, total: r => r.total
# };
# const descFirst = new Set(["duration", "total"]);

# function buildHead() {
#   $("#head").replaceChildren(...cols.map(([k, label]) => {
#     const b = h("button", { type: "button", text: label });
#     b.addEventListener("click", () => {
#       if (state.key === k) state.dir *= -1;
#       else { state.key = k; state.dir = descFirst.has(k) ? -1 : 1; }
#       renderAgents();
#     });
#     return h("th", { scope: "col", "data-key": k }, b);
#   }));
# }

# function populate(select, values) {
#   for (const v of [...new Set(values.filter(Boolean))].sort())
#     select.append(h("option", { value: v, text: v }));
# }

# function buildDetail(r) {
#   const panels = {
#     Summary: () => h("dl", { class: "kv" }, [
#       ["Agent", r.id], ["Provider", r.provider || NA], ["Model", r.model || NA],
#       ["Status", r.status], ["Failure category", r.failure_category || NA], ["Duration", fmtDur(r.duration)],
#       ["Tokens in / out / total", `${fmtInt(r.input)} / ${fmtInt(r.output)} / ${fmtInt(r.total)}`],
#       ["Result file", r.file || NA]
#     ].map(([k, v]) => [h("dt", { text: k }), h("dd", { text: String(v) })])),
#     Error: () => r.error
#       ? h("div", null, h("div", { class: "panel-head" }, h("span"), copyButton(() => r.error)),
#           h("pre", { class: "code err", text: r.error }))
#       : empty("No error recorded for this agent."),
#     Response: () => r.response
#       ? h("div", null,
#           h("div", { class: "panel-head" },
#             h("span"),
#             copyButton(() => r.response)),
#           h("pre", { class: "code", text: r.response }))
#       : empty("No response recorded for this agent."),

#     "Tool calls": () => {
#       const text = JSON.stringify(r.tool_calls, null, 2);
#       return r.tool_calls.length
#         ? h("div", null,
#             h("div", { class: "panel-head" },
#               h("span"),
#               copyButton(() => text)),
#             h("pre", { class: "code", text }))
#         : empty("No tool calls recorded for this agent.");
#     },  
#     "Result file": () => r.file
#       ? h("div", null, h("div", { class: "panel-head" }, h("span"), copyButton(() => r.file)),
#           h("pre", { class: "code", text: r.file }))
#       : empty("No result file recorded."),
#     "Raw JSON": () => {
#       const text = JSON.stringify(r.a, null, 2);
#       return h("div", null, h("div", { class: "panel-head" }, h("span"), copyButton(() => text)),
#         h("pre", { class: "code", text }));
#     }
#   };

#   const view = h("div");
#   const seg = h("div", { class: "seg", role: "tablist" });
#   const select = name => {
#     for (const b of seg.children) b.setAttribute("aria-selected", String(b.textContent === name));
#     view.replaceChildren(panels[name]());
#   };
#   for (const name of Object.keys(panels))
#     seg.append(h("button", { type: "button", role: "tab", text: name, onclick: () => select(name) }));
#   select(r.error ? "Error" : "Summary");
#   return h("div", null, seg, view);
# }

# function renderAgents() {
#   const q = state.q.trim().toLowerCase();
#   let list = agents.filter(r =>
#     (!q || r.search.includes(q)) &&
#     (!state.provider || r.provider === state.provider) &&
#     (!state.model || r.model === state.model) &&
#     (!state.status || r.status === state.status));

#   const g = getter[state.key];
#   list = [...list].sort((a, b) => {
#     const x = g(a), y = g(b);
#     const xn = x == null || x === "", yn = y == null || y === "";
#     if (xn && yn) return 0;
#     if (xn) return 1;
#     if (yn) return -1;
#     const c = typeof x === "number" && typeof y === "number"
#       ? x - y : String(x).localeCompare(String(y), undefined, { numeric: true });
#     return c * state.dir;
#   });

#   for (const th of $("#head").children) {
#     const k = th.dataset.key;
#     th.setAttribute("aria-sort", k === state.key ? (state.dir > 0 ? "ascending" : "descending") : "none");
#     th.firstChild.textContent = cols.find(c => c[0] === k)[1] + (k === state.key ? (state.dir > 0 ? "  \u25b2" : "  \u25bc") : "");
#   }

#   $("#count").textContent = `${list.length} of ${agents.length} agents`;
#   const body = $("#body");
#   body.replaceChildren();

#   if (!list.length)
#     body.append(h("tr", null, h("td", { colspan: cols.length },
#       empty(agents.length ? "No agents match the current filters." : "No agents recorded."))));

#   for (const r of list) {
#     const isOpen = open.has(r.i);
#     const tr = h("tr", { class: "run", tabindex: "0", "aria-expanded": String(isOpen) },
#       h("td", { class: "mono" }, h("span", { class: "caret", text: "\u25b8" }), r.id),
#       h("td", null, r.provider || NA, r.model ? h("div", { class: "mono mute", text: r.model }) : null),
#       h("td", { class: "mono", title: r.file, text: r.file ? r.file.split(/[\\/]/).pop() : NA }),
#       h("td", null, status(r.status)),
#       h("td", { class: "mono", text: r.failure_category || NA }),
#       h("td", { class: "n", text: fmtDur(r.duration) }),
#       h("td", { class: "n", text: fmtInt(r.total) }));
#     const toggle = () => { open.has(r.i) ? open.delete(r.i) : open.add(r.i); renderAgents(); };
#     tr.addEventListener("click", toggle);
#     tr.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
#     body.append(tr);
#     if (isOpen) body.append(h("tr", { class: "detail" }, h("td", { colspan: cols.length }, buildDetail(r))));
#   }
# }

# /* records */
# (function records() {
#   const g = $("#records-grid");
#   const known = ["agents"];
#   const run = {
#     run_id: data.run_id, status: data.status,
#     started_at: data.started_at, generated_at: data.generated_at
#   };
#   const rest = Object.fromEntries(Object.entries(data).filter(([k]) =>
#     !known.includes(k) && !(k in run)));
#   g.append(figure("Run", "Identity and timing of this analysis run.", tree(run)));
#   g.append(figure("Totals", "Everything else stored in the report.", tree(rest)));
# })();

# /* tabs, theme, download */
# const views = ["overview", "agents", "records"];
# function show(name) {
#   if (!views.includes(name)) name = "overview";
#   for (const v of views) {
#     $("#view-" + v).hidden = v !== name;
#     $("#tab-" + v).setAttribute("aria-selected", String(v === name));
#   }
#   try { history.replaceState(null, "", "#" + name); } catch {}
# }
# for (const b of document.querySelectorAll(".tabs button"))
#   b.addEventListener("click", () => show(b.dataset.view));

# const modes = ["auto", "light", "dark"];
# let mode = 0;
# $("#theme").addEventListener("click", () => {
#   mode = (mode + 1) % modes.length;
#   const m = modes[mode];
#   if (m === "auto") document.documentElement.removeAttribute("data-theme");
#   else document.documentElement.setAttribute("data-theme", m);
#   $("#theme").textContent = "Theme: " + m[0].toUpperCase() + m.slice(1);
# });

# $("#download").addEventListener("click", () => {
#   const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
#   const url = URL.createObjectURL(blob);
#   const a = h("a", { href: url, download: "analysis-report.json" });
#   document.body.append(a); a.click(); a.remove();
#   setTimeout(() => URL.revokeObjectURL(url), 1000);
# });

# /* wiring */
# populate($("#provider"), agents.map(r => r.provider));
# populate($("#model"), agents.map(r => r.model));
# populate($("#status"), agents.map(r => r.status));
# buildHead();

# const bind = (sel, key) => {
#   const el = $(sel);
#   const fn = () => { state[key] = el.value; renderAgents(); };
#   el.addEventListener("input", fn);
#   el.addEventListener("change", fn);
# };
# bind("#search", "q"); bind("#provider", "provider");
# bind("#model", "model"); bind("#status", "status");

# $("#reset").addEventListener("click", () => {
#   for (const id of ["#search", "#provider", "#model", "#status"]) $(id).value = "";
#   Object.assign(state, { q: "", provider: "", model: "", status: "" });
#   renderAgents();
# });

# document.addEventListener("keydown", e => {
#   if (e.key === "/" && !/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName)) {
#     e.preventDefault(); show("agents"); $("#search").focus();
#   }
# });

# renderAgents();
# show(location.hash.slice(1));
# </script>
# </body>
# </html>
# """

#     output.write_text(
#         template.replace("__DATA__", payload),
#         encoding="utf-8",
#     )

#     return output
