import json
from datetime import datetime, timezone
from pathlib import Path
import csv
from skilltest.archive_report import (
    calculate_summary,
    discover_archive,
)
from skilltest.individual_report_html import _INDIVIDUAL_SCRIPT
from skilltest.archive_html_report import _ARCHIVE_SCRIPT
from skilltest.html_theme import build_page

def read_text_artifact(path):
    """Read a text artifact without failing the complete export."""
    path = Path(path)

    if not path.is_file():
        return {
            "status": "missing",
            "content": None,
        }

    try:
        return {
            "status": "available",
            "content": path.read_text(encoding="utf-8"),
        }
    except (OSError, UnicodeDecodeError):
        return {
            "status": "unreadable",
            "content": None,
        }


def safe_relative_path(path, root):
    """Return a path relative to root, rejecting external paths."""
    try:
        resolved = Path(path).resolve()
        resolved_root = Path(root).resolve()

        if resolved.is_relative_to(resolved_root):
            return resolved.relative_to(resolved_root).as_posix()
    except (OSError, RuntimeError, TypeError, ValueError):
        pass

    return None

def safe_artifact_path(path, root):
    """Resolve an artifact path only when it remains inside root."""
    if not path:
        return None

    try:
        candidate = Path(path).resolve(strict=True)
        resolved_root = Path(root).resolve(strict=True)

        if not candidate.is_relative_to(resolved_root):
            return None

        if not candidate.is_file():
            return None

        return candidate
    except (OSError, RuntimeError, TypeError, ValueError):
        return None

def workspace_inventory(workspace_path, root):
    """List workspace files without including their contents."""
    if not workspace_path:
        return {
            "status": "missing",
            "path": None,
            "files": [],
        }

    try:
        workspace = Path(workspace_path).resolve()
        resolved_root = Path(root).resolve()

        if not workspace.is_relative_to(resolved_root):
            return {
                "status": "outside_archive",
                "path": None,
                "files": [],
            }

        if not workspace.is_dir():
            return {
                "status": "missing",
                "path": safe_relative_path(workspace, root),
                "files": [],
            }

        files = []

        for path in sorted(workspace.rglob("*")):
            if not path.is_file():
                continue

            relative = safe_relative_path(path, workspace)

            if relative is not None:
                files.append(relative)

        return {
            "status": "available",
            "path": safe_relative_path(workspace, root),
            "files": files,
        }

    except (OSError, RuntimeError, TypeError, ValueError):
        return {
            "status": "unreadable",
            "path": None,
            "files": [],
        }


def build_run_export(record, runs_root):
    """Build a JSON-safe representation of one discovered run."""
    result_file = record.get("_result_file")

    result_relative = (
        safe_relative_path(result_file, runs_root)
        if result_file
        else None
    )

    # Never read artifacts beside a result file outside the archive.
    run_dir = Path(result_file).resolve().parent if result_relative else None
    prompt_path = (
        safe_artifact_path(run_dir / "prompt.txt", runs_root)
        if run_dir
        else None
    )

    workspace_path = record.get("workspace")

    if not workspace_path and run_dir:
        workspace_path = run_dir / "workspace"

    agent = record.get("agent_result")
    if not isinstance(agent, dict):
        agent = {}

    exported_record = dict(record)

    exported_record["_result_file"] = result_relative

    if workspace_path:
        exported_record["workspace"] = (
            safe_relative_path(workspace_path, runs_root)
        )

    return {
        "record": exported_record,
        "artifacts": {
            "result": {
                "status": "available" if result_relative else "unknown",
                "path": result_relative,
            },
            "prompt": read_text_artifact(prompt_path)
            if prompt_path
            else {
                "status": "missing",
                "content": None,
            },
            "agent_response": {
                "status": (
                    "available"
                    if isinstance(agent.get("response"), str)
                    and agent["response"]
                    else "missing"
                ),
                "content": agent.get("response")
                if isinstance(agent.get("response"), str)
                else None,
            },
            "workspace": workspace_inventory(
                workspace_path,
                runs_root,
            ),
        },
    }


def load_experiment_artifacts(runs_root, experiment_id):
    """Load experiment metadata when the source files are available."""
    experiments_root = (Path(runs_root) / "experiments").resolve()
    experiment_dir = (
        experiments_root / str(experiment_id)
    ).resolve()

    if not experiment_dir.is_relative_to(experiments_root):
        return {
            "experiment": {
                "status": "unreadable",
                "data": None,
            },
            "manifest": {
                "status": "unreadable",
                "data": None,
            },
        }

    result = {}

    for key, filename in (
        ("experiment", "experiment.json"),
        ("manifest", "experiment_manifest.json"),
    ):
        path = safe_artifact_path(
            experiment_dir / filename,
            experiments_root,
        )

        if path is None:
          result[key] = {
              "status": (
                  "unreadable"
                  if (experiment_dir / filename).is_symlink()
                  else "missing"
              ),
              "data": None,
          }
          continue

        try:
            with path.open(encoding="utf-8") as file:
                result[key] = {
                    "status": "available",
                    "data": json.load(file),
                }
        except FileNotFoundError:
            result[key] = {
                "status": "missing",
                "data": None,
            }
        except (OSError, ValueError, TypeError):
            result[key] = {
                "status": "unreadable",
                "data": None,
            }

    return result

def build_run_report_export(runs_dir, run_id):
    """Build a complete export payload for one benchmark run."""
    archive = discover_archive(runs_dir)
    record = archive.get("runs", {}).get(str(run_id))

    if record is None:
        raise ValueError(f"Benchmark run not found: {run_id}")

    return {
        "schema_version": 1,
        "report_type": "benchmark_run",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run": build_run_export(record, runs_dir),
    }


def build_experiment_report_export(runs_dir, experiment_id):
    """Build a complete export payload for one benchmark experiment."""
    archive = discover_archive(runs_dir)

    experiment = next(
        (
            item for item in archive.get("experiments", [])
            if str(item.get("id")) == str(experiment_id)
        ),
        None,
    )

    if experiment is None:
        raise ValueError(
            f"Benchmark experiment not found: {experiment_id}"
        )

    runs = [
        build_run_export(record, runs_dir)
        for record in archive.get("runs", {}).values()
        if str(record.get("_experiment_id")) == str(experiment_id)
    ]

    return {
        "schema_version": 1,
        "report_type": "benchmark_experiment",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": experiment,
        "artifacts": load_experiment_artifacts(
            runs_dir,
            experiment_id,
        ),
        "runs": runs,
    }

def export_individual_json_report(
    runs_dir,
    report_id,
    report_type,
    output_path=None,
):
    """Export one benchmark run or experiment as JSON."""
    root = Path(runs_dir)

    if report_type == "benchmark_run":
        data = build_run_report_export(root, report_id)
        default_name = f"{report_id}.json"
        report_folder = "runs"
    elif report_type == "benchmark_experiment":
        data = build_experiment_report_export(root, report_id)
        default_name = f"{report_id}.json"
        report_folder = "experiments"
    else:
        raise ValueError(f"Unsupported individual report type: {report_type}")

    if output_path is None:
        output_path = (
            root / "reports" / report_folder / default_name
        )

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return output_path


def export_individual_csv_report(
    runs_dir,
    report_id,
    report_type,
    output_path=None,
):
    """Export one benchmark run or experiment as CSV."""
    root = Path(runs_dir)

    if report_type == "benchmark_run":
        data = build_run_report_export(root, report_id)
        runs = [data["run"]]
        report_folder = "runs"
    elif report_type == "benchmark_experiment":
        data = build_experiment_report_export(root, report_id)
        runs = data.get("runs", [])
        report_folder = "experiments"
    else:
        raise ValueError(
            f"Unsupported individual report type: {report_type}"
        )

    if output_path is None:
        output_path = (
            root / "reports" / report_folder / f"{report_id}.csv"
        )

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "run_id",
        "task_id",
        "provider",
        "model",
        "condition",
        "agent_success",
        "evaluation_passed",
        "end_to_end_success",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "duration_seconds",
        "failure_category",
    ]

    with output_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=fieldnames,
        )
        writer.writeheader()

        for item in runs:
            record = item.get("record") or {}
            agent_result = record.get("agent_result")
            if not isinstance(agent_result, dict):
                agent_result = {}

            writer.writerow({
                "run_id": record.get("run_id"),
                "task_id": record.get("task_id"),
                "provider": record.get("provider"),
                "model": record.get("model"),
                "condition": record.get("condition"),
                "agent_success": record.get("agent_success"),
                "evaluation_passed": record.get("evaluation_passed"),
                "end_to_end_success": record.get("end_to_end_success"),
                "input_tokens": record.get("_input_tokens"),
                "output_tokens": record.get("_output_tokens"),
                "total_tokens": record.get("_total_tokens"),
                "duration_seconds": agent_result.get("duration_seconds"),
                "failure_category": (
                    record.get("failure_category")
                    or agent_result.get("failure_category")
                ),
            })

    return output_path


def build_individual_text_report(data):
    """Render one benchmark run or experiment as plain text."""
    lines = [
        "TAMESHI BENCHMARK REPORT",
        "=" * 60,
        f"Report type: {data.get('report_type', '-')}",
        f"Generated at: {data.get('generated_at', '-')}",
        "",
    ]

    if data.get("report_type") == "benchmark_run":
        runs = [data.get("run", {})]
    else:
        summary = data.get("summary")
        if not isinstance(summary, dict):
            summary = {}
        lines.extend([
            "EXPERIMENT SUMMARY",
            "-" * 60,
        ])

        for key, value in summary.items():
            if not key.startswith("_"):
                lines.append(f"{key}: {value}")

        lines.append("")
        runs = data.get("runs", [])

    for index, item in enumerate(runs, start=1):
        record = item.get("record") or {}
        artifacts = item.get("artifacts")
        if not isinstance(artifacts, dict):
            artifacts = {}
        agent_result = record.get("agent_result")
        if not isinstance(agent_result, dict):
            agent_result = {}

        lines.extend([
            f"RUN {index}",
            "-" * 60,
        ])

        fields = [
            ("Run ID", record.get("run_id")),
            ("Task ID", record.get("task_id")),
            ("Provider", record.get("provider")),
            ("Model", record.get("model")),
            ("Condition", record.get("condition")),
            ("Agent success", record.get("agent_success")),
            ("Evaluation passed", record.get("evaluation_passed")),
            ("End-to-end success", record.get("end_to_end_success")),
            ("Input tokens", record.get("_input_tokens")),
            ("Output tokens", record.get("_output_tokens")),
            ("Total tokens", record.get("_total_tokens")),
            ("Duration (seconds)", agent_result.get("duration_seconds")),
            (
                "Failure category",
                record.get("failure_category")
                or agent_result.get("failure_category"),
            ),
        ]

        for label, value in fields:
            lines.append(f"{label}: {value if value is not None else '-'}")

        lines.extend(["", "ARTIFACTS"])

        for name, artifact in artifacts.items():
            if isinstance(artifact, dict):
                lines.append(
                    f"{name}: {artifact.get('status', 'unknown')}"
                )

        response = artifacts.get("agent_response")
        if not isinstance(response, dict):
            response = {}
        if response.get("content"):
            lines.extend([
                "",
                "AGENT RESPONSE",
                "-" * 60,
                response["content"],
            ])

        lines.append("")

    return "\n".join(lines)


