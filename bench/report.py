import html
import json
import shutil
from string import Template

from .config import DOCS, RESULTS, ROOT, load_config

GROUPS = ["missing-field", "arithmetic", "code-list", "structure"]
HEADER = ["Server (version)", "Check type", "Seeds accepted", "Detection", "Missing field",
          "Arithmetic", "Code list", "Structure", "Flagged (any reason)", "False positives",
          "Rule named", "Explained", "Errors /100", "Median ms"]
DEFINITIONS = ("Seeds accepted: valid invoices the server accepted. Detection: broken copies of "
               "those accepted seeds that the server flagged invalid; copies of seeds it already "
               "rejected are excluded, since flagging them says nothing about the change. "
               "Flagged (any reason): all broken invoices flagged invalid. False positives: valid "
               "invoices flagged invalid. Rule named: flagged cases where the server named a rule "
               "KoSIT also reported. Explained: flagged cases with a sentence of five or more words. "
               "Undecided replies count as not detected.")


def _cell(f: dict | None) -> str:
    return f"{f['n']}/{f['of']}" if f and f.get("of") else "-"


def _pct(f: dict | None) -> str:
    return f"{round(100 * f['n'] / f['of'])}%" if f and f.get("of") else "-"


def _rows(scores: dict) -> list[list[str]]:
    rows = []
    for name, s in scores["servers"].items():
        label, layer = f"{name} ({s['version']})", s.get("layer") or ""
        if s["status"] != "scored":
            rows.append([label, layer, s["status"]] + [""] * (len(HEADER) - 3))
            continue
        rows.append([label, layer, _cell(s["seeds_accepted"]),
                     (f"{_pct(s['detection_paired'])} ({_cell(s['detection_paired'])})"
                      if s["detection_paired"].get("of") else "-"),
                     *[_cell(s["paired_by_group"][g]) for g in GROUPS],
                     _cell(s["detection"]), _cell(s["false_positives"]), _cell(s["rule_named"]),
                     _cell(s["explanation"]), str(s["errors_per_100"]), str(s["median_ms"])])
    return rows


def _meta(scores: dict) -> str:
    run, c, ref = scores.get("run", {}), scores["corpus"], scores["reference"]
    return (f"Run {scores['date']}, commit {run.get('commit', '?')}. "
            f"{c['valid']} valid and {c['broken']} broken XRechnung 3.0 UBL invoices "
            f"({c['dropped']} mutants dropped because KoSIT accepted them). "
            f"Ground truth: KoSIT {ref['validator']} with {ref['configuration']}.")


def _notes(scores: dict) -> list[tuple[str, dict]]:
    return [(n, s) for n, s in scores["servers"].items() if s.get("setup_minutes") or s.get("friction")]


def _markdown(scores: dict) -> str:
    d = scores["date"]
    lines = ["# Results", "", "> Preliminary. Server authors have been sent their results.", "",
             _meta(scores), "", f"Command: `{scores.get('run', {}).get('command', '?')}`", "",
             "| " + " | ".join(HEADER) + " |", "|" + "---|" * len(HEADER)]
    lines += ["| " + " | ".join(r) + " |" for r in _rows(scores)]
    lines += ["", DEFINITIONS, "",
              f"Raw responses: [results/raw/{d}/](results/raw/{d}/) · "
              f"Per-case verdicts: [results/{d}/cases.json](results/{d}/cases.json)"]
    if _notes(scores):
        lines += ["", "## Setup notes", ""]
        lines += [f"- **{n}**: {s.get('friction') or ''}".rstrip() for n, s in _notes(scores)]
    return "\n".join(lines) + "\n"


PAGE = Template("""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>einvoice-mcp-bench leaderboard</title>
<style>
:root { --bg:#fff; --fg:#1a1a1a; --muted:#5f6368; --line:#e3e3e3; --head:#f5f5f5; --accent:#1a5fb4; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#121212; --fg:#ececec; --muted:#a0a0a0; --line:#2e2e2e; --head:#1c1c1c; --accent:#78aeed; } }
body { font: 15px/1.55 system-ui, -apple-system, Segoe UI, sans-serif; background: var(--bg); color: var(--fg);
       max-width: 1200px; margin: 2rem auto; padding: 0 16px; }
a { color: var(--accent); }
h1 { font-size: 1.6rem; margin-bottom: .25rem; }
.badge { display:inline-block; font-size:.75rem; padding:.1rem .5rem; border:1px solid var(--line);
         border-radius: 999px; color: var(--muted); margin-left: .5rem; vertical-align: middle; }
.wrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 8px; margin: 1.25rem 0; }
table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
th, td { border-bottom: 1px solid var(--line); padding: .5rem .7rem; text-align: left; white-space: nowrap; }
th { background: var(--head); font-weight: 600; position: sticky; top: 0; }
td.key { font-weight: 600; }
tr:last-child td { border-bottom: none; }
.meta, .defs { color: var(--muted); }
.defs { font-size: .9rem; max-width: 70ch; }
ul.notes { padding-left: 1.2rem; }
</style></head><body>
<h1>Can AI agents trust e-invoice MCP tools?<span class="badge">preliminary</span></h1>
<p class="meta">$meta</p>
<div class="wrap"><table><thead><tr>$head</tr></thead><tbody>
$body</tbody></table></div>
<p class="defs">$definitions</p>
$notes
<p><a href="$repo">Repository, method and limitations</a> &middot;
<a href="$cases">Per-case verdicts</a> &middot; <a href="scores.json">scores.json</a></p>
</body></html>
""")


def _html(scores: dict, repo: str) -> str:
    e, d = html.escape, scores["date"]
    body = ""
    for name, row in zip(scores["servers"], _rows(scores)):
        link = f"{repo}/tree/main/results/raw/{d}/{name}"
        cells = [f'<td><a href="{e(link)}">{e(row[0])}</a></td>']
        cells += [f'<td class="key">{e(c)}</td>' if i == 2 else f"<td>{e(c)}</td>"
                  for i, c in enumerate(row[1:])]
        body += "<tr>" + "".join(cells) + "</tr>\n"
    notes = ""
    if _notes(scores):
        items = "".join(f"<li><b>{e(n)}</b>: {e(s.get('friction') or '')}</li>" for n, s in _notes(scores))
        notes = f"<h2>Setup notes</h2><ul class=\"notes\">{items}</ul>"
    return PAGE.substitute(meta=e(_meta(scores)), definitions=e(DEFINITIONS), body=body, notes=notes,
                           head="".join(f"<th>{e(h)}</th>" for h in HEADER), repo=e(repo),
                           cases=e(f"{repo}/blob/main/results/{d}/cases.json"))


def report(date: str) -> None:
    src = RESULTS / date / "scores.json"
    if not src.exists():
        raise SystemExit(f"{src} not found; run `einvoice-bench score` first.")
    scores = json.loads(src.read_text(encoding="utf-8"))
    repo = load_config()[0].get("repo_url", "")
    (ROOT / "RESULTS.md").write_text(_markdown(scores), encoding="utf-8")
    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(_html(scores, repo), encoding="utf-8")
    shutil.copy(src, DOCS / "scores.json")   # the page's data, downloadable from the site
    print("wrote RESULTS.md, docs/index.html and docs/scores.json")