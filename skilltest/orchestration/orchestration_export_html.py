from skilltest.html_theme import build_page

_ORCHESTRATION_SCRIPT = r"""
/* ---- normalise ---- */
const summaryData = obj(data.summary);
const modeLabel = String(data.mode ?? "unknown").replace(/_/g, " ");

const agents = (Array.isArray(data.agents) ? data.agents : []).map((a, i) => {
  a = obj(a);
  const t = obj(a.tokens);
  const o = {
    i, a,
    id: String(a.agent_id ?? "agent-" + (i + 1)),
    provider: a.provider ?? "",
    model: a.model ?? "",
    task: a.task_id ?? "",
    status: String(a.status ?? "unknown"),
    failure_category: String(a.failure_category ?? ""),
    duration: num(a.duration_seconds),
    input: num(t.input), output: num(t.output), total: num(t.total),
    error: a.error ? String(a.error) : "",
    bench: a.benchmark_result ?? null
  };
  o.search = [o.id, o.provider, o.model, o.task, o.status, o.failure_category, o.error].join(" ").toLowerCase();
  return o;
});

const sumTok = f => agents.reduce((s, x) => s + (x[f] || 0), 0);
const total = num(summaryData.total_agents) ?? agents.length;
const completed = num(summaryData.completed) ?? agents.filter(x => x.status === "completed").length;
const failed = num(summaryData.failed) ?? agents.filter(x => x.status === "failed").length;
const other = num(summaryData.other) ?? Math.max(0, total - completed - failed);
const successPct = num(summaryData.success_rate) ?? (total ? 100 * completed / total : 0);
const duration = num(summaryData.total_duration_seconds);
const inTok = num(summaryData.input_tokens) ?? sumTok("input");
const outTok = num(summaryData.output_tokens) ?? sumTok("output");
const totTok = num(summaryData.total_tokens) ?? sumTok("total");

const agentCls = s => (s === "completed" ? "ok" : s === "failed" ? "no" : "wn");
const agentBadge = s => h("span", { class: "badge " + agentCls(s), text: s });

/* ---- agent blocks ---- */
function agentFacts(r) {
  return kv([
    ["agent", r.id], ["provider", r.provider || NA], ["model", r.model || NA],
    ["task", r.task || NA], ["status", r.status], ["failure category", r.failure_category || NA],
    ["duration", fmtDur(r.duration)],
    ["tokens in/out/total", `${fmtInt(r.input)} / ${fmtInt(r.output)} / ${fmtInt(r.total)}`]
  ]);
}
function benchBlock(r) {
  if (r.bench == null) return note("No benchmark result recorded.");
  return typeof r.bench === "object" ? tree(r.bench) : code(String(r.bench));
}
function agentDetail(r) {
  return h("div", { class: "stack" },
    agentFacts(r),
    fold("Error", r.error ? code(r.error, true) : note("No error recorded for this agent."), { open: !!r.error }),
    fold("Benchmark result", benchBlock(r), { meta: r.bench == null ? "none" : null }),
    fold("Raw JSON", code(JSON.stringify(r.a, null, 2))));
}

/* ---- overview blocks ---- */
function outcomeBlock() {
  if (!total) return note("No agents recorded.");
  const e = [["completed", completed, `${completed}/${total}`, "good"], ["failed", failed, `${failed}/${total}`, "bad"]];
  if (other) e.push(["other", other, `${other}/${total}`, "warn"]);
  return rows(e);
}
function tokenBlock() {
  const maxTok = Math.max(inTok, outTok, totTok);
  const run = maxTok
    ? rows([["input", inTok, fmtInt(inTok)], ["output", outTok, fmtInt(outTok)], ["total", totTok, fmtInt(totTok)]])
    : note("No token data recorded.");
  const byTok = agents.filter(x => x.total != null).sort((x, y) => y.total - x.total).slice(0, 12);
  if (!byTok.length) return run;
  return h("div", { class: "stack" }, run,
    h("p", { class: "cap", text: "Total tokens per agent, largest first." }),
    rows(byTok.map(x => [x.id, x.total, fmtTok(x.total)])));
}
function timeBlock() {
  const byDur = agents.filter(x => x.duration != null).sort((x, y) => y.duration - x.duration).slice(0, 12);
  return byDur.length ? rows(byDur.map(x => [x.id, x.duration, fmtDur(x.duration)])) : note("No duration data recorded.");
}

/* ---- agents table ---- */
const state = { q: "", provider: "", model: "", status: "", key: "id", dir: 1 };
const openAgents = new Set();
const cols = [["id", "Agent"], ["pm", "Provider \u00b7 model"], ["task", "Task"],
  ["status", "Status"], ["failure_category", "Failure category"], ["duration", "Time", "n"], ["total", "Tokens", "n"]];
const getter = { id: r => r.id, pm: r => (r.provider + " " + r.model).trim(), task: r => r.task,
  status: r => r.status, failure_category: r => r.failure_category, duration: r => r.duration, total: r => r.total };
const descFirst = new Set(["duration", "total"]);

const search = h("input", { id: "search", type: "search", placeholder: "search agents  ( / )", "aria-label": "Search agents" });
const choices = (values, label) => h("select", { "aria-label": label }, h("option", { value: "", text: label }),
  [...new Set(values.filter(Boolean))].sort().map(v => h("option", { value: v, text: v })));
const provSel = choices(agents.map(r => r.provider), "all providers");
const modelSel = choices(agents.map(r => r.model), "all models");
const statusSel = choices(agents.map(r => r.status), "any status");
const count = h("span", { class: "count" });
const head = h("tr"), body = h("tbody");

function renderAgents() {
  const q = state.q.trim().toLowerCase();
  let list = agents.filter(r =>
    (!q || r.search.includes(q)) &&
    (!state.provider || r.provider === state.provider) &&
    (!state.model || r.model === state.model) &&
    (!state.status || r.status === state.status));
  const g = getter[state.key];
  list = [...list].sort((x, y) => {
    const a = g(x), c = g(y), an = a == null || a === "", cn = c == null || c === "";
    if (an && cn) return 0; if (an) return 1; if (cn) return -1;
    const k = typeof a === "number" && typeof c === "number" ? a - c : String(a).localeCompare(String(c), undefined, { numeric: true });
    return k * state.dir;
  });
  for (const th of head.children) {
    const k = th.dataset.key;
    th.setAttribute("aria-sort", k === state.key ? (state.dir > 0 ? "ascending" : "descending") : "none");
    th.firstChild.textContent = cols.find(c => c[0] === k)[1] + (k === state.key ? (state.dir > 0 ? " \u25b2" : " \u25bc") : "");
  }
  count.textContent = `${list.length} of ${agents.length} agents`;
  body.replaceChildren();
  if (!list.length) body.append(h("tr", null, h("td", { colspan: cols.length },
    note(agents.length ? "No agents match the current filters." : "No agents recorded."))));
  for (const r of list) {
    const isOpen = openAgents.has(r.i);
    const tr = h("tr", { class: "run", tabindex: "0", "aria-expanded": String(isOpen) },
      h("td", { title: r.id }, h("span", { class: "caret", text: isOpen ? "\u25be" : "\u25b8" }), r.id),
      h("td", null, r.provider || NA, r.model ? h("div", { class: "mute", text: r.model }) : null),
      h("td", { text: r.task || NA }),
      h("td", null, agentBadge(r.status)),
      h("td", { text: r.failure_category || NA }),
      h("td", { class: "n", text: fmtDur(r.duration) }),
      h("td", { class: "n", text: fmtInt(r.total) }));
    const toggle = () => { openAgents.has(r.i) ? openAgents.delete(r.i) : openAgents.add(r.i); renderAgents(); };
    tr.addEventListener("click", toggle);
    tr.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
    body.append(tr);
    if (isOpen) body.append(h("tr", { class: "detail" }, h("td", { colspan: cols.length }, agentDetail(r))));
  }
}
head.replaceChildren(...cols.map(([k, label, cls]) => {
  const btn = h("button", { type: "button", text: label });
  btn.addEventListener("click", () => {
    if (state.key === k) state.dir *= -1; else { state.key = k; state.dir = descFirst.has(k) ? -1 : 1; }
    renderAgents();
  });
  return h("th", { scope: "col", "data-key": k, class: cls || "" }, btn);
}));
const bind = (el, key) => { const f = () => { state[key] = el.value; renderAgents(); }; el.addEventListener("input", f); el.addEventListener("change", f); };
bind(search, "q"); bind(provSel, "provider"); bind(modelSel, "model"); bind(statusSel, "status");
const reset = h("button", { class: "btn", type: "button", text: "reset" });
reset.addEventListener("click", () => {
  for (const el of [search, provSel, modelSel, statusSel]) el.value = "";
  Object.assign(state, { q: "", provider: "", model: "", status: "" });
  renderAgents();
});
renderAgents();

/* ---- records ---- */
const SKIP = ["orchestration_id", "mode", "report_type", "summary", "agents"];
const info = {
  orchestration_id: data.orchestration_id, mode: data.mode, report_type: data.report_type,
  other_fields: Object.fromEntries(Object.entries(data).filter(([k]) => !SKIP.includes(k)))
};

/* ---- page ---- */
const line = h("div", { class: "summary" });
if (!total) {
  line.append("No agents were recorded in this orchestration.");
} else {
  const cls = { good: "ok", warn: "wn", bad: "no" }[rateCls(successPct, 100)] || "";
  line.append(h("b", { text: `${fmtInt(total)} agent${total === 1 ? "" : "s"}` }), ` \u00b7 ${modeLabel} mode`, h("br"),
    h("b", { class: cls, text: `${successPct.toFixed(1)}% success` }),
    `  ${completed} completed` + (failed ? `, ${failed} failed` : "") + (other ? `, ${other} other` : ""));
  const bits = [];
  if (duration != null) bits.push(fmtDur(duration));
  bits.push(fmtTok(totTok) + " tokens");
  line.append(h("br"), h("span", { class: "mute", text: bits.join(" \u00b7 ") }));
}

mount([line, stats([
  ["agents", fmtInt(total), modeLabel],
  ["execution success", total ? successPct.toFixed(1) + "%" : NA, `${completed} of ${total} completed`, total ? rateCls(successPct, 100) : ""],
  ["completed", fmtInt(completed), "agents"],
  ["failed", fmtInt(failed), other ? `${other} other` : "agents", failed ? "bad" : ""],
  ["duration", fmtDur(duration), "total"],
  ["tokens", fmtTok(totTok), `${fmtTok(inTok)} in \u00b7 ${fmtTok(outTok)} out`]])], [
  section("outcome", "Outcome", "How many agents finished in each state.", outcomeBlock()),
  section("tokens", "Tokens", "Input, output and total tokens for the whole run.", tokenBlock()),
  section("timing", "Time by agent", "Wall-clock duration per agent, slowest first.", timeBlock()),
  section("agents", "Agents", "Click a row for the error and benchmark result.",
    h("div", { class: "toolbar" }, search, provSel, modelSel, statusSel, reset, count),
    h("div", { class: "scroll" }, h("table", { class: "tbl" }, h("thead", null, head), body))),
  section("records", "Records", "Identity and settings of this run, and the stored summary.",
    h("div", { class: "stack" }, fold("Orchestration", tree(info), { open: true }), fold("Summary", tree(summaryData))))
]);
"""


