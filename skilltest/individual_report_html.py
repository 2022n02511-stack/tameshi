from skilltest.html_theme import build_page

_INDIVIDUAL_SCRIPT = r"""
const isRun = data.report_type === "benchmark_run";
const rawItems = isRun ? (data.run ? [data.run] : []) : (Array.isArray(data.runs) ? data.runs : []);

const runs = rawItems.map((item, i) => {
  item = obj(item);
  const r = obj(item.record), a = obj(r.agent_result), arts = obj(item.artifacts);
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
    tools: Array.isArray(a.tool_calls) ? a.tool_calls : [],
    evalOut: r.evaluation_output ?? "",
    evalErr: r.evaluation_error ?? ""
  };
  o.search = [o.id, o.task, o.provider, o.model, o.condition, o.failure].join(" ").toLowerCase();
  return o;
});

function agg(list) {
  const o = { runs: list.length, exec: 0, evaluated: 0, evalPassed: 0, e2e: 0,
              tokens: 0, input: 0, output: 0, dur: 0, durN: 0 };
  for (const r of list) {
    if (r.exec) o.exec++;
    if (r.evalPassed != null) { o.evaluated++; if (r.evalPassed === true) o.evalPassed++; }
    if (r.e2e) o.e2e++;
    o.tokens += r.tokens || 0; o.input += r.input || 0; o.output += r.output || 0;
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
        `${item.valid_observations ?? 0} valid / ${item.scheduled_runs ?? 0} scheduled`,
        `${item.invalid_observations ?? 0} invalid`,
        `coverage ${pct(item.observation_coverage)} · pass ${pct(item.valid_observation_pass_rate)}`
      ];
    });

    return h("div", { class: "stack" },
      h("b", { text: taskId }),
      rows(metrics)
    );
  }));
}
function statisticalComparisonSection() {
  const comparisonData = obj(data.statistical_comparison);
  const status = comparisonData.status ?? "unavailable";

  if (status !== "available") {
    const reason = comparisonData.unavailable_reason
      ?? "Statistical comparison data is unavailable.";

    return section(
      "statistical-comparison",
      "Statistical comparison",
      "Paired skill comparisons with hierarchical bootstrap confidence intervals.",
      note(String(reason))
    );
  }

  const comparisons = obj(comparisonData.comparisons);
  const entries = Object.entries(comparisons);

  if (!entries.length) {
    return section(
      "statistical-comparison",
      "Statistical comparison",
      "Paired skill comparisons with hierarchical bootstrap confidence intervals.",
      note("No comparison results are available.")
    );
  }

  const display = value =>
    value == null ? "N/A" : String(value);

  const coverage = value =>
    typeof value === "number" && Number.isFinite(value)
      ? (value * 100).toFixed(1) + "%"
      : "N/A";

  const blocks = entries.map(([name, result]) => {
    const r = obj(result);

    const ci = `[${display(r.ci_lower_pp)}, ${display(r.ci_upper_pp)}]`;

    const facts = [
      ["Priority", display(r.priority)],
      ["Comparator", display(r.comparator)],
      ["Effect", `${display(r.effect_pp)} pp`],
      ["95% confidence interval", ci],
      ["Verdict", display(r.verdict)],
      ["Inference status", display(r.inference_status)],
      ["Contributing tasks", display(r.contributing_tasks)],
      ["Matched pairs", display(r.matched_pairs)],
      ["Scheduled pairs", display(r.scheduled_pairs)],
      ["Excluded pairs", display(r.excluded_pairs)],
      ["Pair coverage", coverage(r.pair_coverage)]
    ];

    const exclusions = obj(r.exclusions_by_reason);
    const exclusionRows = Object.entries(exclusions)
      .map(([reason, count]) => [reason, display(count)]);

    const perTask = Array.isArray(r.per_task)
      ? r.per_task
      : [];

    const taskRows = perTask
      .filter(task => task && typeof task === "object")
      .map(task => [
        String(task.task_id ?? "unknown"),
        `${display(task.effect_pp)} pp`,
        `matched: ${display(task.matched_pairs)}`
      ]);

    return h("div", { class: "stack" },
      h("b", { text: name.replace(/_/g, " ").toUpperCase() }),
      rows(facts),
      exclusionRows.length
        ? h("div", { class: "stack" },
            h("b", { text: "Exclusions by reason" }),
            rows(exclusionRows))
        : null,
      taskRows.length
        ? h("div", { class: "stack" },
            h("b", { text: "Per-task results" }),
            rows(taskRows))
        : null
    );
  });

  return section(
    "statistical-comparison",
    "Statistical comparison",
    `${comparisonData.method ?? "Statistical method"} · ` +
      `${display(comparisonData.confidence_level * 100)}% confidence level · ` +
      `${display(comparisonData.bootstrap_resamples)} resamples`,
    h("div", { class: "stack" },
      ...blocks,
      note("Tasks are equally weighted. Confidence intervals use hierarchical paired bootstrap.")
    )
  );
}
/* ---- run blocks, shared by the single-run page and expanded table rows ---- */
function artifact(art, label) {
  if (!art || typeof art !== "object") return note(label + " not recorded.");
  const has = typeof art.content === "string" && art.content;
  return has ? code(art.content)
    : note(art.status === "available" ? label + " is empty." : label + " is " + (art.status || "unavailable") + ".");
}
function toolsBlock(run) {
  if (!run.tools.length) return note("No tool calls recorded.");
  return h("div", { class: "stack" }, run.tools.map((c, i) => {
    c = obj(c);
    const failed = c.success === false || !!c.error;
    return fold(
      h("span", null, `${i + 1}. ${c.name ?? "tool"}  `, h("span", { class: failed ? "no" : "ok", text: failed ? "failed" : "ok" })),
      h("div", { class: "stack" },
        kv([["duration", fmtDur(num(c.duration_seconds))], ["error", c.error ? String(c.error) : "none"]]),
        code(JSON.stringify(c.arguments ?? {}, null, 2))),
      { meta: fmtDur(num(c.duration_seconds)) });
  }));
}
function evalBlock(run) {
  const out = typeof run.evalOut === "string" ? run.evalOut : JSON.stringify(run.evalOut, null, 2);
  return h("div", { class: "stack" },
    out ? code(out) : note("No evaluator output recorded."),
    run.evalErr ? code(String(run.evalErr), true) : null);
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
    ["result file", (run.arts.result || {}).path || run.r._result_file || NA],
    ["workspace", run.r.workspace || NA]
  ]);
}
function runDetail(run) {
  const failedEval = run.exec && run.evalPassed === false;
  return h("div", { class: "stack" },
    runFacts(run),
    fold("Evaluation", evalBlock(run), { open: failedEval }),
    fold("Tool calls", toolsBlock(run), { meta: String(run.tools.length) }),
    fold("Prompt", artifact(run.arts.prompt, "Prompt")),
    fold("Response", artifact(run.arts.agent_response, "Agent response")),
    fold("Workspace", workspaceBlock(run)),
    fold("Raw JSON", code(JSON.stringify(run.item, null, 2))));
}

/* ---- single run ---- */
function buildRun() {
  const r = runs[0];
  if (!r) return mount([h("div", { class: "summary", text: "No run data was found in this report." })], []);

  const verdict = r.e2e ? ["PASSED", "ok"] : !r.exec ? ["FAILED", "no"] : r.evalPassed === false ? ["TESTS FAILED", "wn"] : ["NOT PASSED", "no"];
  const line = h("div", { class: "summary" },
    h("b", { class: verdict[1], text: verdict[0] }),
    "  " + [r.task, r.condition, r.model].filter(Boolean).join(" \u00b7 "),
    h("br"),
    h("span", { class: "mute", text: [fmtDur(r.duration), r.tokens != null ? fmtTok(r.tokens) + " tokens" : null,
      `${r.tools.length} tool call${r.tools.length === 1 ? "" : "s"}`].filter(Boolean).join(" \u00b7 ") }));

  const st = (name, ok, label) => [name, ok === null ? 0 : 1, label, ok === null ? "" : ok ? "good" : "bad"];
  const mt = Math.max(r.input || 0, r.output || 0, r.tokens || 0);
  const calls = r.tools.map(obj).map((c, i) => [
    String(c.name ?? "tool " + (i + 1)), num(c.duration_seconds) || 0,
    (c.success === false || c.error ? "failed  " : "") + fmtDur(num(c.duration_seconds)),
    c.success === false || c.error ? "bad" : ""]);

  const secs = [
    section("stages", "Stages", "How far the run got.", rows([
      st("execution", r.exec, r.exec ? "ok" : "failed"),
      st("evaluation", r.evalPassed, r.evalPassed == null ? "n/a" : r.evalPassed ? "passed" : "failed"),
      st("end to end", r.e2e, r.e2e ? "pass" : "fail")])),
    section("tokens", "Tokens", "Input, output and total.", mt ? rows([
      ["input", r.input || 0, fmtInt(r.input)], ["output", r.output || 0, fmtInt(r.output)],
      ["total", r.tokens || 0, fmtInt(r.tokens)]]) : note("No token usage recorded.")),
    section("tools", "Tool calls", "Time in each call, in order.",
      calls.length ? rows(calls) : note("No tool calls recorded."), toolsBlock(r)),
    section("evaluation", "Evaluation", "Evaluator output and errors.", evalBlock(r)),
    section("prompt", "Prompt", "Sent to the agent.", fold("Prompt", artifact(r.arts.prompt, "Prompt"))),
    section("response", "Response", "Final agent response.", fold("Response", artifact(r.arts.agent_response, "Agent response"), { open: true })),
    section("workspace", "Workspace", "Files left by the run.", workspaceBlock(r)),
    section("record", "Record", "Fields stored for this run.", runFacts(r), h("div", { style: "margin-top:12px" },
      fold("Raw JSON", code(JSON.stringify(r.item, null, 2)))))
  ];

  mount([line, stats([
    ["result", r.e2e ? "PASS" : "FAIL", "end to end", r.e2e ? "good" : "bad"],
    ["execution", r.exec ? "OK" : "FAILED", "agent run", r.exec ? "good" : "bad"],
    ["evaluation", r.evalPassed == null ? "N/A" : r.evalPassed ? "PASSED" : "FAILED", r.evalPassed == null ? "not evaluated" : "tests", r.evalPassed == null ? "" : r.evalPassed ? "good" : "bad"],
    ["tokens", fmtTok(r.tokens), `${fmtTok(r.input)} in \u00b7 ${fmtTok(r.output)} out`],
    ["duration", fmtDur(r.duration), r.condition || ""]])], secs);
}

/* ---- experiment ---- */
function buildExperiment() {
  if (!runs.length) {
    const taskBlock = taskSummaryBlock(obj(data.summary).tasks);

    const sections = [];

    if (taskBlock) {
      sections.push(
        section(
          "tasks",
          "Per-task summaries",
          "Observation coverage and pass rates for each task.",
          taskBlock
        )
      );
    }

    sections.push(statisticalComparisonSection());

    return mount(
      [h("div", {
        class: "summary",
        text: "No runs were recorded in this experiment."
      })],
      sections
    );
  }

  const b = by("baseline"), s = by("skill");
  const line = h("div", { class: "summary" },
    h("b", { text: `${fmtInt(ALL.runs)} runs` }), ` \u00b7 ${fmtPct(ALL.e2e, ALL.runs)} passed end to end`);
  if (b.runs && s.runs) {
    const d = 100 * (s.e2e / s.runs - b.e2e / b.runs);
    line.append(h("br"), "skill ", h("b", { text: fmtPct(s.e2e, s.runs) }), " vs baseline ", h("b", { text: fmtPct(b.e2e, b.runs) }), "  ",
      h("b", { class: d > 0 ? "ok" : d < 0 ? "no" : "", text: (d >= 0 ? "+" : "\u2212") + Math.abs(d).toFixed(1) + " pts" }));
  }
  if (ALL.runs < 30) line.append(h("br"), h("span", { class: "mute", text: "small sample: descriptive only, not statistically significant" }));

  const conds = [...new Set([...CONDS, ...runs.map(r => r.condition).filter(Boolean)])].filter(c => runs.some(r => r.condition === c));
  const condRows = h("div", { class: "rows" }, conds.map(c => {
    const a = by(c);
    return h("div", { class: "row" }, h("div", null, tag(c)), tbar(a.e2e, a.runs, rateCls(a.e2e, a.runs)),
      h("div", { class: "num", text: `${fmtPct(a.e2e, a.runs)}  ${a.e2e}/${a.runs}  \u00b7  ${fmtTok(a.tokens)} tokens` }));
  }));

  const fails = {};
  for (const r of runs) if (r.failure) fails[r.failure] = (fails[r.failure] || 0) + 1;
  const fe = Object.entries(fails).sort((x, y) => y[1] - x[1]).map(([k, v]) => [k, v, String(v), "bad"]);

  /* runs table */
  const state = { q: "", cond: "", result: "", key: "started", dir: -1, limit: 50 };
  const open = new Set();
  const cols = [["id", "Run"], ["condition", "Condition"], ["pm", "Provider \u00b7 model"],
    ["result", "Result"], ["tokens", "Tokens", "n"], ["duration", "Time", "n"], ["started", "Started"]];
  const getter = { id: r => r.id, condition: r => r.condition, pm: r => (r.provider + " " + r.model).trim(),
    result: r => (r.e2e ? 1 : 0), tokens: r => r.tokens, duration: r => r.duration, started: r => r.started };
  const descFirst = new Set(["result", "tokens", "duration", "started"]);

  const search = h("input", { id: "search", type: "search", placeholder: "search runs  ( / )", "aria-label": "Search runs" });
  const condSel = h("select", { "aria-label": "Condition" }, h("option", { value: "", text: "all conditions" }),
    [...new Set(runs.map(r => r.condition).filter(Boolean))].sort().map(v => h("option", { value: v, text: v })));
  const resSel = h("select", { "aria-label": "Result" }, h("option", { value: "", text: "any result" }),
    h("option", { value: "pass", text: "pass only" }), h("option", { value: "fail", text: "fail only" }));
  const count = h("span", { class: "count" });
  const head = h("tr"), body = h("tbody"), more = h("button", { class: "btn more", type: "button", hidden: true });

  function render() {
    const q = state.q.trim().toLowerCase();
    let list = runs.filter(r => (!q || r.search.includes(q)) && (!state.cond || r.condition === state.cond) &&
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
      const isOpen = open.has(run.i);
      const tr = h("tr", { class: "run", tabindex: "0", "aria-expanded": String(isOpen) },
        h("td", { title: run.id }, h("span", { class: "caret", text: isOpen ? "\u25be" : "\u25b8" }), run.id.slice(0, 12)),
        h("td", null, tag(run.condition)),
        h("td", null, run.provider || NA, run.model ? h("div", { class: "mute", text: run.model }) : null),
        h("td", null, badge(run.e2e)),
        h("td", { class: "n", text: fmtTok(run.tokens) }), h("td", { class: "n", text: fmtDur(run.duration) }),
        h("td", { text: fmtDate(run.started) }));
      const toggle = () => { open.has(run.i) ? open.delete(run.i) : open.add(run.i); render(); };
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
      render();
    });
    return h("th", { scope: "col", "data-key": k, class: cls || "" }, btn);
  }));
  const bind = (el, key) => { const f = () => { state[key] = el.value; state.limit = 50; render(); }; el.addEventListener("input", f); el.addEventListener("change", f); };
  bind(search, "q"); bind(condSel, "cond"); bind(resSel, "result");
  const reset = h("button", { class: "btn", type: "button", text: "reset" });
  reset.addEventListener("click", () => {
    search.value = ""; condSel.value = ""; resSel.value = "";
    Object.assign(state, { q: "", cond: "", result: "", limit: 50 }); render();
  });
  more.addEventListener("click", () => { state.limit += 50; render(); });
  render();

  const { runs: _r, summary: _s, ...meta } = data;
  mount([line, stats([
    ["runs", fmtInt(ALL.runs), "recorded"],
    ["execution", fmtPct(ALL.exec, ALL.runs), `${ALL.exec} of ${ALL.runs}`, rateCls(ALL.exec, ALL.runs)],
    ["evaluation", fmtPct(ALL.evalPassed, ALL.evaluated), `${ALL.evalPassed} of ${ALL.evaluated}`, rateCls(ALL.evalPassed, ALL.evaluated)],
    ["end to end", fmtPct(ALL.e2e, ALL.runs), `${ALL.e2e} of ${ALL.runs}`, rateCls(ALL.e2e, ALL.runs)],
    ["tokens", fmtTok(ALL.tokens), `${fmtTok(ALL.input)} in \u00b7 ${fmtTok(ALL.output)} out`],
    ["avg time", fmtDur(ALL.avgDur), "per agent run"]])], [
    section("conditions", "Conditions", "Share of runs that executed and passed evaluation.", condRows),
    section("tasks", "Per-task summaries", "Observation coverage and pass rates for each task.",
      taskSummaryBlock(obj(data.summary).tasks) || note("No per-task summaries recorded.")),
    statisticalComparisonSection(),
    section("failures", "Failures", "Runs carrying a failure category.", fe.length ? rows(fe) : note("No categorized failures recorded.")),
    section("failures", "Failures", "Runs carrying a failure category.", fe.length ? rows(fe) : note("No categorized failures recorded.")),
    section("runs", "Runs", "Click a row for prompt, response, tool calls and evaluation.",
      h("div", { class: "toolbar" }, search, condSel, resSel, reset, count),
      h("div", { class: "scroll" }, h("table", { class: "tbl" }, h("thead", null, head), body)), more),
    section("record", "Record", "Stored summary and report metadata.",
      h("div", { class: "stack" }, fold("Summary", tree(data.summary || {})), fold("Report", tree(meta)),
        fold("Raw JSON", code(JSON.stringify(data, null, 2)))))
  ]);
}

isRun ? buildRun() : buildExperiment();
"""