def export_individual_txt_report(
    runs_dir,
    report_id,
    report_type,
    output_path=None,
):
    """Export one benchmark run or experiment as plain text."""
    root = Path(runs_dir)

    if report_type == "benchmark_run":
        data = build_run_report_export(root, report_id)
        report_folder = "runs"
    elif report_type == "benchmark_experiment":
        data = build_experiment_report_export(root, report_id)
        report_folder = "experiments"
    else:
        raise ValueError(
            f"Unsupported individual report type: {report_type}"
        )

    if output_path is None:
        output_path = (
            root / "reports" / report_folder / f"{report_id}.txt"
        )

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        build_individual_text_report(data),
        encoding="utf-8",
    )

    return output_path


# def _individual_html_report_document(data):
#     """Build a self-contained HTML page for one benchmark report."""
#     payload = json.dumps(
#         data,
#         ensure_ascii=False,
#         default=str,
#     )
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
# <title>Tameshi Benchmark Report</title>
# <style>
# :root{
#   color-scheme:light;
#   --bg:#efeadf;--panel:#f7f3ea;--ink:#171510;--mute:#7b7464;
#   --rule:#cdc5b2;--rule2:#ddd6c4;
#   --acc:#d9421c;--good:#2f6b3a;--warn:#a8741a;--bad:#d9421c;
#   --c-baseline:#7b7464;--c-skill:#d9421c;--c-control:#2b6f8a;
#   --serif:"Iowan Old Style","Palatino Linotype",Palatino,"Book Antiqua",Georgia,serif;
#   --mono:ui-monospace,"SF Mono","JetBrains Mono",Menlo,Consolas,monospace;
# }
# @media (prefers-color-scheme:dark){
#   :root:not([data-theme="light"]){
#     color-scheme:dark;
#     --bg:#12110e;--panel:#1a1814;--ink:#ece6d6;--mute:#908875;
#     --rule:#3a362c;--rule2:#2a2720;
#     --acc:#ff6a3d;--good:#6fbf80;--warn:#e0a640;--bad:#ff6a3d;
#     --c-baseline:#908875;--c-skill:#ff6a3d;--c-control:#5fb0cf;
#   }
# }
# :root[data-theme="dark"]{
#   color-scheme:dark;
#   --bg:#12110e;--panel:#1a1814;--ink:#ece6d6;--mute:#908875;
#   --rule:#3a362c;--rule2:#2a2720;
#   --acc:#ff6a3d;--good:#6fbf80;--warn:#e0a640;--bad:#ff6a3d;
#   --c-baseline:#908875;--c-skill:#ff6a3d;--c-control:#5fb0cf;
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
# .finding{max-width:56ch;font:italic 400 clamp(18px,2.2vw,24px)/1.35 var(--serif);margin:0 0 30px}

# .figs{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
#   border-top:2px solid var(--ink);border-bottom:1px solid var(--rule)}
# .fig-n{padding:16px 18px;border-left:1px solid var(--rule);min-width:0}
# .fig-n:first-child{border-left:0;padding-left:0}
# .fig-n .v{font:400 clamp(28px,3.4vw,44px)/1.05 var(--serif);letter-spacing:-.02em;
#   font-variant-numeric:tabular-nums;margin:6px 0 2px;overflow-wrap:anywhere}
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
# .tag{font:600 12px var(--mono);letter-spacing:.06em;text-transform:uppercase;white-space:nowrap}
# .tag::before{content:"";display:inline-block;width:9px;height:9px;margin-right:7px;background:var(--chip,var(--mute))}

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
# .res{font:700 12px var(--mono);letter-spacing:.08em}
# .res.ok{color:var(--good)}.res.no{color:var(--bad)}
# .res::before{content:"\25A0";margin-right:6px}
# .caret{display:inline-block;width:14px;color:var(--mute);transition:transform .15s}
# tr[aria-expanded="true"] .caret{transform:rotate(90deg);color:var(--acc)}
# tr.detail>td{background:var(--panel);padding:20px 20px 24px}
# .more{display:block;margin:20px auto}

# .seg{display:flex;gap:22px;margin-bottom:16px;border-bottom:1px solid var(--rule);flex-wrap:wrap}
# .seg button{font:600 11px var(--mono);letter-spacing:.12em;text-transform:uppercase;background:none;
#   border:0;color:var(--mute);padding:0 0 9px;cursor:pointer;border-bottom:2px solid transparent;margin-bottom:-1px}
# .seg button[aria-selected="true"]{color:var(--ink);border-bottom-color:var(--acc)}
# .panel-head{display:flex;gap:10px;align-items:center;justify-content:space-between;margin-bottom:10px}
# .st{font:600 11px var(--mono);letter-spacing:.1em;text-transform:uppercase}
# .st.good{color:var(--good)}.st.warn{color:var(--warn)}.st.mute{color:var(--mute)}
# pre.code{margin:0;padding:14px 16px;border-left:3px solid var(--ink);background:var(--bg);
#   font:12.5px/1.6 var(--mono);white-space:pre-wrap;overflow-wrap:anywhere;max-height:440px;overflow:auto}
# pre.code.err{border-left-color:var(--bad);color:var(--bad)}
# dl.kv{display:grid;grid-template-columns:minmax(130px,max-content) 1fr;gap:8px 24px;margin:0}
# dl.kv dt{font:600 11px var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--mute);padding-top:3px}
# dl.kv dd{margin:0;overflow-wrap:anywhere;min-width:0;font-size:14px}
# dl.kv dl.kv{padding-left:14px;border-left:1px solid var(--rule)}
# ul.plain{margin:0;padding-left:18px}
# ul.files{margin:0;padding:12px 12px 12px 30px;border-left:3px solid var(--ink);background:var(--bg);
#   max-height:320px;overflow:auto;font:12.5px/1.8 var(--mono)}
# .call{border-top:1px solid var(--rule);padding:14px 0}
# .call:first-child{border-top:0;padding-top:0}
# .call h3{margin:0 0 8px;font:600 13px var(--mono)}

# @media (max-width:760px){
#   .wrap{padding:0 16px}
#   .cols{grid-template-columns:1fr}
#   .row{grid-template-columns:96px 1fr auto}
# }
# @media print{
#   .actions,.toolbar,.tabs,.more{display:none!important}
#   [hidden]{display:block!important}
#   body{background:#fff;color:#000}
# }
# </style>
# </head>
# <body>

# <header class="mast">
#   <div class="wrap">
#     <div class="mast-bar">
#       <span class="eyebrow">Tameshi &middot; Benchmark ledger</span>
#       <span id="meta" class="eyebrow"></span>
#       <div class="actions">
#         <button id="theme" class="btn" type="button">Theme: Auto</button>
#         <button id="download" class="btn" type="button">Download JSON</button>
#       </div>
#     </div>
#     <h1 id="title"></h1>
#     <p id="finding" class="finding"></p>
#     <section id="figs" class="figs" aria-label="Key figures"></section>
#   </div>
# </header>

# <main class="wrap">
#   <nav id="tabs" class="tabs" role="tablist" aria-label="Report sections"></nav>

#   <section id="view-overview"><div class="cols" id="overview-grid"></div></section>

#   <section id="view-runs" hidden>
#     <div id="run-tools" class="toolbar">
#       <input id="search" type="search" placeholder="Search runs  ( press / )" aria-label="Search runs">
#       <select id="condition" aria-label="Condition"><option value="">All conditions</option></select>
#       <select id="result" aria-label="Result">
#         <option value="">Any result</option>
#         <option value="pass">Pass only</option>
#         <option value="fail">Fail only</option>
#       </select>
#       <button id="reset" class="btn" type="button">Reset</button>
#       <span class="count" id="count"></span>
#     </div>
#     <div id="run-single" hidden></div>
#     <div id="run-table" class="scroll">
#       <table class="ledger">
#         <thead><tr id="head"></tr></thead>
#         <tbody id="body"></tbody>
#       </table>
#     </div>
#     <button id="more" class="btn more" type="button" hidden>Show more</button>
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
# const fmtPct = (a, b) => (b ? (100 * a / b).toFixed(1) + "%" : NA);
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
# const rateCls = (a, b) => (!b ? "" : a / b >= 0.8 ? "good" : a / b >= 0.5 ? "warn" : "bad");
# const obj = v => (v && typeof v === "object" && !Array.isArray(v) ? v : {});

# /* normalise */
# const CONDS = ["baseline", "skill", "control"];
# const isRun = data.report_type === "benchmark_run";
# const items = isRun ? (data.run ? [data.run] : []) : (Array.isArray(data.runs) ? data.runs : []);

# const runs = items.map((item, i) => {
#   item = obj(item);
#   const r = obj(item.record), a = obj(r.agent_result), arts = obj(item.artifacts);
#   const e2e = typeof r.end_to_end_success === "boolean"
#   ? r.end_to_end_success
#   : r.end_to_end_success == null
#     && typeof r.agent_success === "boolean"
#     && typeof r.evaluation_passed === "boolean"
#     ? r.agent_success && r.evaluation_passed
#     : false;
#   const o = {
#     i, item, r, a, arts, e2e,
#     id: String(r.run_id ?? "unknown"),
#     task: r.task_id ?? r.task ?? "",
#     provider: r.provider ?? "",
#     model: r.model ?? "",
#     condition: r.condition ?? "",
#     exec: r.agent_success === true,
#     evalPassed: typeof r.evaluation_passed === "boolean"
#     ? r.evaluation_passed
#     : null,
#     tokens: num(r._total_tokens ?? a.total_tokens),
#     input: num(r._input_tokens ?? a.input_tokens),
#     output: num(r._output_tokens ?? a.output_tokens),
#     duration: num(a.duration_seconds ?? r.duration),
#     started: r.started_at ?? "",
#     failure: r.failure_category ?? a.failure_category ?? "",
#     tools: Array.isArray(a.tool_calls) ? a.tool_calls : [],
#     evalOut: r.evaluation_output ?? "",
#     evalErr: r.evaluation_error ?? ""
#   };
#   o.search = [o.id, o.task, o.provider, o.model, o.condition, o.failure].join(" ").toLowerCase();
#   return o;
# });

