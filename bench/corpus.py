import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from lxml import etree

from . import reference
from .config import BROKEN_DIR, CORPUS, MANIFEST, REFERENCE_DIR, VALID_DIR


def _root_name(path: Path) -> str | None:
    try:
        return etree.QName(etree.parse(str(path)).getroot()).localname
    except etree.XMLSyntaxError:
        return None


def import_seeds(testsuite: Path, max_seeds: int) -> list[Path]:
    candidates = [p for p in sorted(testsuite.rglob("*.xml"))
                  if "ubl" in p.name.lower() and _root_name(p) == "Invoice"]
    if not candidates:
        raise SystemExit(f"No UBL Invoice files found under {testsuite}")
    shutil.rmtree(VALID_DIR, ignore_errors=True)
    VALID_DIR.mkdir(parents=True)
    copied = []
    for p in candidates:
        dst = VALID_DIR / p.name
        if dst.exists():          # same file name in two test-suite folders
            continue
        shutil.copy(p, dst)
        copied.append(dst)
    verdicts = reference.validate_files(copied, REFERENCE_DIR / "seeds")
    kept = [f for f in copied if verdicts[f.name]["valid"] is True][:max_seeds]
    for f in copied:
        if f not in kept:
            f.unlink()
    print(f"seeds: {len(candidates)} UBL invoices found, {len(kept)} kept "
          f"(KoSIT-accepted, max {max_seeds})")
    return kept


def _well_formed(data: bytes) -> bool:
    try:
        etree.fromstring(data)
        return True
    except etree.XMLSyntaxError:
        return False


def build_corpus() -> dict:
    from .mutators import MUTATORS

    seeds = sorted(VALID_DIR.glob("*.xml"))
    shutil.rmtree(BROKEN_DIR, ignore_errors=True)
    BROKEN_DIR.mkdir(parents=True)
    pending = []
    for seed in seeds:
        xml = seed.read_bytes()
        for m in MUTATORS:
            out = m.apply(xml)
            if out is None or out == xml:      # path not in this invoice
                continue
            path = BROKEN_DIR / f"{seed.stem}__{m.name}.xml"
            path.write_bytes(out)
            pending.append((path, seed, m))

    verdicts = reference.validate_files([p for p, _, _ in pending], REFERENCE_DIR / "broken")
    cases = [{"file": f"valid/{s.name}", "seed": s.name, "group": "valid", "mutator": None,
              "intended_rule": None, "reference_valid": True, "reference_rules": []}
             for s in seeds]
    dropped = []
    for path, seed, m in pending:
        v = verdicts[path.name]
        if v["valid"] is None and not _well_formed(path.read_bytes()):
            v = {"valid": False, "rules": ["WELLFORMEDNESS"]}
        entry = {"file": f"broken/{path.name}", "seed": seed.name, "group": m.group,
                 "mutator": m.name, "intended_rule": m.intended_rule,
                 "reference_valid": v["valid"], "reference_rules": v["rules"]}
        if v["valid"] is False:
            cases.append(entry)
        else:
            entry["drop_reason"] = "KoSIT accepted it" if v["valid"] else "no KoSIT verdict"
            dropped.append(entry)
            path.unlink()

    manifest = {"created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "reference": reference.versions(), "cases": cases, "dropped": dropped}
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    _summary(cases, dropped)
    return manifest


def _summary(cases: list[dict], dropped: list[dict]) -> None:
    from collections import Counter
    kept = Counter(c["mutator"] for c in cases if c["mutator"])
    lost = Counter(d["mutator"] for d in dropped)
    seen = Counter(c["mutator"] for c in cases
                   if c["mutator"] and c["intended_rule"] in c["reference_rules"])
    print(f"{'mutator':26} kept dropped intended-rule-seen")
    for name in sorted(set(kept) | set(lost)):
        print(f"{name:26} {kept[name]:4} {lost[name]:7} {seen[name]:6}/{kept[name]}")