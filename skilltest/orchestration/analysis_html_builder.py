from skilltest.html_theme import build_page

_ANALYSIS_SCRIPT = r"""
/* ---- normalise ---- */
const agents = (Array.isArray(data.agents) ? data.agents : []).map((a, i) => {
  a = obj(a);
  const o = {
    i, a,
    id: String(a.agent_id ?? "agent-" + (i + 1)),
    provider: a.provider ?? "",
    model: a.model ?? "",
    file: a.result_file ?? "",
    status: String(a.status ?? "unknown"),
    failure_category: String(a.failure_category ?? ""),
    duration: num(a.duration_seconds),
    input: num(a.input_tokens), output: num(a.output_tokens), total: num(a.total_tokens),
    error: a.error ? String(a.error) : "",
    response: a.response == null ? "" : String(a.response),
    tool_calls: Array.isArray(a.tool_calls) ? a.tool_calls : []
  };
  o.search = [
    o.id, o.provider, o.model, o.file, o.status, o.failure_category, o.error, o.response,
    ...o.tool_calls.map(call => obj(call).name ?? "")
  ].join(" ").toLowerCase();
  return o;
});

const sumOf = f => {
  const k = agents.map(x => x[f]).filter(v => v != null);
  return k.length ? k.reduce((s, v) => s + v, 0) : null;
};
const total = num(data.total_agents) ?? agents.length;
const completed = num(data.completed) ?? agents.filter(x => x.status === "completed").length;
const failed = num(data.failed) ?? agents.filter(x => x.status === "failed").length;
const other = Math.max(0, total - completed - failed);
const successPct = num(data.success_rate) ?? (total ? 100 * completed / total : 0);
const duration = num(data.total_duration_seconds);
const inTok = num(data.input_tokens) ?? sumOf("input");
const outTok = num(data.output_tokens) ?? sumOf("output");
const totTok = num(data.total_tokens) ?? sumOf("total");
const runStatus = String(data.status ?? "unknown");

const agentCls = s => (s === "completed" ? "ok" : s === "failed" ? "no" : "wn");
const runCls = s => (s === "completed" ? "good" : s === "failed" ? "bad" : s === "partial" ? "warn" : "");
const agentBadge = s => h("span", { class: "badge " + agentCls(s), text: s });

/* ---- agent blocks ---- */
function toolsBlock(agent) {
  if (!agent.tool_calls.length) return note("No tool calls recorded for this agent.");
  return h("div", { class: "stack" }, agent.tool_calls.map((c, i) => {
    const o = obj(c);
    const failed = o.success === false || !!o.error;
    const dur = num(o.duration_seconds);
    return fold(
      h("span", null, `${i + 1}. ${o.name ?? "tool"}  `,
        failed ? h("span", { class: "no", text: "failed" }) : null),
      code(JSON.stringify(c, null, 2)),
      { meta: dur != null ? fmtDur(dur) : null });
  }));
}
function agentFacts(r) {
  return kv([
    ["agent", r.id], ["provider", r.provider || NA], ["model", r.model || NA],
    ["status", r.status], ["failure category", r.failure_category || NA], ["duration", fmtDur(r.duration)],
    ["tokens in/out/total", `${fmtInt(r.input)} / ${fmtInt(r.output)} / ${fmtInt(r.total)}`],
    ["result file", r.file || NA]
  ]);
}
function agentDetail(r) {
  return h("div", { class: "stack" },
    agentFacts(r),
    fold("Error", r.error ? code(r.error, true) : note("No error recorded for this agent."), { open: !!r.error }),
    fold("Response", r.response ? code(r.response) : note("No response recorded for this agent.")),
    fold("Tool calls", toolsBlock(r), { meta: String(r.tool_calls.length) }),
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
  const maxTok = Math.max(inTok || 0, outTok || 0, totTok || 0);
  const run = maxTok
    ? rows([["input", inTok || 0, fmtInt(inTok)], ["output", outTok || 0, fmtInt(outTok)], ["total", totTok || 0, fmtInt(totTok)]])
    : note("No token usage recorded.");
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
const cols = [["id", "Agent"], ["pm", "Provider \u00b7 model"], ["file", "Result file"],
  ["status", "Status"], ["failure_category", "Failure category"], ["duration", "Time", "n"], ["total", "Tokens", "n"]];
const getter = { id: r => r.id, pm: r => (r.provider + " " + r.model).trim(), file: r => r.file,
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
      h("td", { title: r.file, text: r.file ? r.file.split(/[\\/]/).pop() : NA }),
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
const runInfo = { run_id: data.run_id, status: data.status, started_at: data.started_at, generated_at: data.generated_at };
const rest = Object.fromEntries(Object.entries(data).filter(([k]) => k !== "agents" && !(k in runInfo)));

/* ---- page ---- */
const verdictCls = { completed: "ok", failed: "no" }[runStatus] || "wn";
const line = h("div", { class: "summary" });
if (!total) {
  line.append("No agents were recorded in this analysis run.");
} else {
  let t = `  ${completed} of ${total} agent${total === 1 ? "" : "s"} completed`
    + (failed ? `, ${failed} failed` : "") + (other ? `, ${other} other` : "")
    + ` \u00b7 ${successPct.toFixed(1)}% success`;
  if (duration != null) t += ` \u00b7 ${fmtDur(duration)}`;
  if (totTok != null) t += ` \u00b7 ${fmtTok(totTok)} tokens`;
  line.append(h("b", { class: verdictCls, text: runStatus.toUpperCase() }), t);
}

mount([line, stats([
  ["status", runStatus.toUpperCase(), "run state", runCls(runStatus)],
  ["agents", fmtInt(total), `${completed} completed`],
  ["execution success", total ? successPct.toFixed(1) + "%" : NA, `${completed} of ${total}`, total ? rateCls(successPct, 100) : ""],
  ["failed", fmtInt(failed), other ? `${other} other` : "agents", failed ? "bad" : ""],
  ["duration", fmtDur(duration), "total"],
  ["tokens", fmtTok(totTok), `${fmtTok(inTok)} in \u00b7 ${fmtTok(outTok)} out`]])], [
  section("outcome", "Outcome", "How many agents finished in each state.", outcomeBlock()),
  section("tokens", "Tokens", "Input, output and total tokens for the run.", tokenBlock()),
  section("timing", "Time by agent", "Wall-clock duration per agent, slowest first.", timeBlock()),
  section("agents", "Agents", "Click a row for the error, response and tool calls.",
    h("div", { class: "toolbar" }, search, provSel, modelSel, statusSel, reset, count),
    h("div", { class: "scroll" }, h("table", { class: "tbl" }, h("thead", null, head), body))),
  section("records", "Records", "Run identity and everything else stored in the report.",
    h("div", { class: "stack" }, fold("Run", tree(runInfo), { open: true }), fold("Totals", tree(rest))))
]);
"""