# function agg(list) {
#   const o = { runs: list.length, exec: 0, evaluated: 0, evalPassed: 0, e2e: 0,
#               tokens: 0, input: 0, output: 0, dur: 0, durN: 0, tools: 0 };
#   for (const r of list) {
#     if (r.exec) o.exec++;
#     if (r.evalPassed != null) { o.evaluated++; if (r.evalPassed === true) o.evalPassed++; }
#     if (r.e2e) o.e2e++;
#     o.tokens += r.tokens || 0; o.input += r.input || 0; o.output += r.output || 0;
#     o.tools += r.tools.length;
#     if (r.duration != null) { o.dur += r.duration; o.durN++; }
#   }
#   o.avgDur = o.durN ? o.dur / o.durN : null;
#   return o;
# }
# const ALL = agg(runs);

# /* components */
# function tag(c) {
#   const s = h("span", { class: "tag", text: c || "unknown" });
#   s.style.setProperty("--chip", `var(--c-${CONDS.includes(c) ? c : "baseline"})`);
#   return s;
# }
# const result = ok => h("span", { class: "res " + (ok ? "ok" : "no"), text: ok ? "PASS" : "FAIL" });
# const status = s => h("span", {
#   class: "st " + (s === "available" ? "good" : s === "missing" ? "mute" : "warn"),
#   text: String(s || "unknown")
# });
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

# function barList(entries, cls) {
#   if (!entries.length) return empty("Nothing recorded.");
#   const max = Math.max(...entries.map(e => e[1]));
#   return h("div", { class: "rows" }, entries.map(([name, value, label, c]) =>
#     h("div", { class: "row" },
#       typeof name === "string"
#         ? h("div", { class: "name", title: name, text: name })
#         : h("div", null, name),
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

# function textBlock(content, label, err) {
#   const has = typeof content === "string" && content;
#   return has
#     ? h("div", null, h("div", { class: "panel-head" }, h("span"), copyButton(() => content)),
#         h("pre", { class: "code" + (err ? " err" : ""), text: content }))
#     : empty(label + " not recorded.");
# }

# function artifactBlock(art, label) {
#   if (!art || typeof art !== "object") return empty(label + " not recorded.");
#   const has = typeof art.content === "string" && art.content;
#   return h("div", null,
#     h("div", { class: "panel-head" }, status(art.status), has ? copyButton(() => art.content) : null),
#     has ? h("pre", { class: "code", text: art.content })
#         : empty(art.status === "available" ? "Empty." : label + " is " + (art.status || "unavailable") + "."));
# }

# /* masthead */
# (function masthead() {
#   $("#title").append("Tameshi ", h("em", { text: isRun ? "run" : "experiment" }), " report");
#   $("#meta").textContent = (data.report_type || "benchmark") + "  \u00b7  " + fmtDate(data.generated_at);

#   const by = c => agg(runs.filter(r => r.condition === c));
#   let t;
#   if (!runs.length) t = isRun ? "No run data was found in this report." : "No runs were recorded in this experiment.";
#   else if (isRun) {
#     const r = runs[0];
#     t = `Run ${r.id.slice(0, 12)}${r.condition ? " (" + r.condition + ")" : ""}` +
#         `${r.task ? " on " + r.task : ""}${r.model ? " with " + r.model : ""}: ` +
#         (r.e2e ? "passed end to end" : !r.exec ? "the agent did not finish" : r.evalPassed === false ? "executed but failed evaluation" : "did not pass end to end") +
#         (r.duration != null ? ` in ${fmtDur(r.duration)}` : "") +
#         (r.tokens != null ? `, using ${fmtTok(r.tokens)} tokens.` : ".");
#   } else {
#     t = `${fmtInt(ALL.runs)} runs: ${fmtPct(ALL.e2e, ALL.runs)} passed end to end.`;
#     const b = by("baseline"), s = by("skill");
#     if (b.runs && s.runs) {
#       const d = 100 * (s.e2e / s.runs - b.e2e / b.runs);
#       t += ` With the skill, ${fmtPct(s.e2e, s.runs)} passed against ${fmtPct(b.e2e, b.runs)} for baseline: ` +
#            `${d >= 0 ? "+" : "\u2212"}${Math.abs(d).toFixed(1)} points.`;
#     }
#     if (ALL.runs < 30) t += " Small sample, so read this as descriptive only.";
#   }
#   $("#finding").textContent = t;

#   const items = isRun && runs.length ? (() => {
#     const r = runs[0];
#     return [
#       ["Result", r.e2e ? "PASS" : "FAIL", "end to end", r.e2e ? "good" : "bad"],
#       ["Condition", r.condition || NA, r.task || "task unknown", ""],
#       ["Execution", r.exec ? "OK" : "FAILED", "agent run", r.exec ? "good" : "bad"],
#       ["Evaluation", r.evalPassed == null ? "N/A" : r.evalPassed ? "PASSED" : "FAILED", r.evalPassed == null ? "not evaluated" : "tests", r.evalPassed == null ? "" : r.evalPassed ? "good" : "bad"],
#       ["Tokens", fmtTok(r.tokens), `${fmtTok(r.input)} in \u00b7 ${fmtTok(r.output)} out`, ""],
#       ["Duration", fmtDur(r.duration), `${r.tools.length} tool call${r.tools.length === 1 ? "" : "s"}`, ""]
#     ];
#   })() : [
#     ["Runs", fmtInt(ALL.runs), "recorded", ""],
#     ["Execution", fmtPct(ALL.exec, ALL.runs), `${ALL.exec} of ${ALL.runs} runs`, rateCls(ALL.exec, ALL.runs)],
#     ["Evaluation", fmtPct(ALL.evalPassed, ALL.evaluated), `${ALL.evalPassed} of ${ALL.evaluated} evaluated`, rateCls(ALL.evalPassed, ALL.evaluated)],
#     ["End to end", fmtPct(ALL.e2e, ALL.runs), `${ALL.e2e} of ${ALL.runs} runs`, rateCls(ALL.e2e, ALL.runs)],
#     ["Tokens", fmtTok(ALL.tokens), `${fmtTok(ALL.input)} in \u00b7 ${fmtTok(ALL.output)} out`, ""],
#     ["Avg duration", fmtDur(ALL.avgDur), "per agent run", ""]
#   ];
#   $("#figs").append(...items.map(([l, v, s, c]) =>
#     h("div", { class: "fig-n " + c },
#       h("div", { class: "lbl", text: l }),
#       h("div", { class: "v", text: v }),
#       h("div", { class: "s", text: s }))));
# })();

# /* overview */
# (function overview() {
#   const g = $("#overview-grid");

#   if (isRun) {
#     const r = runs[0];
#     if (!r) { g.append(figure("Run", "", empty("No run data recorded."))); return; }
#     const stage = (name, ok, label) => [name, 1, label, ok === null ? "" : ok ? "good" : "bad"];
#     g.append(figure("Stages", "How far the run got.", barList([
#       stage("execution", r.exec, r.exec ? "OK" : "FAILED"),
#       stage("evaluation", r.evalPassed, r.evalPassed == null ? "N/A" : r.evalPassed ? "PASSED" : "FAILED"),
#       stage("end to end", r.e2e, r.e2e ? "PASS" : "FAIL")
#     ], "")));

#     const mt = Math.max(r.input || 0, r.output || 0, r.tokens || 0);
#     g.append(figure("Token ledger", "Input, output and total tokens.",
#       mt ? barList([
#         ["input", r.input || 0, fmtInt(r.input)],
#         ["output", r.output || 0, fmtInt(r.output)],
#         ["total", r.tokens || 0, fmtInt(r.tokens), "acc"]
#       ], "") : empty("No token usage recorded.")));

#     const calls = r.tools.map((c, i) => obj(c)).map((c, i) => [
#       String(c.name ?? "tool " + (i + 1)), num(c.duration_seconds) || 0,
#       (c.success === false || c.error ? "FAILED  " : "") + fmtDur(num(c.duration_seconds)),
#       c.success === false || c.error ? "bad" : ""
#     ]);
#     g.append(figure("Tool calls", "Time spent in each tool call, in order.",
#       calls.length ? barList(calls, "") : empty("No tool calls recorded.")));

#     g.append(figure("Failure", "Category recorded for this run.",
#       r.failure ? barList([[String(r.failure), 1, "recorded", "bad"]], "") : empty("No failure category recorded.")));
#     return;
#   }

#   const conds = [...new Set([...CONDS, ...runs.map(r => r.condition).filter(Boolean)])]
#     .filter(c => runs.some(r => r.condition === c));
#   g.append(figure("Success by condition", "Share of runs that executed and passed evaluation.",
#     conds.length ? h("div", { class: "rows" }, conds.map(c => {
#       const a = agg(runs.filter(r => r.condition === c));
#       return h("div", { class: "row" }, h("div", null, tag(c)),
#         bar(a.e2e, a.runs, rateCls(a.e2e, a.runs)),
#         h("div", { class: "num", text: `${fmtPct(a.e2e, a.runs)}  ${a.e2e}/${a.runs}` }));
#     })) : empty("No condition data recorded.")));

#   g.append(figure("Token ledger", "Total tokens by condition.",
#     conds.length ? barList(conds.map(c => {
#       const a = agg(runs.filter(r => r.condition === c));
#       return [h("span", null, tag(c)), a.tokens, fmtTok(a.tokens)];
#     }), "") : empty("No token usage recorded.")));

#   const fails = {};
#   for (const r of runs) if (r.failure) fails[r.failure] = (fails[r.failure] || 0) + 1;
#   const fe = Object.entries(fails).sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, v, String(v)]);
#   g.append(figure("Failures", "Runs carrying a failure category.",
#     fe.length ? barList(fe, "bad") : empty("No categorized failures recorded.")));

#   const slow = runs.filter(r => r.duration != null).sort((a, b) => b.duration - a.duration).slice(0, 12);
#   g.append(figure("Time by run", "Wall-clock duration, slowest first.",
#     slow.length ? barList(slow.map(r => [r.id.slice(0, 12), r.duration, fmtDur(r.duration)]), "") : empty("No duration data recorded.")));
# })();

