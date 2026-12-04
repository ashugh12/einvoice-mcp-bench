import base64
import json
import os
import re
from dataclasses import dataclass

from mcp import StdioServerParameters

# BR-02, BR-DE-15, BR-CO-10, BR-CL-04, BR-DEX-01, UBL-SR-48, PEPPOL-EN16931-R020 ...
RULE_RE = re.compile(
    r"\b(?:BR(?:-[A-Z]{1,3})?-\d+[a-z]?|UBL-(?:SR|CR|DT)-\d+|CII-(?:SR|DT)-\d+"
    r"|PEPPOL-EN16931-[A-Z]\d+)\b")


@dataclass
class Verdict:
    valid: bool | None        # None = no decision (error or unknown reply shape)
    rules: list[str]          # rule ids the server mentioned
    explanation: str | None   # first human-readable sentence, if any
    raw: dict                 # untouched server response


def _get(obj, path: str):
    for part in path.split("."):
        if not isinstance(obj, dict) or part not in obj:
            return None
        obj = obj[part]
    return obj


def _payload(raw: dict):
    """structuredContent if present, else JSON parsed from the text blocks, else the text."""
    structured = raw.get("structuredContent") or raw.get("structured_content")
    if isinstance(structured, dict):
        return structured
    text = "\n".join(c.get("text", "") for c in raw.get("content", []) if c.get("type") == "text")
    try:
        return json.loads(text)
    except ValueError:
        return text


def _prose(obj) -> str | None:
    """First string of five or more words anywhere in the reply."""
    if isinstance(obj, str):
        return obj if len(obj.split()) >= 5 else None
    items = obj.values() if isinstance(obj, dict) else obj if isinstance(obj, list) else []
    for item in items:
        found = _prose(item)
        if found:
            return found
    return None


class Adapter:
    def __init__(self, cfg: dict, defaults: dict):
        self.cfg = cfg
        self.name = cfg["name"]
        self.version = str(cfg.get("version", ""))
        self.claims = set(cfg.get("claims") or [])
        self.timeout = float(cfg.get("timeout_s", defaults.get("timeout_s", 30)))

    def args(self) -> list[str]:
        return [a.replace("{version}", self.version) for a in self.cfg.get("args", [])]

    def server_params(self) -> StdioServerParameters:
        env = self.cfg.get("env") or None
        if env:   # keep PATH etc.; an env dict replaces the whole environment
            env = {**os.environ, **{k: str(v) for k, v in env.items()}}
        return StdioServerParameters(command=self.cfg["command"], args=self.args(), env=env)

    def tool_name(self) -> str:
        return self.cfg["tool"]

    def tool_args(self, xml: bytes) -> dict:
        spec = self.cfg["input"]
        if spec.get("encoding") == "base64":
            value = base64.b64encode(xml).decode("ascii")
        else:
            value = xml.decode("utf-8", errors="replace")
        return {spec["key"]: value, **(spec.get("extra") or {})}

    def parse(self, raw: dict) -> Verdict:
        payload = _payload(raw)
        text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
        rules = sorted(set(RULE_RE.findall(text)))
        spec = self.cfg.get("verdict") or {}
        value = _get(payload, spec.get("field", "")) if isinstance(payload, dict) else None
        valid = None
        if isinstance(value, bool):
            valid = value
        elif isinstance(value, str):
            if value in spec.get("invalid_values", []):
                valid = False
            elif value in spec.get("valid_values", []):
                valid = True
        # a reply that names a setup problem (e.g. a missing XSLT 2.0 engine) is not a verdict
        if any(marker in text for marker in spec.get("undecided_if", [])):
            valid = None
        if raw.get("isError") or raw.get("is_error"):
            valid = None
        return Verdict(valid, rules, _prose(payload), raw)


def load_adapters(names: str = "all") -> list[Adapter]:
    from .config import load_config
    defaults, servers = load_config()
    wanted = None if names == "all" else set(names.split(","))
    return [Adapter(s, defaults) for s in servers
            if s.get("status") == "ready" and (wanted is None or s["name"] in wanted)]