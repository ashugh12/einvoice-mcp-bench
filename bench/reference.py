import subprocess
from pathlib import Path

from lxml import etree

from .config import KOSIT_DIR


def _jar() -> Path:
    jars = sorted((KOSIT_DIR / "validator").rglob("*standalone*.jar"))
    if not jars:
        raise SystemExit("KoSIT jar not found under tools/kosit/validator/ (Hour 0, step 1).")
    return jars[-1]


def _config_dir() -> Path:
    hits = sorted((KOSIT_DIR / "xrechnung").rglob("scenarios.xml"))
    if not hits:
        raise SystemExit("scenarios.xml not found under tools/kosit/xrechnung/ (Hour 0, step 1).")
    return hits[0].parent


def versions() -> dict:
    return {"validator": _jar().name, "configuration": _config_dir().name}


def parse_report(path: Path) -> dict:
    root = etree.parse(str(path)).getroot()
    accepted = None
    rules = set()
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        name = etree.QName(el).localname
        if name == "accept":
            accepted = True
        elif name == "reject":
            accepted = False
        elif name == "message" and el.get("level") in ("error", "fatal"):
            rules.add(el.get("code") or "UNKNOWN")
        elif name == "failed-assert" and el.get("flag", "fatal") in ("fatal", "error"):
            rules.add(el.get("id") or "UNKNOWN")
    return {"valid": accepted, "rules": sorted(rules)}


def validate_files(files: list[Path], out_dir: Path) -> dict[str, dict]:
    """Run KoSIT once over all files. Returns {file name: {valid, rules}}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = _config_dir()
    cmd = ["java", "-jar", str(_jar()), "-s", str(cfg / "scenarios.xml"),
           "-r", str(cfg), "-o", str(out_dir), *[str(f) for f in files]]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    (out_dir / "_kosit_log.txt").write_text(" ".join(cmd) + "\n\n" + proc.stdout + proc.stderr)
    results = {}
    for f in files:
        report = out_dir / f"{f.stem}-report.xml"
        if report.exists():
            results[f.name] = parse_report(report)
        else:
            results[f.name] = {"valid": None, "rules": [], "note": "no report"}
    return results