# /* run detail (shared by the table and the single-run view) */
# function buildDetail(run) {
#   const arts = run.arts;
#   const panels = {
#     Summary: () => h("dl", { class: "kv" }, [
#       ["Run", run.id], ["Task", run.task || NA], ["Provider", run.provider || NA], ["Model", run.model || NA],
#       ["Condition", run.condition || NA], ["Started", fmtDate(run.started)],
#       ["Execution", run.exec ? "success" : "failed"],
#       ["Evaluation", run.evalPassed == null ? "not evaluated" : run.evalPassed ? "passed" : "failed"],
#       ["End to end", run.e2e ? "success" : "failure"], ["Failure", run.failure || "none"],
#       ["Tokens in / out / total", `${fmtInt(run.input)} / ${fmtInt(run.output)} / ${fmtInt(run.tokens)}`],
#       ["Duration", fmtDur(run.duration)],
#       ["Result file", (arts.result || {}).path || run.r._result_file || NA],
#       ["Workspace", run.r.workspace || NA]
#     ].map(([k, v]) => [h("dt", { text: k }), h("dd", { text: String(v) })])),
#     Prompt: () => artifactBlock(arts.prompt, "Prompt"),
#     Response: () => artifactBlock(arts.agent_response, "Agent response"),
#     Tools: () => run.tools.length
#       ? h("div", null, run.tools.map((c, i) => {
#           c = obj(c);
#           return h("div", { class: "call" },
#             h("h3", { text: `${i + 1}. ${c.name ?? "tool"}` }),
#             h("dl", { class: "kv" },
#               [["Success", String(c.success ?? NA)], ["Duration", fmtDur(num(c.duration_seconds))],
#                ["Error", c.error ? String(c.error) : "none"]]
#                 .map(([k, v]) => [h("dt", { text: k }), h("dd", { text: v })])),
#             h("div", { style: "margin-top:10px" },
#               h("pre", { class: "code", text: JSON.stringify(c.arguments ?? {}, null, 2) })));
#         }))
#       : empty("No tool calls recorded."),
#     Evaluation: () => h("div", null,
#       textBlock(typeof run.evalOut === "string" ? run.evalOut : JSON.stringify(run.evalOut, null, 2), "Evaluator output"),
#       run.evalErr ? h("div", { style: "margin-top:14px" }, textBlock(String(run.evalErr), "Evaluator error", true)) : null),
#     Workspace: () => {
#       const w = arts.workspace;
#       if (!w || typeof w !== "object") return empty("Workspace not recorded.");
#       const files = Array.isArray(w.files) ? w.files : [];
#       return h("div", null,
#         h("div", { class: "panel-head" },
#           h("span", null, status(w.status), "  ", h("span", { class: "mono mute", text: w.path || "" })),
#           h("span", { class: "mono mute", text: `${files.length} files` })),
#         files.length ? h("ul", { class: "files" }, files.map(f => h("li", { text: String(f) }))) : empty("No files listed."));
#     },
#     "Raw JSON": () => {
#       const text = JSON.stringify(run.item, null, 2);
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
#   select(run.exec && !run.e2e && run.evalPassed === false ? "Evaluation" : "Summary");
#   return h("div", null, seg, view);
# }

# /* runs view */
# const state = { q: "", cond: "", result: "", key: "started", dir: -1, limit: 50 };
# const open = new Set();
# const cols = [
#   ["id", "Run"], ["condition", "Condition"], ["pm", "Provider \u00b7 model"],
#   ["result", "Result"], ["tokens", "Tokens"], ["duration", "Time"], ["started", "Started"]
# ];
# const getter = {
#   id: r => r.id, condition: r => r.condition, pm: r => (r.provider + " " + r.model).trim(),
#   result: r => (r.e2e ? 1 : 0), tokens: r => r.tokens, duration: r => r.duration, started: r => r.started
# };
# const descFirst = new Set(["result", "tokens", "duration", "started"]);

# function buildHead() {
#   $("#head").replaceChildren(...cols.map(([k, label]) => {
#     const b = h("button", { type: "button", text: label });
#     b.addEventListener("click", () => {
#       if (state.key === k) state.dir *= -1;
#       else { state.key = k; state.dir = descFirst.has(k) ? -1 : 1; }
#       renderRuns();
#     });
#     return h("th", { scope: "col", "data-key": k }, b);
#   }));
# }

# function renderRuns() {
#   const q = state.q.trim().toLowerCase();
#   let list = runs.filter(r =>
#     (!q || r.search.includes(q)) &&
#     (!state.cond || r.condition === state.cond) &&
#     (!state.result || (state.result === "pass") === r.e2e));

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

#   const visible = list.slice(0, state.limit);
#   $("#count").textContent = `${list.length} of ${runs.length} runs`;
#   const body = $("#body");
#   body.replaceChildren();

#   if (!visible.length)
#     body.append(h("tr", null, h("td", { colspan: cols.length },
#       empty(runs.length ? "No runs match the current filters." : "No runs recorded."))));

#   for (const run of visible) {
#     const isOpen = open.has(run.i);
#     const tr = h("tr", { class: "run", tabindex: "0", "aria-expanded": String(isOpen) },
#       h("td", { class: "mono", title: run.id }, h("span", { class: "caret", text: "\u25b8" }), run.id.slice(0, 12)),
#       h("td", null, tag(run.condition)),
#       h("td", null, run.provider || NA, run.model ? h("div", { class: "mono mute", text: run.model }) : null),
#       h("td", null, result(run.e2e)),
#       h("td", { class: "n", text: fmtTok(run.tokens) }),
#       h("td", { class: "n", text: fmtDur(run.duration) }),
#       h("td", { class: "mono", text: fmtDate(run.started) }));
#     const toggle = () => { open.has(run.i) ? open.delete(run.i) : open.add(run.i); renderRuns(); };
#     tr.addEventListener("click", toggle);
#     tr.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
#     body.append(tr);
#     if (isOpen) body.append(h("tr", { class: "detail" }, h("td", { colspan: cols.length }, buildDetail(run))));
#   }

#   const more = $("#more");
#   more.hidden = list.length <= state.limit;
#   more.textContent = `Show more (${list.length - state.limit} remaining)`;
# }

# /* records */
# (function records() {
#   const g = $("#records-grid");
#   if (isRun) {
#     const rec = obj(obj(data.run).record);
#     const { agent_result, ...rest } = rec;
#     g.append(figure("Run record", "Fields stored for this run.", tree(rest)));
#     const { run, ...meta } = data;
#     g.append(figure("Report", "Metadata of this export.", tree(meta)));
#   } else {
#     g.append(figure("Summary", "Totals as stored in the report.", tree(data.summary || {})));
#     const { runs: _r, summary: _s, ...meta } = data;
#     g.append(figure("Experiment", "Everything else stored in the report.", tree(meta)));
#   }
# })();

# /* tabs, theme, download */
# const views = isRun ? ["overview", "runs", "records"] : ["overview", "runs", "records"];
# const labels = { overview: "Overview", runs: isRun ? "Run" : "Runs", records: "Records" };
# function show(name) {
#   if (!views.includes(name)) name = "overview";
#   for (const v of views) {
#     $("#view-" + v).hidden = v !== name;
#     $("#tab-" + v).setAttribute("aria-selected", String(v === name));
#   }
#   try { history.replaceState(null, "", "#" + name); } catch {}
# }
# views.forEach((v, i) => {
#   const b = h("button", { id: "tab-" + v, role: "tab", type: "button" },
#     h("i", { text: String(i + 1).padStart(2, "0") }), labels[v],
#     v === "runs" && !isRun ? h("span", { class: "mute", text: "  " + runs.length }) : null);
#   b.addEventListener("click", () => show(v));
#   $("#tabs").append(b);
# });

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
#   const a = h("a", { href: url, download: isRun ? "benchmark-run-report.json" : "benchmark-experiment-report.json" });
#   document.body.append(a); a.click(); a.remove();
#   setTimeout(() => URL.revokeObjectURL(url), 1000);
# });

# /* wiring */
# if (isRun) {
#   $("#run-tools").hidden = true;
#   $("#run-table").hidden = true;
#   const single = $("#run-single");
#   single.hidden = false;
#   single.append(runs[0] ? buildDetail(runs[0]) : empty("No run data recorded."));
# } else {
#   buildHead();
#   for (const v of [...new Set(runs.map(r => r.condition).filter(Boolean))].sort())
#     $("#condition").append(h("option", { value: v, text: v }));
#   const bind = (sel, key) => {
#     const el = $(sel);
#     const fn = () => { state[key] = el.value; state.limit = 50; renderRuns(); };
#     el.addEventListener("input", fn);
#     el.addEventListener("change", fn);
#   };
#   bind("#search", "q"); bind("#condition", "cond"); bind("#result", "result");
#   $("#reset").addEventListener("click", () => {
#     for (const id of ["#search", "#condition", "#result"]) $(id).value = "";
#     Object.assign(state, { q: "", cond: "", result: "", limit: 50 });
#     renderRuns();
#   });
#   $("#more").addEventListener("click", () => { state.limit += 50; renderRuns(); });
#   renderRuns();
# }

# document.addEventListener("keydown", e => {
#   if (e.key === "/" && !isRun && !/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName)) {
#     e.preventDefault(); show("runs"); $("#search").focus();
#   }
# });

# show(location.hash.slice(1));
# </script>
# </body>
# </html>
# """
#     return template.replace("__DATA__", payload)

def _individual_html_report_document(data):
    """Build a self-contained HTML page for one benchmark report."""
    is_run = data.get("report_type") == "benchmark_run"

    if is_run:
        record = (data.get("run") or {}).get("record") or {}
        report_id = record.get("run_id") or ""
        kind, download = "run", "benchmark-run-report.json"
        title = "Tameshi Benchmark Run"
    else:
        report_id = data.get("experiment_id") or ""
        if not report_id:
            for item in data.get("runs") or []:
                record = (item or {}).get("record") or {}
                if record.get("_experiment_id"):
                    report_id = record["_experiment_id"]
                    break
        kind, download = "experiment", "benchmark-experiment-report.json"
        title = "Tameshi Benchmark Experiment"

    command = f"tameshi reports show {report_id}".strip()

    return build_page(
        title=title,
        command=command,
        download=download,
        data=data,
        script=_INDIVIDUAL_SCRIPT,
    )


def export_individual_html_report(
    runs_dir,
    report_id,
    report_type,
    output_path=None,
):
    """Export one benchmark run or experiment as HTML."""
    root = Path(runs_dir)

    if report_type == "benchmark_run":
        data = build_run_report_export(root, report_id)
        report_folder = "runs"
    elif report_type == "benchmark_experiment":
        data = build_experiment_report_export(root, report_id)
        report_folder = "experiments"
    else:
        raise ValueError(
            f"Unsupported individual report type: {report_type}"
        )

    if output_path is None:
        output_path = (
            root / "reports" / report_folder / f"{report_id}.html"
        )

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        _individual_html_report_document(data),
        encoding="utf-8",
    )

    return output_path


