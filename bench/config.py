from pathlib import Path

import yaml 

ROOT = Path.cwd()
CORPUS = ROOT / "corpus"
VALID_DIR = CORPUS / "valid"
BROKEN_DIR = CORPUS / "broken"
REFERENCE_DIR = CORPUS / "_reference"
MANIFEST = CORPUS / "manifest.json"
RESULTS = ROOT / "results"
DOCS = ROOT / "docs"
KOSIT_DIR = ROOT / "tools" / "kosit"
TARGET_CLAIM = "xrechnung-3.0-ubl"


def load_config(path: str = "servers.yaml") -> tuple[dict, list[dict]]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return data.get("defaults", {}), data.get("servers", [])