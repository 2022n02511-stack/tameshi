from skilltest.html_theme import build_page

_ARCHIVE_SCRIPT = r"""
/* ---- normalise ---- */
const runs = (Array.isArray(data.runs) ? data.runs : []).map((item, i) => {
  item = obj(item);
  const r = obj(item.record), a = obj(r.agent_result);
  const arts = obj(item.artifacts);
  const e2e = typeof r.end_to_end_success === "boolean"
    ? r.end_to_end_success
    : r.end_to_end_success == null
      && typeof r.agent_success === "boolean"
      && typeof r.evaluation_passed === "boolean"
      ? r.agent_success && r.evaluation_passed
      : false;
  const o = {
    i, item, r, a, arts, e2e,
    id: String(r.run_id ?? "unknown"),
    task: r.task_id ?? r.task ?? "",
    provider: r.provider ?? "",
    model: r.model ?? "",
    condition: r.condition ?? "",
    exec: r.agent_success === true,
    evalPassed: typeof r.evaluation_passed === "boolean" ? r.evaluation_passed : null,
    tokens: num(r._total_tokens ?? a.total_tokens),
    input: num(r._input_tokens ?? a.input_tokens),
    output: num(r._output_tokens ?? a.output_tokens),
    duration: num(a.duration_seconds ?? r.duration),
    started: r.started_at ?? "",
    failure: r.failure_category ?? a.failure_category ?? "",
    experiment: r._experiment_id ?? "",
    source: r._source ?? ""
  };
  o.search = [o.id, o.task, o.provider, o.model, o.condition, o.failure, o.experiment, o.source]
    .join(" ").toLowerCase();
  return o;
});
const experiments = Array.isArray(data.experiments) ? data.experiments : [];

/* token totals stay null when no run reported them, so they render as a dash */
function agg(list) {
  const o = { runs: list.length, exec: 0, evaluated: 0, evalPassed: 0, e2e: 0,
              tokens: null, input: null, output: null, dur: 0, durN: 0 };
  for (const r of list) {
    if (r.exec) o.exec++;
    if (r.evalPassed != null) { o.evaluated++; if (r.evalPassed === true) o.evalPassed++; }
    if (r.e2e) o.e2e++;
    if (r.tokens !== null) o.tokens = (o.tokens ?? 0) + r.tokens;
    if (r.input !== null) o.input = (o.input ?? 0) + r.input;
    if (r.output !== null) o.output = (o.output ?? 0) + r.output;
    if (r.duration != null) { o.dur += r.duration; o.durN++; }
  }
  o.avgDur = o.durN ? o.dur / o.durN : null;
  return o;
}
const ALL = agg(runs);
const by = c => agg(runs.filter(r => r.condition === c));
  function taskSummaryBlock(tasks) {
  if (!Array.isArray(tasks)) return null;

  const validTasks = tasks.filter(task =>
    task && typeof task === "object" &&
    task.summary && typeof task.summary === "object"
  );

  if (!validTasks.length) return null;

  const pct = value =>
    typeof value === "number" && Number.isFinite(value)
      ? (value * 100).toFixed(1) + "%"
      : NA;

  return h("div", { class: "stack" }, validTasks.map(task => {
    const summary = obj(task.summary);
    const taskId = String(task.task_id ?? "unknown");
  const metrics = ["baseline", "skill", "control"].map(condition => {
    const item = obj(summary[condition]);

    return [
      condition,
      `${item.valid_observations ?? 0} / ${item.scheduled_runs ?? 0}`,
      `${item.invalid_observations ?? 0} invalid · coverage ${pct(item.observation_coverage)} · pass ${pct(item.valid_observation_pass_rate)}`
    ];
  });

    return h("div", { class: "stack" },
      h("b", { text: taskId }),
      rows(metrics)
    );
  }));
}
function statisticalComparisonBlock(comparisonData) {
  const comparison = obj(comparisonData);

  if (comparison.status !== "available") {
    return note(String(
      comparison.unavailable_reason ??
      "Statistical comparison data is unavailable."
    ));
  }

  const entries = Object.entries(obj(comparison.comparisons));

  if (!entries.length) {
    return note("No comparison results are available.");
  }

  const display = value => value == null ? "N/A" : String(value);

  return h("div", { class: "stack" },
    h("p", {
      text: `Method: ${display(comparison.method)} | ` +
        `Confidence: ${display(comparison.confidence_level)} | ` +
        `Bootstrap resamples: ${display(comparison.bootstrap_resamples)}`
    }),
    ...entries.map(([name, result]) => {
      const r = obj(result);

      return h("div", { class: "stack" },
        h("b", { text: name.replace(/_/g, " ").toUpperCase() }),
        rows([
          ["Priority", display(r.priority)],
          ["Comparator", display(r.comparator)],
          ["Effect", `${display(r.effect_pp)} pp`],
          ["95% confidence interval",
            `[${display(r.ci_lower_pp)}, ${display(r.ci_upper_pp)}]`],
          ["Verdict", display(r.verdict)],
          ["Inference status", display(r.inference_status)],
          ["Contributing tasks", display(r.contributing_tasks)],
          ["Matched pairs", display(r.matched_pairs)],
          ["Scheduled pairs", display(r.scheduled_pairs)],
          ["Excluded pairs", display(r.excluded_pairs)],
          ["Pair coverage", display(r.pair_coverage)]
        ])
      );
    })
  );
}

/* ---- run blocks ---- */
function artifact(art, label) {
  if (!art || typeof art !== "object") return note(label + " not recorded.");
  const has = typeof art.content === "string" && art.content;
  return has ? code(art.content)
    : note(art.status === "available" ? label + " is empty." : label + " is " + (art.status || "unavailable") + ".");
}
function workspaceBlock(run) {
  const w = run.arts.workspace;
  if (!w || typeof w !== "object") return note("Workspace not recorded.");
  const files = Array.isArray(w.files) ? w.files : [];
  return h("div", null,
    h("div", { class: "note", text: `${w.status || "unknown"}${w.path ? "  " + w.path : ""}  ${files.length} files` }),
    files.length ? h("ul", { class: "files" }, files.map(f => h("li", { text: String(f) }))) : null);
}
function runFacts(run) {
  return kv([
    ["run", run.id], ["task", run.task || NA], ["provider", run.provider || NA], ["model", run.model || NA],
    ["condition", run.condition || NA], ["started", fmtDate(run.started)],
    ["execution", run.exec ? "success" : "failed"],
    ["evaluation", run.evalPassed == null ? "not evaluated" : run.evalPassed ? "passed" : "failed"],
    ["end to end", run.e2e ? "success" : "failure"], ["failure", run.failure || "none"],
    ["tokens in/out/total", `${fmtInt(run.input)} / ${fmtInt(run.output)} / ${fmtInt(run.tokens)}`],
    ["duration", fmtDur(run.duration)],
    ["experiment", run.experiment || "standalone"], ["source", run.source || NA],
    ["result file", (run.arts.result || {}).path || run.r._result_file || NA],
    ["workspace", run.r.workspace || NA]
  ]);
}
function runDetail(run) {
  const st = k => String(obj(run.arts[k]).status || "unknown");
  return h("div", { class: "stack" },
    runFacts(run),
    fold("Prompt", artifact(run.arts.prompt, "Prompt"), { meta: st("prompt") }),
    fold("Response", artifact(run.arts.agent_response, "Agent response"), { meta: st("agent_response") }),
    fold("Workspace", workspaceBlock(run), { meta: st("workspace") }),
    fold("Raw JSON", code(JSON.stringify(run.item, null, 2))));
}

/* ---- overview ---- */
function conditionsBlock() {
  const conds = [...new Set([...CONDS, ...runs.map(r => r.condition).filter(Boolean)])]
    .filter(c => runs.some(r => r.condition === c));
  if (!conds.length) return note("No condition data recorded.");
  return h("div", { class: "rows" }, conds.map(c => {
    const a = by(c);
    return h("div", { class: "row" }, h("div", null, tag(c)), tbar(a.e2e, a.runs, rateCls(a.e2e, a.runs)),
      h("div", { class: "num", text: `${fmtPct(a.e2e, a.runs)}  ${a.e2e}/${a.runs}  \u00b7  ${fmtTok(a.tokens)} tokens` }));
  }));
}
function ledgerBlock() {
  const byPM = {};
  for (const r of runs) {
    if (r.tokens === null) continue;
    const k = [r.provider, r.model].filter(Boolean).join(" \u00b7 ") || "unknown";
    byPM[k] = (byPM[k] || 0) + r.tokens;
  }
  const e = Object.entries(byPM).sort((x, y) => y[1] - x[1]).map(([k, v]) => [k, v, fmtTok(v)]);
  return e.length ? rows(e) : note("No token usage recorded.");
}
function failuresBlock() {
  const fails = {};
  for (const r of runs) if (r.failure) fails[r.failure] = (fails[r.failure] || 0) + 1;
  const e = Object.entries(fails).sort((x, y) => y[1] - x[1]).map(([k, v]) => [k, v, String(v), "bad"]);
  return e.length ? rows(e) : note("No categorized failures recorded.");
}

/* text heatmap: one row per weekday, one column per week, shade = token volume */
function heatmapBlock() {
  const daily = {};
  for (const r of runs) {
    if (!r.started || r.tokens == null) continue;
    const d = new Date(r.started);
    if (isNaN(d)) continue;
    const k = d.toISOString().slice(0, 10);
    daily[k] = (daily[k] || 0) + r.tokens;
  }
  if (!Object.keys(daily).length) return note("No dated token usage recorded.");

  const now = new Date();
  const today = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
  const wd = (new Date(today).getUTCDay() + 6) % 7;
  const start = today - (wd + 77) * 864e5;
  const vals = Object.values(daily).filter(v => v > 0).sort((a, b) => a - b);
  const cuts = vals.length ? [1, 2, 3].map(i => vals[Math.min(vals.length - 1, Math.floor(vals.length * i / 4))]) : [];
  const level = v => (v <= 0 ? 0 : 1 + cuts.filter(c => v >= c).length);
  const SHADE = ["\u00b7", "\u2591", "\u2592", "\u2593", "\u2588"];
  const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];

  const lines = DAYS.map((name, d) => {
    const cells = [];
    for (let w = 0; w < 12; w++) {
      const t = start + (w * 7 + d) * 864e5;
      if (t > today) { cells.push(h("span", { text: "  " })); continue; }
      const key = new Date(t).toISOString().slice(0, 10);
      const v = daily[key] || 0, l = level(v);
      cells.push(h("span", { class: l ? "on" : "off", title: `${key}: ${fmtTok(v)} tokens`, text: SHADE[l] + " " }));
    }
    return h("div", { class: "tb" }, h("span", { class: "mute", text: name + "  " }), cells);
  });
  return h("div", null, lines,
    h("div", { class: "note", text: "less " + SHADE.join(" ") + " more" }));
}

/* ---- runs table ---- */
const state = { q: "", provider: "", model: "", cond: "", result: "", key: "started", dir: -1, limit: 50 };
const openRuns = new Set();
const cols = [["id", "Run"], ["task", "Task"], ["condition", "Condition"], ["pm", "Provider \u00b7 model"],
  ["result", "Result"], ["tokens", "Tokens", "n"], ["duration", "Time", "n"], ["started", "Started"]];
const getter = { id: r => r.id, task: r => r.task, condition: r => r.condition,
  pm: r => (r.provider + " " + r.model).trim(), result: r => (r.e2e ? 1 : 0),
  tokens: r => r.tokens, duration: r => r.duration, started: r => r.started };
const descFirst = new Set(["result", "tokens", "duration", "started"]);

const search = h("input", { id: "search", type: "search", placeholder: "search runs  ( / )", "aria-label": "Search runs" });
const choices = (field, label) => h("select", { "aria-label": label }, h("option", { value: "", text: label }),
  [...new Set(runs.map(r => r[field]).filter(Boolean))].sort().map(v => h("option", { value: v, text: v })));
const provSel = choices("provider", "all providers");
const modelSel = choices("model", "all models");
const condSel = choices("condition", "all conditions");
const resSel = h("select", { "aria-label": "Result" }, h("option", { value: "", text: "any result" }),
  h("option", { value: "pass", text: "pass only" }), h("option", { value: "fail", text: "fail only" }));
const count = h("span", { class: "count" });
const head = h("tr"), body = h("tbody"), more = h("button", { class: "btn more", type: "button", hidden: true });

function renderRuns() {
  const q = state.q.trim().toLowerCase();
  let list = runs.filter(r =>
    (!q || r.search.includes(q)) &&
    (!state.provider || r.provider === state.provider) &&
    (!state.model || r.model === state.model) &&
    (!state.cond || r.condition === state.cond) &&
    (!state.result || (state.result === "pass") === r.e2e));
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
  count.textContent = `${list.length} of ${runs.length} runs`;
  body.replaceChildren();
  if (!list.length) body.append(h("tr", null, h("td", { colspan: cols.length }, note(runs.length ? "No runs match the current filters." : "No runs recorded."))));
  for (const run of list.slice(0, state.limit)) {
    const isOpen = openRuns.has(run.i);
    const tr = h("tr", { class: "run", tabindex: "0", "aria-expanded": String(isOpen) },
      h("td", { title: run.id }, h("span", { class: "caret", text: isOpen ? "\u25be" : "\u25b8" }), run.id.slice(0, 12)),
      h("td", { text: run.task || NA }),
      h("td", null, tag(run.condition)),
      h("td", null, run.provider || NA, run.model ? h("div", { class: "mute", text: run.model }) : null),
      h("td", null, badge(run.e2e)),
      h("td", { class: "n", text: fmtTok(run.tokens) }), h("td", { class: "n", text: fmtDur(run.duration) }),
      h("td", { text: fmtDate(run.started) }));
    const toggle = () => { openRuns.has(run.i) ? openRuns.delete(run.i) : openRuns.add(run.i); renderRuns(); };
    tr.addEventListener("click", toggle);
    tr.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
    body.append(tr);
    if (isOpen) body.append(h("tr", { class: "detail" }, h("td", { colspan: cols.length }, runDetail(run))));
  }
  more.hidden = list.length <= state.limit;
  more.textContent = `show more (${list.length - state.limit} remaining)`;
}
head.replaceChildren(...cols.map(([k, label, cls]) => {
  const btn = h("button", { type: "button", text: label });
  btn.addEventListener("click", () => {
    if (state.key === k) state.dir *= -1; else { state.key = k; state.dir = descFirst.has(k) ? -1 : 1; }
    renderRuns();
  });
  return h("th", { scope: "col", "data-key": k, class: cls || "" }, btn);
}));
const bind = (el, key) => { const f = () => { state[key] = el.value; state.limit = 50; renderRuns(); }; el.addEventListener("input", f); el.addEventListener("change", f); };
bind(search, "q"); bind(provSel, "provider"); bind(modelSel, "model"); bind(condSel, "cond"); bind(resSel, "result");
const reset = h("button", { class: "btn", type: "button", text: "reset" });
reset.addEventListener("click", () => {
  for (const el of [search, provSel, modelSel, condSel, resSel]) el.value = "";
  Object.assign(state, { q: "", provider: "", model: "", cond: "", result: "", limit: 50 });
  renderRuns();
});
more.addEventListener("click", () => { state.limit += 50; renderRuns(); });

/* ---- experiments table ---- */
const openExp = new Set();
const expSearch = h("input", { type: "search", placeholder: "search experiments", "aria-label": "Search experiments" });
const expCount = h("span", { class: "count" });
const expBody = h("tbody");
const EXP_COLS = [["Experiment"], ["Task"], ["Provider \u00b7 model"], ["Runs", "n"], ["End to end"], ["Tokens", "n"], ["Status"]];

function showRuns(id) {
  search.value = id;
  for (const el of [provSel, modelSel, condSel, resSel]) el.value = "";
  Object.assign(state, { q: id, provider: "", model: "", cond: "", result: "", limit: 50 });
  renderRuns();
  document.getElementById("runs").scrollIntoView();
}
function renderExperiments() {
  const q = expSearch.value.trim().toLowerCase();
  const list = experiments.map((item, i) => ({ item: obj(item), i })).filter(({ item }) => {
    const s = obj(item.summary);
    const taskNames = Array.isArray(s.tasks)
  ? s.tasks.map(task => obj(task).task_id).join(" ")
  : "";

  return !q || [s.id, s.task, s.provider, s.model, s.status, taskNames]
    .join(" ").toLowerCase().includes(q);
    });
  expCount.textContent = `${list.length} of ${experiments.length} experiments`;
  expBody.replaceChildren();
  if (!list.length) expBody.append(h("tr", null, h("td", { colspan: EXP_COLS.length },
    note(experiments.length ? "No experiments match." : "No experiments recorded."))));
  for (const { item, i } of list) {
    const s = obj(item.summary), arts = obj(item.artifacts);
    const id = String(s.id ?? "unknown");
    const linked = runs.filter(r => r.experiment && r.experiment === s.id);
    const a = agg(linked);
    const isOpen = openExp.has(i);
    const tr = h("tr", { class: "run", tabindex: "0", "aria-expanded": String(isOpen) },
      h("td", { title: id }, h("span", { class: "caret", text: isOpen ? "\u25be" : "\u25b8" }), "E" + String(i + 1).padStart(2, "0") + "  ", h("span", { class: "mute", text: id.slice(0, 16) })),
      h("td", {text: s.experiment_type === "suite"
        ? (s.task || `Suite (${(s.tasks || []).length} tasks)`)
        : (s.task || s.task_id || "unknown task")
      }),
      h("td", null, s.provider || NA, s.model ? h("div", { class: "mute", text: s.model }) : null),
      h("td", { class: "n", text: String(s.run_count ?? linked.length) }),
      h("td", null, linked.length
        ? h("span", null, tbar(a.e2e, a.runs, rateCls(a.e2e, a.runs), 10), "  " + fmtPct(a.e2e, a.runs))
        : NA),
      h("td", { class: "n", text: fmtTok(a.tokens) }),
      h("td", { text: String(s.status ?? "unknown") }));
    const toggle = () => { openExp.has(i) ? openExp.delete(i) : openExp.add(i); renderExperiments(); };
    tr.addEventListener("click", toggle);
    tr.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
    expBody.append(tr);
    if (isOpen) expBody.append(h("tr", { class: "detail" }, h("td", { colspan: EXP_COLS.length },
      h("div", { class: "stack" },
        kv([["experiment", id], ["task", s.task || NA], ["provider", s.provider || NA], ["model", s.model || NA],
          ["status", String(s.status ?? "unknown")], ["runs", String(s.run_count ?? linked.length)],
          ["repetitions", s.repetitions != null ? String(s.repetitions) : NA],
          ["record", String(obj(arts.experiment).status || "unknown")],
          ["manifest", String(obj(arts.manifest).status || "unknown")]]),
        taskSummaryBlock(s.tasks) || note("No per-task summaries recorded."),
        section(
          "statistical-comparison",
          "Statistical comparison",
          "Independent comparison calculated from this experiment's original artifact.",
          statisticalComparisonBlock(item.statistical_comparison)
        ),
        h("div", null, h("button", { class: "btn", type: "button", text: "view runs", onclick: () => showRuns(id) })),
        fold("Raw JSON", code(JSON.stringify(item, null, 2)))))));
  }
}
expSearch.addEventListener("input", renderExperiments);

/* ---- records ---- */
const filled = v => !!v && typeof v === "object" && Object.keys(v).length > 0;

/* ---- page ---- */
const f = obj(data.filters);
const meta = ["generated " + fmtDate(data.generated_at)];
if (f.provider) meta.push(f.provider);
if (f.model) meta.push(f.model);
if (!f.provider && !f.model) meta.push("all providers and models");

const b = by("baseline"), s = by("skill");
const line = h("div", { class: "summary" });
if (!runs.length) {
  line.append("No runs were found in this archive.");
} else {
  line.append(h("b", { text: `${fmtInt(ALL.runs)} runs` }), ` \u00b7 ${fmtPct(ALL.e2e, ALL.runs)} passed end to end`);
  if (b.runs && s.runs) {
    const d = 100 * (s.e2e / s.runs - b.e2e / b.runs);
    line.append(h("br"), "skill ", h("b", { text: fmtPct(s.e2e, s.runs) }), " vs baseline ", h("b", { text: fmtPct(b.e2e, b.runs) }), "  ",
      h("b", { class: d > 0 ? "ok" : d < 0 ? "no" : "", text: (d >= 0 ? "+" : "\u2212") + Math.abs(d).toFixed(1) + " pts" }));
  }
  if (ALL.runs < 30) line.append(h("br"), h("span", { class: "mute", text: "small sample: descriptive only, not statistically significant" }));
}
line.append(h("br"), h("span", { class: "mute", text: meta.join(" \u00b7 ") }));

renderRuns();
renderExperiments();

mount([line, stats([
  ["runs", fmtInt(ALL.runs), `${fmtInt(experiments.length)} experiments`],
  ["execution", fmtPct(ALL.exec, ALL.runs), `${ALL.exec} of ${ALL.runs}`, rateCls(ALL.exec, ALL.runs)],
  ["evaluation", fmtPct(ALL.evalPassed, ALL.evaluated), `${ALL.evalPassed} of ${ALL.evaluated} evaluated`, rateCls(ALL.evalPassed, ALL.evaluated)],
  ["end to end", fmtPct(ALL.e2e, ALL.runs), `${ALL.e2e} of ${ALL.runs}`, rateCls(ALL.e2e, ALL.runs)],
  ["tokens", fmtTok(ALL.tokens), `${fmtTok(ALL.input)} in \u00b7 ${fmtTok(ALL.output)} out`],
  ["avg time", fmtDur(ALL.avgDur), "per agent run"]])], [
  section("conditions", "Conditions", "Share of runs that executed and passed evaluation.", conditionsBlock()),
  section("tokens", "Token ledger", "Total tokens by provider and model.", ledgerBlock()),
  section("failures", "Failures", "Runs carrying a failure category.", failuresBlock()),
  section("activity", "Activity", "Daily token totals over the last twelve weeks. Darker means busier.", heatmapBlock()),
  section("experiments", "Experiments", "Click a row for details and a link to its runs.",
    h("div", { class: "toolbar" }, expSearch, expCount),
    h("div", { class: "scroll" }, h("table", { class: "tbl" },
      h("thead", null, h("tr", null, EXP_COLS.map(([label, cls]) =>
        h("th", { scope: "col", class: cls || "", style: "padding:7px 12px 7px 0", text: label })))),
      expBody))),
  section("runs", "Runs", "Click a row for prompt, response and workspace.",
    h("div", { class: "toolbar" }, search, provSel, modelSel, condSel, resSel, reset, count),
    h("div", { class: "scroll" }, h("table", { class: "tbl" }, h("thead", null, head), body)), more),
  section("records", "Records", "What was discovered in the archive, and any problems found reading it.",
    h("div", { class: "stack" },
      fold("Archive inventory", tree(data.inventory || {}), { open: filled(data.inventory) }),
      fold("Issues", tree(data.issues || {}), { open: filled(data.issues) })))
]);
"""
