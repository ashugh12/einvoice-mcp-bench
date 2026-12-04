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