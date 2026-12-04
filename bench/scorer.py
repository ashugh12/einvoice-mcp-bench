import json
import random
import statistics
from pathlib import Path

from .adapters import Adapter
from .config import MANIFEST, RESULTS, ROOT, TARGET_CLAIM, load_config

GROUPS = ["missing-field", "arithmetic", "code-list", "structure"]


def _frac(num: int, den: int) -> dict:
    return {"n": num, "of": den, "rate": round(num / den, 3) if den else None}


def compute_metrics(rows: list[dict]) -> dict:
    """One row per case: group, ok, ms, valid, rules, reference_rules, explained."""
    broken = [r for r in rows if r["group"] != "valid"]
    valid = [r for r in rows if r["group"] == "valid"]
    flagged = [r for r in broken if r["valid"] is False]
    ok = [r for r in rows if r["ok"]]
    # paired: only broken copies of seeds this server itself accepted. A server that
    # rejects the original invoice would "detect" every copy of it for the wrong reason.
    accepted = {r.get("seed") for r in valid if r["valid"] is True}
    paired = [r for r in broken if r.get("seed") in accepted]
    caught = [r for r in paired if r["valid"] is False]
    return {
        "detection": _frac(len(flagged), len(broken)),
        "seeds_accepted": _frac(len(accepted), len(valid)),
        "detection_paired": _frac(len(caught), len(paired)),
        "paired_by_group": {
            g: _frac(sum(1 for r in caught if r["group"] == g),
                     sum(1 for r in paired if r["group"] == g)) for g in GROUPS},
        "detection_by_group": {
            g: _frac(sum(1 for r in flagged if r["group"] == g),
                     sum(1 for r in broken if r["group"] == g)) for g in GROUPS},
        "false_positives": _frac(sum(1 for r in valid if r["valid"] is False), len(valid)),
        "rule_named": _frac(sum(1 for r in flagged if set(r["rules"]) & set(r["reference_rules"])),
                            len(flagged)),
        "explanation": _frac(sum(1 for r in flagged if r["explained"]), len(flagged)),
        "undecided": _frac(sum(1 for r in ok if r["valid"] is None), len(ok)),
        "errors_per_100": round(100 * (len(rows) - len(ok)) / len(rows), 1) if rows else None,
        "median_ms": round(statistics.median(r["ms"] for r in ok), 1) if ok else None,
        "calls": len(rows),
    }


def _rows_for(adapter: Adapter, cases: list[dict], raw_dir: Path) -> list[dict]:
    rows = []
    for case in cases:
        f = raw_dir / f"{Path(case['file']).stem}.json"
        if not f.exists():
            continue
        rec = json.loads(f.read_text(encoding="utf-8"))
        row = {"server": adapter.name, "file": case["file"], "seed": case["seed"], "group": case["group"],
               "mutator": case["mutator"], "reference_rules": case["reference_rules"],
               "ok": rec["ok"], "ms": rec.get("ms"), "valid": None, "rules": [],
               "explained": False, "raw_file": str(f.relative_to(ROOT))}
        if rec["ok"]:
            v = adapter.parse(rec["raw"])
            row.update(valid=v.valid, rules=v.rules, explained=v.explanation is not None)
        else:
            row["error"] = rec.get("error")
        rows.append(row)
    return rows


def score(date: str) -> dict:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    raw_root = RESULTS / "raw" / date
    if not raw_root.exists():
        raise SystemExit(f"No raw results for {date}; run `einvoice-bench run` first.")
    run_file = raw_root / "run.json"
    cases = manifest["cases"]
    out = {"date": date,
           "run": json.loads(run_file.read_text()) if run_file.exists() else {},
           "reference": manifest["reference"],
           "corpus": {"valid": sum(c["group"] == "valid" for c in cases),
                      "broken": sum(c["group"] != "valid" for c in cases),
                      "dropped": len(manifest["dropped"])},
           "servers": {}}
    all_rows = []
    defaults, servers = load_config()
    for cfg in servers:
        a = Adapter(cfg, defaults)
        raw_dir = raw_root / a.name
        entry = {"version": a.version, "layer": cfg.get("validation_layer"),
                 "setup_minutes": cfg.get("setup_minutes"), "friction": cfg.get("friction")}
        if cfg.get("status") != "ready":
            entry["status"] = "not run"
        elif TARGET_CLAIM not in a.claims:
            entry["status"] = "not claimed"
        elif (raw_dir / "_startup_error.txt").exists():
            entry["status"] = "did not start"
        elif not raw_dir.exists():
            entry["status"] = "not run"
        else:
            rows = _rows_for(a, cases, raw_dir)
            entry.update(status="scored", **compute_metrics(rows))
            all_rows += rows
        out["servers"][a.name] = entry
    day_dir = RESULTS / date
    day_dir.mkdir(parents=True, exist_ok=True)
    (day_dir / "scores.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    (day_dir / "cases.json").write_text(json.dumps(all_rows, indent=2), encoding="utf-8")
    for name, e in out["servers"].items():
        d = e.get("detection") or {}
        print(f"{name:28} {e['status']:14} detection {d.get('n', '-')}/{d.get('of', '-')}")
    return out


def spotcheck(date: str, n: int = 10, seed: int = 0) -> None:
    rows = json.loads((RESULTS / date / "cases.json").read_text(encoding="utf-8"))
    for r in random.Random(seed).sample(rows, min(n, len(rows))):
        rec = json.loads((ROOT / r["raw_file"]).read_text(encoding="utf-8"))
        raw = json.dumps(rec.get("raw") or rec.get("error"), ensure_ascii=False)[:400]
        expected = "valid" if r["group"] == "valid" else f"invalid {r['reference_rules']}"
        print(f"\n{r['server']} | {r['file']}\n  expected: {expected}\n"
              f"  parsed:   valid={r['valid']} rules={r['rules']} explained={r['explained']}\n"
              f"  raw:      {raw}")