def build_archive_export(runs_dir, provider=None, model=None):
    """Build the complete machine-readable archive export."""
    root = Path(runs_dir).resolve()

    archive = discover_archive(
        runs_dir=root,
        provider=provider,
        model=model,
    )

    runs = [
        build_run_export(record, root)
        for record in archive["runs"].values()
    ]

    experiments = []

    for experiment in archive["experiments"]:
        experiment_id = experiment["id"]

        experiments.append({
            "summary": experiment,
            "artifacts": load_experiment_artifacts(
                root,
                experiment_id,
            ),
        })

    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "filters": {
            "provider": provider,
            "model": model,
        },
        "summary": calculate_summary(archive["runs"]),
        "inventory": archive["inventory"],
        "issues": archive["issues"],
        "experiments": experiments,
        "runs": runs,
    }


def export_json_report(
    runs_dir,
    provider=None,
    model=None,
    output_path=None,
):
    """Write the archive export as formatted JSON."""
    root = Path(runs_dir)

    if output_path is None:
        output_path = (
            root / "reports" / "archive" / "archive-report.json"
        )

    output_path = Path(output_path)

    data = build_archive_export(
        runs_dir=root,
        provider=provider,
        model=model,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            indent=2,
            ensure_ascii=False,
            default=str,
        )
        file.write("\n")

    return output_path



# def _html_report_document(data):
#     """Build a self-contained interactive HTML archive report."""
#     payload = json.dumps(
#         data,
#         ensure_ascii=False,
#         default=str,
#     )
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
# <title>SkillTest Archive Report</title>
# <style>
# :root{
#   color-scheme:light;
#   --bg:#efeadf;--panel:#f7f3ea;--ink:#171510;--mute:#7b7464;
#   --rule:#cdc5b2;--rule2:#ddd6c4;
#   --acc:#d9421c;--good:#2f6b3a;--warn:#a8741a;--bad:#d9421c;
#   --c-baseline:#7b7464;--c-skill:#d9421c;--c-control:#2b6f8a;
#   --serif:"Iowan Old Style","Palatino Linotype",Palatino,"Book Antiqua",Georgia,serif;
#   --mono:ui-monospace,"SF Mono","JetBrains Mono",Menlo,Consolas,monospace;
# }
# @media (prefers-color-scheme:dark){
#   :root:not([data-theme="light"]){
#     color-scheme:dark;
#     --bg:#12110e;--panel:#1a1814;--ink:#ece6d6;--mute:#908875;
#     --rule:#3a362c;--rule2:#2a2720;
#     --acc:#ff6a3d;--good:#6fbf80;--warn:#e0a640;--bad:#ff6a3d;
#     --c-baseline:#908875;--c-skill:#ff6a3d;--c-control:#5fb0cf;
#   }
# }
# :root[data-theme="dark"]{
#   color-scheme:dark;
#   --bg:#12110e;--panel:#1a1814;--ink:#ece6d6;--mute:#908875;
#   --rule:#3a362c;--rule2:#2a2720;
#   --acc:#ff6a3d;--good:#6fbf80;--warn:#e0a640;--bad:#ff6a3d;
#   --c-baseline:#908875;--c-skill:#ff6a3d;--c-control:#5fb0cf;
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

# /* masthead */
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
# h1{font:400 clamp(40px,7vw,84px)/.95 var(--serif);letter-spacing:-.025em;margin:28px 0 14px}
# h1 em{font-style:italic;color:var(--acc)}
# .finding{max-width:46ch;font:italic 400 clamp(18px,2.2vw,24px)/1.35 var(--serif);margin:0 0 30px}

# /* figures strip */
# .figs{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));
#   border-top:2px solid var(--ink);border-bottom:1px solid var(--rule)}
# .fig-n{padding:16px 18px 16px 0;margin-left:18px;border-left:1px solid var(--rule);padding-left:18px;margin-left:0}
# .fig-n:first-child{border-left:0;padding-left:0}
# .fig-n .v{font:400 clamp(30px,3.6vw,46px)/1.05 var(--serif);letter-spacing:-.02em;
#   font-variant-numeric:tabular-nums;margin:6px 0 2px}
# .fig-n .s{font:12px var(--mono);color:var(--mute)}
# .fig-n.good .v{color:var(--good)}.fig-n.warn .v{color:var(--warn)}.fig-n.bad .v{color:var(--bad)}

# /* tabs */
# .tabs{display:flex;gap:26px;margin:26px 0 28px;border-bottom:1px solid var(--rule);overflow-x:auto}
# .tabs button{font:600 12px/1 var(--mono);letter-spacing:.12em;text-transform:uppercase;
#   background:none;border:0;color:var(--mute);padding:0 0 12px;cursor:pointer;white-space:nowrap;
#   border-bottom:3px solid transparent;margin-bottom:-1px}
# .tabs button i{font-style:normal;color:var(--acc);margin-right:8px}
# .tabs button:hover{color:var(--ink)}
# .tabs button[aria-selected="true"]{color:var(--ink);border-bottom-color:var(--acc)}

# /* figures */
# .cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:40px 48px}
# .fig{min-width:0;border-top:2px solid var(--ink);padding-top:10px}
# .fig h2{font:400 22px/1.2 var(--serif);margin:4px 0 2px}
# .fig .cap{margin:0 0 18px;font:italic 14px var(--serif);color:var(--mute)}
# .empty{padding:22px 0;color:var(--mute);font:italic 14px var(--serif)}

# /* bars */
# .rows{display:grid;gap:15px}
# .row{display:grid;grid-template-columns:minmax(90px,170px) 1fr minmax(70px,auto);gap:14px;align-items:center}
# .row .name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font:13px var(--mono)}
# .row .num{font:13px var(--mono);text-align:right;font-variant-numeric:tabular-nums}
# .bar{height:7px;background:var(--rule2);position:relative}
# .bar span{display:block;height:100%;background:var(--ink)}
# .bar.good span{background:var(--good)}.bar.warn span{background:var(--warn)}.bar.bad span{background:var(--bad)}
# .tag{font:600 12px var(--mono);letter-spacing:.06em;text-transform:uppercase;white-space:nowrap}
# .tag::before{content:"";display:inline-block;width:9px;height:9px;margin-right:7px;
#   background:var(--chip,var(--mute))}

# /* heatmap */
# .heat{display:grid;grid-template-rows:repeat(7,15px);grid-auto-flow:column;grid-auto-columns:15px;
#   gap:3px;margin:6px 0 12px;overflow-x:auto;padding-bottom:4px}
# .cell{background:var(--rule2)}
# .cell.l1{background:color-mix(in srgb,var(--acc) 22%,var(--bg))}
# .cell.l2{background:color-mix(in srgb,var(--acc) 45%,var(--bg))}
# .cell.l3{background:color-mix(in srgb,var(--acc) 72%,var(--bg))}
# .cell.l4{background:var(--acc)}
# .cell.future{visibility:hidden}
# .legend{display:flex;gap:3px;align-items:center;font:11px var(--mono);color:var(--mute)}
# .legend .cell{width:12px;height:12px;margin:0 1px}
# .legend span{margin:0 6px}

# /* toolbar */
# .toolbar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:16px}
# input[type=search],select{font:13px var(--mono);padding:9px 11px;border:1px solid var(--ink);
#   background:transparent;color:var(--ink);border-radius:0}
# select option{background:var(--bg);color:var(--ink)}
# input[type=search]{flex:1 1 260px;min-width:200px}
# .toolbar .count{margin-left:auto;font:12px var(--mono);color:var(--mute)}

# /* ledger table */
# .scroll{overflow-x:auto}
# table.ledger{width:100%;border-collapse:collapse;min-width:920px}
# table.ledger th{text-align:left;padding:0;border-top:2px solid var(--ink);border-bottom:1px solid var(--ink);
#   font:600 11px var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--mute)}
# table.ledger th button{all:unset;box-sizing:border-box;display:block;width:100%;padding:11px 12px 11px 0;
#   cursor:pointer;white-space:nowrap}
# table.ledger th button:hover{color:var(--ink)}
# table.ledger td{padding:12px 12px 12px 0;border-bottom:1px solid var(--rule2);vertical-align:middle}
# table.ledger tr.run{cursor:pointer}
# table.ledger tr.run:hover td{background:var(--panel)}
# table.ledger tr.run[aria-expanded="true"] td{background:var(--panel)}
# table.ledger tr.run[aria-expanded="true"] td:first-child{box-shadow:inset 3px 0 var(--acc);padding-left:10px}
# td.n{text-align:right;font-family:var(--mono);font-size:13px;font-variant-numeric:tabular-nums}
# .res{font:700 12px var(--mono);letter-spacing:.08em}
# .res.ok{color:var(--good)}.res.no{color:var(--bad)}
# .res::before{content:"\25A0";margin-right:6px}
# .caret{display:inline-block;width:14px;color:var(--mute);transition:transform .15s}
# tr[aria-expanded="true"] .caret{transform:rotate(90deg);color:var(--acc)}
# tr.detail>td{background:var(--panel);padding:20px 20px 24px}
# .more{display:block;margin:20px auto}

# /* detail */
# .seg{display:flex;gap:22px;margin-bottom:16px;border-bottom:1px solid var(--rule);flex-wrap:wrap}
# .seg button{font:600 11px var(--mono);letter-spacing:.12em;text-transform:uppercase;background:none;
#   border:0;color:var(--mute);padding:0 0 9px;cursor:pointer;border-bottom:2px solid transparent;margin-bottom:-1px}
# .seg button[aria-selected="true"]{color:var(--ink);border-bottom-color:var(--acc)}
# .panel-head{display:flex;gap:10px;align-items:center;justify-content:space-between;margin-bottom:10px}
# .st{font:600 11px var(--mono);letter-spacing:.1em;text-transform:uppercase}
# .st.good{color:var(--good)}.st.warn{color:var(--warn)}.st.mute{color:var(--mute)}
# pre.code{margin:0;padding:14px 16px;border-left:3px solid var(--ink);background:var(--bg);
#   font:12.5px/1.6 var(--mono);white-space:pre-wrap;overflow-wrap:anywhere;max-height:440px;overflow:auto}
# dl.kv{display:grid;grid-template-columns:minmax(130px,max-content) 1fr;gap:8px 24px;margin:0}
# dl.kv dt{font:600 11px var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--mute);padding-top:3px}
# dl.kv dd{margin:0;overflow-wrap:anywhere;min-width:0;font-size:14px}
# dl.kv dl.kv{padding-left:14px;border-left:1px solid var(--rule)}
# ul.plain{margin:0;padding-left:18px}
# ul.files{margin:0;padding:12px 12px 12px 30px;border-left:3px solid var(--ink);background:var(--bg);
#   max-height:320px;overflow:auto;font:12.5px/1.8 var(--mono)}

