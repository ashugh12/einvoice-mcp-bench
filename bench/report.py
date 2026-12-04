import html
import json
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
               "invoices flagged invalid. Rule named: flagged cases where the server named a rule KoSIT also reported. "
               "Explained: flagged cases with a sentence of five or more words. "
               "Undecided replies count as not detected.")


def _cell(f: dict | None) -> str:
    return f"{f['n']}/{f['of']}" if f and f.get("of") else "-"


def _rows(scores: dict) -> list[list[str]]:
    rows = []
    for name, s in scores["servers"].items():
        label, layer = f"{name} ({s['version']})", s.get("layer") or ""
        if s["status"] != "scored":
            rows.append([label, layer, s["status"]] + [""] * (len(HEADER) - 3))
            continue
        rows.append([label, layer, _cell(s["seeds_accepted"]), _cell(s["detection_paired"]),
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


def _markdown(scores: dict) -> str:
    d = scores["date"]
    lines = ["# Results", "", _meta(scores),
             f"Command: `{scores.get('run', {}).get('command', '?')}`", "",
             "| " + " | ".join(HEADER) + " |", "|" + "---|" * len(HEADER)]
    lines += ["| " + " | ".join(r) + " |" for r in _rows(scores)]
    lines += ["", DEFINITIONS, "",
              f"Raw responses: [results/raw/{d}/](results/raw/{d}/) · "
              f"Per-case verdicts: [results/{d}/cases.json](results/{d}/cases.json)"]
    notes = [(n, s) for n, s in scores["servers"].items() if s.get("setup_minutes") or s.get("friction")]
    if notes:
        lines += ["", "## Setup notes", ""]
        lines += [f"- **{n}**: {s.get('setup_minutes', '?')} min to first verdict. {s.get('friction') or ''}"
                  for n, s in notes]
    return "\n".join(lines) + "\n"


PAGE = Template("""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>einvoice-mcp-bench results</title>
<style>
:root { --bg:#fff; --fg:#1a1a1a; --muted:#666; --line:#ddd; --head:#f4f4f4; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#111; --fg:#eee; --muted:#aaa; --line:#333; --head:#1c1c1c; } }
body { font: 15px/1.5 system-ui, sans-serif; background: var(--bg); color: var(--fg);
       max-width: 1100px; margin: 2rem auto; padding: 0 1rem; }
a { color: inherit; }
.wrap { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; }
th, td { border-bottom: 1px solid var(--line); padding: .45rem .6rem; text-align: left; white-space: nowrap; }
th { background: var(--head); }
.meta { color: var(--muted); }
</style></head><body>
<h1>Which XRechnung MCP servers catch invoice errors?</h1>
<p class="meta">$meta</p>
<div class="wrap"><table><thead><tr>$head</tr></thead><tbody>
$body</tbody></table></div>
<p class="meta">$definitions</p>
<p><a href="$repo">Repository, method and limitations</a> &middot;
<a href="$cases">Per-case verdicts</a></p>
</body></html>
""")


def _html(scores: dict, repo: str) -> str:
    e, d = html.escape, scores["date"]
    body = ""
    for name, row in zip(scores["servers"], _rows(scores)):
        link = f"{repo}/tree/main/results/raw/{d}/{name}"
        cells = [f'<td><a href="{e(link)}">{e(row[0])}</a></td>'] + [f"<td>{e(c)}</td>" for c in row[1:]]
        body += "<tr>" + "".join(cells) + "</tr>\n"
    return PAGE.substitute(meta=e(_meta(scores)), definitions=e(DEFINITIONS), body=body,
                           head="".join(f"<th>{e(h)}</th>" for h in HEADER), repo=e(repo),
                           cases=e(f"{repo}/blob/main/results/{d}/cases.json"))


def report(date: str) -> None:
    scores = json.loads((RESULTS / date / "scores.json").read_text(encoding="utf-8"))
    repo = load_config()[0].get("repo_url", "")
    (ROOT / "RESULTS.md").write_text(_markdown(scores), encoding="utf-8")
    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(_html(scores, repo), encoding="utf-8")
    print("wrote RESULTS.md and docs/index.html")