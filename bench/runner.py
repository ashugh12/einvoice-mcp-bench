import asyncio
import json
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import stdio_client

from .config import CORPUS, MANIFEST, RESULTS


def load_cases(subset: str = "full") -> list[dict]:
    cases = json.loads(MANIFEST.read_text(encoding="utf-8"))["cases"]
    if subset == "quick":
        seeds = sorted({c["seed"] for c in cases})[:2]
        cases = [c for c in cases if c["seed"] in seeds]
    return cases


async def _call(session, adapter, xml: bytes, timeout: float):
    return await asyncio.wait_for(
        session.call_tool(adapter.tool_name(), adapter.tool_args(xml)), timeout)


async def run_server(adapter, cases: list[dict], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    async with stdio_client(adapter.server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await asyncio.wait_for(session.initialize(), 120)
            tools = [t.name for t in (await session.list_tools()).tools]
            if adapter.tool_name() not in tools:
                raise RuntimeError(f"tool {adapter.tool_name()!r} not offered; server has {tools}")
            try:   # warm-up call: not timed, not saved (cold starts would skew latency)
                await _call(session, adapter, (CORPUS / cases[0]["file"]).read_bytes(), 180)
            except Exception:
                pass
            for i, case in enumerate(cases, 1):
                xml = (CORPUS / case["file"]).read_bytes()
                for attempt in (1, 2):   # one retry
                    t0 = time.perf_counter()
                    try:
                        res = await _call(session, adapter, xml, adapter.timeout)
                        record = {"ok": True, "ms": round((time.perf_counter() - t0) * 1000, 1),
                                  "raw": res.model_dump(mode="json")}
                        break
                    except Exception as e:
                        record = {"ok": False, "error": repr(e), "attempt": attempt}
                out = out_dir / f"{Path(case['file']).stem}.json"
                out.write_text(json.dumps({"case": case["file"], **record}, indent=2,
                                          ensure_ascii=False), encoding="utf-8")
                if i % 25 == 0:
                    print(f"  [{adapter.name}] {i}/{len(cases)}")


def _git_commit() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
        return out.stdout.strip() or "uncommitted"
    except FileNotFoundError:
        return "unknown"


def run_all(adapters, subset: str, date: str) -> None:
    cases = load_cases(subset)
    raw_root = RESULTS / "raw" / date
    raw_root.mkdir(parents=True, exist_ok=True)
    meta = {"date": date, "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "command": " ".join(["einvoice-bench", *sys.argv[1:]]), "commit": _git_commit(),
            "python": platform.python_version(), "subset": subset, "cases": len(cases),
            "servers": {a.name: {"version": a.version, "command": [a.cfg["command"], *a.args()]}
                        for a in adapters}}
    for a in adapters:
        print(f"[{a.name}] {len(cases)} files ...")
        out = raw_root / a.name
        shutil.rmtree(out, ignore_errors=True)   # a rerun starts clean
        try:
            asyncio.run(run_server(a, cases, out))
        except Exception as e:
            msg = (f"[{a.name}] could not run: {e!r}\n"
                   f"  command: {' '.join([a.cfg['command'], *a.args()])}\n"
                   f"  hint: start the same command in the MCP Inspector to see its error output")
            print(msg)
            out.mkdir(parents=True, exist_ok=True)
            (out / "_startup_error.txt").write_text(msg)
            meta["servers"][a.name]["startup_error"] = repr(e)
            
    run_file = raw_root / "run.json"
    if run_file.exists():   # rerunning one server keeps the others' entries
        old = json.loads(run_file.read_text())
        meta["servers"] = {**old.get("servers", {}), **meta["servers"]}
    run_file.write_text(json.dumps(meta, indent=2))