# /* experiments */
# .exps{border-top:2px solid var(--ink)}
# .exp{display:grid;grid-template-columns:56px minmax(0,1.3fr) minmax(0,1.2fr) minmax(0,1.3fr) auto;
#   gap:6px 22px;align-items:center;padding:18px 0;border-bottom:1px solid var(--rule)}
# .exp .no{font:400 30px/1 var(--serif);color:var(--acc);font-style:italic}
# .exp h3{margin:0;font:400 19px/1.25 var(--serif);overflow-wrap:anywhere}
# .exp .sub{font:12px var(--mono);color:var(--mute);overflow-wrap:anywhere}
# .exp .meta{display:flex;gap:14px;flex-wrap:wrap;font:12px var(--mono);color:var(--mute);margin-top:6px}
# .exp details{grid-column:2/-1}
# .exp summary{cursor:pointer;font:600 11px var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--mute)}
# .exp details[open] summary{margin-bottom:10px}

# @media (max-width:760px){
#   .wrap{padding:0 16px}
#   .cols{grid-template-columns:1fr}
#   .exp{grid-template-columns:44px 1fr}
#   .exp>*:nth-child(n+3){grid-column:2}
#   .row{grid-template-columns:96px 1fr auto}
# }
# @media print{
#   .actions,.toolbar,.tabs,.more{display:none!important}
#   [hidden]{display:block!important}
#   body{background:#fff;color:#000}
# }
# </style>
# </head>
# <body>

# <header class="mast">
#   <div class="wrap">
#     <div class="mast-bar">
#       <span class="eyebrow">SkillTest &middot; Archive ledger</span>
#       <span id="meta" class="eyebrow"></span>
#       <div class="actions">
#         <button id="theme" class="btn" type="button">Theme: Auto</button>
#         <button id="download" class="btn" type="button">Download JSON</button>
#       </div>
#     </div>
#     <h1>SkillTest <em>archive</em> report</h1>
#     <p id="finding" class="finding"></p>
#     <section id="figs" class="figs" aria-label="Key figures"></section>
#   </div>
# </header>

# <main class="wrap">
#   <nav class="tabs" role="tablist" aria-label="Report sections">
#     <button id="tab-overview" type="button" data-view="overview"><i>01</i>Overview</button>
#     <button id="tab-experiments" type="button" data-view="experiments"><i>02</i>Experiments <span class="mute" id="n-exp"></span></button>
#     <button id="tab-runs" type="button" data-view="runs"><i>03</i>Runs <span class="mute" id="n-runs"></span></button>
#     <button id="tab-issues" type="button" data-view="issues"><i>04</i>Records</button>
#   </nav>

#   <section id="view-overview"><div class="cols" id="overview-grid"></div></section>

#   <section id="view-experiments" hidden>
#     <div class="toolbar">
#       <input id="exp-search" type="search" placeholder="Search experiments" aria-label="Search experiments">
#       <span class="count" id="exp-count"></span>
#     </div>
#     <div class="exps" id="exp-grid"></div>
#   </section>

#   <section id="view-runs" hidden>
#     <div class="toolbar">
#       <input id="search" type="search" placeholder="Search runs  ( press / )" aria-label="Search runs">
#       <select id="provider" aria-label="Provider"><option value="">All providers</option></select>
#       <select id="model" aria-label="Model"><option value="">All models</option></select>
#       <select id="condition" aria-label="Condition"><option value="">All conditions</option></select>
#       <select id="result" aria-label="Result">
#         <option value="">Any result</option>
#         <option value="pass">Pass only</option>
#         <option value="fail">Fail only</option>
#       </select>
#       <button id="reset" class="btn" type="button">Reset</button>
#       <span class="count" id="run-count"></span>
#     </div>
#     <div class="scroll">
#       <table class="ledger">
#         <thead><tr id="run-head"></tr></thead>
#         <tbody id="run-body"></tbody>
#       </table>
#     </div>
#     <button id="more" class="btn more" type="button" hidden>Show more</button>
#   </section>

#   <section id="view-issues" hidden><div class="cols" id="issues-grid"></div></section>
#   <div style="height:64px"></div>
# </main>

# <script id="archive-data" type="application/json">__DATA__</script>
# <script>
# "use strict";

# const data = JSON.parse(document.getElementById("archive-data").textContent);
# const $ = (s, r = document) => r.querySelector(s);

# /* ---------- DOM helper (text only, never innerHTML) ---------- */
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

# /* ---------- formatting ---------- */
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
# const fmtPct = (a, b) => (b ? (100 * a / b).toFixed(1) + "%" : NA);
# const fmtDur = s => {
#   if (num(s) === null) return NA;
#   if (s < 1) return Math.round(s * 1000) + " ms";
#   if (s < 60) return s.toFixed(1) + " s";
#   const t = Math.round(s);
#   return Math.floor(t / 60) + "m " + String(t % 60).padStart(2, "0") + "s";
# };
# const fmtDate = v => {
#   if (!v) return NA;
#   const d = new Date(v);
#   return isNaN(d) ? String(v) : d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
# };
# const rateCls = (a, b) => (!b ? "" : a / b >= 0.8 ? "good" : a / b >= 0.5 ? "warn" : "bad");

# /* ---------- normalise ---------- */
# const CONDS = ["baseline", "skill", "control"];
# const runs = (Array.isArray(data.runs) ? data.runs : []).map((item, i) => {
#   const r = obj(item.record), a = obj(r.agent_result);
#   const e2e = typeof r.end_to_end_success === "boolean"
#   ? r.end_to_end_success
#   : r.end_to_end_success == null
#     && typeof r.agent_success === "boolean"
#     && typeof r.evaluation_passed === "boolean"
#     ? r.agent_success && r.evaluation_passed
#     : false;
#   const o = {
#     i, item, r, a, e2e,
#     id: String(r.run_id ?? "unknown"),
#     task: r.task_id ?? r.task ?? "",
#     provider: r.provider ?? "",
#     model: r.model ?? "",
#     condition: r.condition ?? "",
#     exec: r.agent_success === true,
#     evalPassed: typeof r.evaluation_passed === "boolean"
#     ? r.evaluation_passed
#     : null,
#     tokens: num(r._total_tokens ?? a.total_tokens),
#     input: num(r._input_tokens ?? a.input_tokens),
#     output: num(r._output_tokens ?? a.output_tokens),
#     duration: num(a.duration_seconds ?? r.duration),
#     started: r.started_at ?? "",
#     failure: r.failure_category ?? a.failure_category ?? "",
#     experiment: r._experiment_id ?? "",
#     source: r._source ?? ""
#   };
#   o.search = [o.id, o.task, o.provider, o.model, o.condition, o.failure, o.experiment, o.source]
#     .join(" ").toLowerCase();
#   return o;
# });
# const experiments = Array.isArray(data.experiments) ? data.experiments : [];

# function agg(list) {
#   const o = {
#     runs: list.length, exec: 0, evaluated: 0, evalPassed: 0, e2e: 0,
#     tokens: null, input: null, output: null,
#     dur: 0, durN: 0,
#     tokenN: 0, inputN: 0, outputN: 0
#   };

#   for (const r of list) {
#     if (r.exec) o.exec++;
#     if (r.evalPassed != null) {
#       o.evaluated++;
#       if (r.evalPassed === true) o.evalPassed++;
#     }
#     if (r.e2e) o.e2e++;

#     if (r.tokens !== null) {
#       o.tokens = (o.tokens ?? 0) + r.tokens;
#       o.tokenN++;
#     }
#     if (r.input !== null) {
#       o.input = (o.input ?? 0) + r.input;
#       o.inputN++;
#     }
#     if (r.output !== null) {
#       o.output = (o.output ?? 0) + r.output;
#       o.outputN++;
#     }

#     if (r.duration != null) {
#       o.dur += r.duration;
#       o.durN++;
#     }
#   }

#   o.avgDur = o.durN ? o.dur / o.durN : null;
#   return o;
# }
# const ALL = agg(runs);

# /* ---------- components ---------- */
# function tag(c) {
#   const s = h("span", { class: "tag", text: c || "unknown" });
#   s.style.setProperty("--chip", `var(--c-${CONDS.includes(c) ? c : "baseline"})`);
#   return s;
# }
# const result = ok => h("span", { class: "res " + (ok ? "ok" : "no"), text: ok ? "PASS" : "FAIL" });
# const status = s => h("span", {
#   class: "st " + (s === "available" ? "good" : s === "missing" ? "mute" : "warn"),
#   text: String(s || "unknown")
# });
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

# /* ---------- masthead ---------- */
# (function masthead() {
#   const f = data.filters || {};
#   const bits = ["Generated " + fmtDate(data.generated_at)];
#   if (f.provider) bits.push(f.provider);
#   if (f.model) bits.push(f.model);
#   if (!f.provider && !f.model) bits.push("all providers and models");
#   $("#meta").textContent = bits.join("  \u00b7  ");

#   const by = c => agg(runs.filter(r => r.condition === c));
#   const b = by("baseline"), s = by("skill");
#   let t;
#   if (!runs.length) t = "No runs were found in this archive.";
#   else {
#     t = `Across ${fmtInt(ALL.runs)} recorded runs, ${fmtPct(ALL.e2e, ALL.runs)} passed end to end.`;
#     if (b.runs && s.runs) {
#       const d = 100 * (s.e2e / s.runs - b.e2e / b.runs);
#       t += ` With the skill, ${fmtPct(s.e2e, s.runs)} passed against ${fmtPct(b.e2e, b.runs)} for baseline: ` +
#            `${d >= 0 ? "+" : "\u2212"}${Math.abs(d).toFixed(1)} points.`;
#     }
#     if (ALL.runs < 30) t += " Small sample, so read this as descriptive only.";
#   }
#   $("#finding").textContent = t;

#   const items = [
#     ["Runs", fmtInt(ALL.runs), `${fmtInt(experiments.length)} experiments`, ""],
#     ["Execution", fmtPct(ALL.exec, ALL.runs), `${ALL.exec} of ${ALL.runs} runs`, rateCls(ALL.exec, ALL.runs)],
#     ["Evaluation", fmtPct(ALL.evalPassed, ALL.evaluated), `${ALL.evalPassed} of ${ALL.evaluated} evaluated`, rateCls(ALL.evalPassed, ALL.evaluated)],
#     ["End to end", fmtPct(ALL.e2e, ALL.runs), `${ALL.e2e} of ${ALL.runs} runs`, rateCls(ALL.e2e, ALL.runs)],
#     ["Tokens", fmtTok(ALL.tokens), `${fmtTok(ALL.input)} in \u00b7 ${fmtTok(ALL.output)} out`, ""],
#     ["Avg duration", fmtDur(ALL.avgDur), "per agent run", ""]
#   ];
#   $("#figs").append(...items.map(([l, v, sub, c]) =>
#     h("div", { class: "fig-n " + c },
#       h("div", { class: "lbl", text: l }),
#       h("div", { class: "v", text: v }),
#       h("div", { class: "s", text: sub }))));
#   $("#n-exp").textContent = experiments.length;
#   $("#n-runs").textContent = runs.length;
# })();

# /* ---------- overview ---------- */
# function heatmap() {
#   const daily = {};
#   for (const r of runs) {
#     if (!r.started || r.tokens == null) continue;
#     const d = new Date(r.started);
#     if (isNaN(d)) continue;
#     const k = d.toISOString().slice(0, 10);
#     daily[k] = (daily[k] || 0) + r.tokens;
#   }
#   const now = new Date();
#   const today = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
#   const wd = (new Date(today).getUTCDay() + 6) % 7;
#   const start = today - (wd + 77) * 864e5;
#   const vals = Object.values(daily).filter(v => v > 0).sort((a, b) => a - b);
#   const cuts = vals.length ? [1, 2, 3].map(i => vals[Math.min(vals.length - 1, Math.floor(vals.length * i / 4))]) : [];
#   const level = v => (v <= 0 ? 0 : 1 + cuts.filter(c => v >= c).length);

#   const grid = h("div", { class: "heat", role: "img", "aria-label": "Token activity over the last 12 weeks" });
#   for (let w = 0; w < 12; w++) for (let d = 0; d < 7; d++) {
#     const t = start + (w * 7 + d) * 864e5;
#     const key = new Date(t).toISOString().slice(0, 10);
#     const v = daily[key] || 0;
#     const c = h("div", { class: "cell l" + level(v) + (t > today ? " future" : "") });
#     c.title = `${key}: ${fmtTok(v)} tokens`;
#     grid.append(c);
#   }
#   const legend = h("div", { class: "legend" }, h("span", { text: "less" }),
#     [0, 1, 2, 3, 4].map(l => h("div", { class: "cell l" + l })), h("span", { text: "more" }));
#   return [grid, legend];
# }

# function barList(entries, cls) {
#   if (!entries.length) return empty("Nothing recorded.");
#   const max = Math.max(...entries.map(e => e[1]));
#   return h("div", { class: "rows" }, entries.map(([name, value, label]) =>
#     h("div", { class: "row" },
#       h("div", { class: "name", title: String(name), text: name }),
#       bar(value, max, cls),
#       h("div", { class: "num", text: label }))));
# }

# (function overview() {
#   const g = $("#overview-grid");

#   const conds = [...new Set([...CONDS, ...runs.map(r => r.condition).filter(Boolean)])]
#     .filter(c => runs.some(r => r.condition === c));
#   const condRows = conds.length
#     ? h("div", { class: "rows" }, conds.map(c => {
#         const a = agg(runs.filter(r => r.condition === c));
#         return h("div", { class: "row" },
#           h("div", null, tag(c)),
#           bar(a.e2e, a.runs, rateCls(a.e2e, a.runs)),
#           h("div", { class: "num", text: `${fmtPct(a.e2e, a.runs)}  ${a.e2e}/${a.runs}` }));
#       }))
#     : empty("No condition data recorded.");
#   g.append(figure("Success by condition", "Share of runs that executed and passed evaluation.", condRows));

# const byPM = {};
# for (const r of runs) {
#   if (r.tokens === null) continue;

#   const k = [r.provider, r.model].filter(Boolean).join(" \u00b7 ") || "Unknown";
#   byPM[k] = (byPM[k] || 0) + r.tokens;
# }
#   g.append(figure("Token ledger", "Total tokens by provider and model.",
#     barList(Object.entries(byPM).sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, v, fmtTok(v)]))));

#   const fails = {};
#   for (const r of runs) if (r.failure) fails[r.failure] = (fails[r.failure] || 0) + 1;
#   const fe = Object.entries(fails).sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, v, String(v)]);
#   g.append(figure("Failures", "Runs carrying a failure category.",
#     fe.length ? barList(fe, "bad") : empty("No categorized failures recorded.")));

#   g.append(figure("Activity", "Daily token totals over the last twelve weeks. Darker means busier.", heatmap()));
# })();

# /* ---------- experiments ---------- */
# function renderExperiments() {
#   const q = $("#exp-search").value.trim().toLowerCase();
#   const grid = $("#exp-grid");
#   grid.replaceChildren();

#   const list = experiments.filter(item => {
#     item = obj(item);
#     const s = obj(item.summary);
#     return !q || [s.id, s.task, s.provider, s.model, s.status].join(" ").toLowerCase().includes(q);
#   });
#   $("#exp-count").textContent = `${list.length} of ${experiments.length} experiments`;
#   if (!list.length) { grid.append(empty("No experiments match.")); return; }

#   list.forEach((item, idx) => {
#     item = obj(item);
#     const s = obj(item.summary);
#     const linked = runs.filter(r => r.experiment && r.experiment === s.id);
#     const a = agg(linked);
#     const arts = obj(item.artifacts);
#     const ok = k => obj(arts[k]).status === "available";

#     grid.append(h("div", { class: "exp" },
#       h("div", { class: "no", text: "E" + String(idx + 1).padStart(2, "0") }),
#       h("div", null,
#         h("h3", { text: s.task || "Unknown task" }),
#         h("div", { class: "sub", text: String(s.id ?? "Unknown").slice(0, 24) })),
#       h("div", { class: "sub", text: [s.provider, s.model].filter(Boolean).join(" \u00b7 ") || NA },
#         h("div", { class: "meta" },
#           h("span", { text: `${s.run_count ?? linked.length} runs` }),
#           s.repetitions != null ? h("span", { text: `${s.repetitions} reps` }) : null,
#           h("span", { text: `${fmtTok(a.tokens)} tokens` }),
#           h("span", { text: String(s.status ?? "Unknown") }))),
#       h("div", null,
#         h("div", { class: "row", style: "grid-template-columns:1fr auto" },
#           bar(a.e2e, a.runs, rateCls(a.e2e, a.runs)),
#           h("div", { class: "num", text: linked.length ? fmtPct(a.e2e, a.runs) : NA })),
#         h("div", { class: "meta" },
#           h("span", { class: ok("experiment") ? "" : "mute", text: "record " + ((arts.experiment || {}).status || "unknown") }),
#           h("span", { class: ok("manifest") ? "" : "mute", text: "manifest " + ((arts.manifest || {}).status || "unknown") }))),
#       h("button", { class: "btn", type: "button", text: "View runs",
#         onclick: () => { $("#search").value = String(s.id ?? ""); state.q = $("#search").value; state.limit = 50; show("runs"); renderRuns(); } }),
#       h("details", null, h("summary", { text: "Raw experiment data" }),
#         h("pre", { class: "code", text: JSON.stringify(item, null, 2) }))));
#   });
# }
# $("#exp-search").addEventListener("input", renderExperiments);

# /* ---------- runs ---------- */
# const state = { q: "", provider: "", model: "", cond: "", result: "", key: "started", dir: -1, limit: 50 };
# const open = new Set();

# const cols = [
#   ["id", "Run"], ["task", "Task"], ["condition", "Condition"], ["pm", "Provider \u00b7 model"],
#   ["result", "Result"], ["tokens", "Tokens"], ["duration", "Time"], ["started", "Started"]
# ];
# const getter = {
#   id: r => r.id, task: r => r.task, condition: r => r.condition,
#   pm: r => (r.provider + " " + r.model).trim(), result: r => (r.e2e ? 1 : 0),
#   tokens: r => r.tokens, duration: r => r.duration, started: r => r.started
# };
# const descFirst = new Set(["result", "tokens", "duration", "started"]);

# function buildHead() {
#   $("#run-head").replaceChildren(...cols.map(([k, label]) => {
#     const b = h("button", { type: "button", text: label });
#     b.addEventListener("click", () => {
#       if (state.key === k) state.dir *= -1;
#       else { state.key = k; state.dir = descFirst.has(k) ? -1 : 1; }
#       renderRuns();
#     });
#     return h("th", { scope: "col", "data-key": k }, b);
#   }));
# }

# function populate(select, field) {
#   for (const v of [...new Set(runs.map(r => r[field]).filter(Boolean))].sort())
#     select.append(h("option", { value: v, text: v }));
# }

# function artifactBlock(art, label) {
#   if (!art) return empty(label + " not recorded.");
#   const has = typeof art.content === "string" && art.content;
#   return h("div", null,
#     h("div", { class: "panel-head" }, status(art.status), has ? copyButton(() => art.content) : null),
#     has ? h("pre", { class: "code", text: art.content })
#         : empty(art.status === "available" ? "Empty." : label + " is " + (art.status || "unavailable") + "."));
# }

# function buildDetail(run) {
#   const arts = run.item.artifacts || {};
#   const panels = {
#     Summary: () => h("dl", { class: "kv" },
#       [
#         ["Task", run.task || NA],
#         ["Started", fmtDate(run.started)],
#         ["Execution", run.exec ? "success" : "failed"],
#         ["Evaluation", run.evalPassed == null ? "not evaluated" : run.evalPassed ? "passed" : "failed"],
#         ["End to end", run.e2e ? "success" : "failure"],
#         ["Failure", run.failure || "none"],
#         ["Tokens in / out / total", `${fmtInt(run.input)} / ${fmtInt(run.output)} / ${fmtInt(run.tokens)}`],
#         ["Duration", fmtDur(run.duration)],
#         ["Experiment", run.experiment || "standalone"],
#         ["Source", run.source || NA],
#         ["Result file", (arts.result || {}).path || run.r._result_file || NA],
#         ["Workspace", run.r.workspace || NA]
#       ].map(([k, v]) => [h("dt", { text: k }), h("dd", { text: String(v) })])),
#     Prompt: () => artifactBlock(arts.prompt, "Prompt"),
#     Response: () => artifactBlock(arts.agent_response, "Agent response"),
#     Workspace: () => {
#       const w = arts.workspace;
#       if (!w) return empty("Workspace not recorded.");
#       const files = w.files || [];
#       return h("div", null,
#         h("div", { class: "panel-head" },
#           h("span", null, status(w.status), "  ", h("span", { class: "mono mute", text: w.path || "" })),
#           h("span", { class: "mono mute", text: `${files.length} files` })),
#         files.length ? h("ul", { class: "files" }, files.map(f => h("li", { text: f }))) : empty("No files listed."));
#     },
#     "Raw JSON": () => {
#       const text = JSON.stringify(run.item, null, 2);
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
#   select("Summary");
#   return h("div", null, seg, view);
# }

# function renderRuns() {
#   const q = state.q.trim().toLowerCase();
#   let list = runs.filter(r =>
#     (!q || r.search.includes(q)) &&
#     (!state.provider || r.provider === state.provider) &&
#     (!state.model || r.model === state.model) &&
#     (!state.cond || r.condition === state.cond) &&
#     (!state.result || (state.result === "pass") === r.e2e));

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

#   for (const th of $("#run-head").children) {
#     const k = th.dataset.key;
#     th.setAttribute("aria-sort", k === state.key ? (state.dir > 0 ? "ascending" : "descending") : "none");
#     th.firstChild.textContent = cols.find(c => c[0] === k)[1] + (k === state.key ? (state.dir > 0 ? "  \u25b2" : "  \u25bc") : "");
#   }

#   const visible = list.slice(0, state.limit);
#   $("#run-count").textContent = `${list.length} of ${runs.length} runs`;
#   const body = $("#run-body");
#   body.replaceChildren();

#   if (!visible.length)
#     body.append(h("tr", null, h("td", { colspan: cols.length }, empty("No runs match the current filters."))));

#   for (const run of visible) {
#     const isOpen = open.has(run.i);
#     const tr = h("tr", { class: "run", tabindex: "0", "aria-expanded": String(isOpen) },
#       h("td", { class: "mono", title: run.id }, h("span", { class: "caret", text: "\u25b8" }), run.id.slice(0, 12)),
#       h("td", { text: run.task || NA }),
#       h("td", null, tag(run.condition)),
#       h("td", null, run.provider || NA, run.model ? h("div", { class: "mono mute", text: run.model }) : null),
#       h("td", null, result(run.e2e)),
#       h("td", { class: "n", text: fmtTok(run.tokens) }),
#       h("td", { class: "n", text: fmtDur(run.duration) }),
#       h("td", { class: "mono", text: fmtDate(run.started) }));
#     const toggle = () => { open.has(run.i) ? open.delete(run.i) : open.add(run.i); renderRuns(); };
#     tr.addEventListener("click", toggle);
#     tr.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
#     body.append(tr);
#     if (isOpen) body.append(h("tr", { class: "detail" }, h("td", { colspan: cols.length }, buildDetail(run))));
#   }

#   const more = $("#more");
#   more.hidden = list.length <= state.limit;
#   more.textContent = `Show more (${list.length - state.limit} remaining)`;
# }

# /* ---------- records ---------- */
# (function records() {
#   const g = $("#issues-grid");
#   g.append(figure("Archive inventory", "What was discovered in the archive.", tree(data.inventory || {})));
#   g.append(figure("Issues", "Problems found while reading the archive.", tree(data.issues || {})));
# })();

# /* ---------- tabs, theme, download ---------- */
# const views = ["overview", "experiments", "runs", "issues"];
# function show(name) {
#   if (!views.includes(name)) name = "overview";
#   for (const v of views) {
#     $("#view-" + v).hidden = v !== name;
#     $("#tab-" + v).setAttribute("aria-selected", String(v === name));
#   }
#   try { history.replaceState(null, "", "#" + name); } catch {}
# }
# for (const b of document.querySelectorAll(".tabs button")) {
#   b.setAttribute("role", "tab");
#   b.addEventListener("click", () => show(b.dataset.view));
# }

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
#   const a = h("a", { href: url, download: "archive-report.json" });
#   document.body.append(a); a.click(); a.remove();
#   setTimeout(() => URL.revokeObjectURL(url), 1000);
# });

# /* ---------- wiring ---------- */
# populate($("#provider"), "provider");
# populate($("#model"), "model");
# populate($("#condition"), "condition");
# buildHead();

# const bind = (sel, key) => {
#   const el = $(sel);
#   const fn = () => { state[key] = el.value; state.limit = 50; renderRuns(); };
#   el.addEventListener("input", fn);
#   el.addEventListener("change", fn);
# };
# bind("#search", "q"); bind("#provider", "provider"); bind("#model", "model");
# bind("#condition", "cond"); bind("#result", "result");

# $("#reset").addEventListener("click", () => {
#   for (const id of ["#search", "#provider", "#model", "#condition", "#result"]) $(id).value = "";
#   Object.assign(state, { q: "", provider: "", model: "", cond: "", result: "", limit: 50 });
#   renderRuns();
# });
# $("#more").addEventListener("click", () => { state.limit += 50; renderRuns(); });

# document.addEventListener("keydown", e => {
#   if (e.key === "/" && !/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName)) {
#     e.preventDefault(); show("runs"); $("#search").focus();
#   }
# });

# renderExperiments();
# renderRuns();
# show(location.hash.slice(1));
# </script>
# </body>
# </html>
# """
#     return template.replace("__DATA__", payload)

def _html_report_document(data):
    """Build a self-contained interactive HTML archive report."""
    return build_page(
        title="Tameshi Archive Report",
        command="tameshi reports archive",
        download="archive-report.json",
        data=data,
        script=_ARCHIVE_SCRIPT,
    )


def export_html_report(
    runs_dir,
    provider=None,
    model=None,
    output_path=None,
):
    """Write a self-contained interactive HTML archive report."""
    root = Path(runs_dir)

    if output_path is None:
        output_path = (
            root / "reports" / "archive" / "archive-report.html"
        )

    output_path = Path(output_path)

    data = build_archive_export(
        runs_dir=root,
        provider=provider,
        model=model,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        _html_report_document(data),
        encoding="utf-8",
    )

    return output_path


def build_text_report(data):
    """Build a concise plain-text archive snapshot."""
    if not isinstance(data, dict):
        data = {}

    summary = data.get("summary")
    if not isinstance(summary, dict):
        summary = {}

    experiments = data.get("experiments")
    if not isinstance(experiments, list):
        experiments = []

    runs = data.get("runs")
    if not isinstance(runs, list):
        runs = []

    issues = data.get("issues")
    if not isinstance(issues, dict):
        issues = {}

    lines = [
        "SKILLTEST ARCHIVE REPORT",
        "=" * 60,
        f"Generated: {data.get('generated_at', 'Unknown')}",
        "",
        "SUMMARY",
        "-" * 60,
    ]

    for key, value in summary.items():
        lines.append(f"{key.replace('_', ' ').title()}: {value}")

    lines.extend([
        "",
        f"Experiments: {len(experiments)}",
        f"Runs: {len(runs)}",
        "",
        "EXPERIMENTS",
        "-" * 60,
    ])

    for item in experiments:
        if not isinstance(item, dict):
            item = {}

        experiment = item.get("summary")
        if not isinstance(experiment, dict):
            experiment = {}

        lines.append(
            f"{experiment.get('id', 'Unknown')} | "
            f"Task: {experiment.get('task', 'Unknown')} | "
            f"Provider: {experiment.get('provider', 'Unknown')} | "
            f"Model: {experiment.get('model', 'Unknown')} | "
            f"Runs: {experiment.get('run_count', 0)} | "
            f"Status: {experiment.get('status', 'Unknown')}"
        )

    lines.extend([
        "",
        "RUNS",
        "-" * 60,
    ])

    for item in runs:
        if not isinstance(item, dict):
            item = {}

        record = item.get("record")
        if not isinstance(record, dict):
            record = {}

        artifacts = item.get("artifacts")
        if not isinstance(artifacts, dict):
            artifacts = {}

        lines.append(
            f"{record.get('run_id', 'Unknown')} | "
            f"{record.get('provider', 'Unknown')} | "
            f"{record.get('model', 'Unknown')} | "
            f"{record.get('condition', 'N/A')} | "
            f"Success: {record.get('end_to_end_success', 'Unknown')}"
        )

        statuses = []
        for name, artifact in artifacts.items():
            if not isinstance(artifact, dict):
                artifact = {}
            statuses.append(
                f"{name}: {artifact.get('status', 'unknown')}"
            )

        lines.append(f"  Artifacts: {', '.join(statuses)}")

    lines.extend([
        "",
        "ARCHIVE ISSUES",
        "-" * 60,
        json.dumps(issues, indent=2, ensure_ascii=False),
        "",
    ])

    return "\n".join(lines)


def export_txt_report(
    runs_dir,
    provider=None,
    model=None,
    output_path=None,
):
    """Write a concise plain-text archive report."""
    root = Path(runs_dir)

    if output_path is None:
        output_path = (
            root / "reports" / "archive" / "archive-report.txt"
        )

    output_path = Path(output_path)

    data = build_archive_export(
        runs_dir=root,
        provider=provider,
        model=model,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        build_text_report(data),
        encoding="utf-8",
    )

    return output_path



def export_csv_report(
    runs_dir,
    provider=None,
    model=None,
    output_path=None,
):
    """Export individual benchmark runs as CSV rows."""
    root = Path(runs_dir)

    if output_path is None:
        output_path = (
            root / "reports" / "archive" / "archive-runs.csv"
        )

    output_path = Path(output_path)

    data = build_archive_export(
        runs_dir=root,
        provider=provider,
        model=model,
    )

    if not isinstance(data, dict):
        data = {}

    runs = data.get("runs")
    if not isinstance(runs, list):
        runs = []

    fieldnames = [
        "run_id",
        "task_id",
        "provider",
        "model",
        "condition",
        "agent_success",
        "evaluation_passed",
        "end_to_end_success",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "duration_seconds",
        "failure_category",
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=fieldnames,
        )
        writer.writeheader()

        for item in runs:
            if not isinstance(item, dict):
                item = {}

            record = item.get("record")
            if not isinstance(record, dict):
                record = {}

            agent_result = record.get("agent_result")
            if not isinstance(agent_result, dict):
                agent_result = {}

            writer.writerow({
                "run_id": record.get("run_id"),
                "task_id": record.get("task_id"),
                "provider": record.get("provider"),
                "model": record.get("model"),
                "condition": record.get("condition"),
                "agent_success": record.get("agent_success"),
                "evaluation_passed": record.get("evaluation_passed"),
                "end_to_end_success": record.get("end_to_end_success"),
                "input_tokens": record.get("_input_tokens"),
                "output_tokens": record.get("_output_tokens"),
                "total_tokens": record.get("_total_tokens"),
                "duration_seconds": agent_result.get("duration_seconds"),
                "failure_category": (
                    record.get("failure_category")
                    or agent_result.get("failure_category")
                ),
            })

    return output_path
