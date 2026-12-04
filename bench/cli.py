import argparse
import os
from datetime import date
from pathlib import Path


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="einvoice-bench",
                                description="Neutral benchmark for XRechnung MCP validation servers")
    p.add_argument("--config", default="servers.yaml", help="server list (default: servers.yaml)")
    sub = p.add_subparsers(dest="cmd", required=True)
    today = date.today().isoformat()

    c = sub.add_parser("corpus", help="import seeds, generate broken invoices, run KoSIT")
    c.add_argument("--testsuite", type=Path, default=Path("vendor/xrechnung-testsuite"))
    c.add_argument("--max-seeds", type=int, default=10)

    sub.add_parser("list-servers", help="show configured servers and their status")

    r = sub.add_parser("run", help="send the corpus to servers")
    r.add_argument("--servers", default="all", help="comma-separated names, or all")
    r.add_argument("--subset", choices=["quick", "full"], default="full")
    r.add_argument("--date", default=today)

    for name, text in [("score", "compare verdicts with ground truth"),
                       ("report", "write RESULTS.md and docs/index.html")]:
        sp = sub.add_parser(name, help=text)
        sp.add_argument("--date", default=today)

    k = sub.add_parser("spotcheck", help="print random cases to check the scorer by eye")
    k.add_argument("--date", default=today)
    k.add_argument("--n", type=int, default=10)

    ch = sub.add_parser("check", help="send one invoice to one server and print the verdict")
    ch.add_argument("--server", required=True)
    ch.add_argument("--file", required=True, type=Path)

    al = sub.add_parser("all", help="run + score + report in one go")
    al.add_argument("--servers", default="all", help="comma-separated names, or all")
    al.add_argument("--subset", choices=["quick", "full"], default="full")
    al.add_argument("--date", default=today)
    al.add_argument("--skip-run", action="store_true",
                    help="reuse saved raw replies: only rescore and rebuild the report")

    a = p.parse_args(argv)
    os.environ["EINVOICE_BENCH_CONFIG"] = a.config

    if a.cmd == "corpus":
        from .corpus import build_corpus, import_seeds
        import_seeds(a.testsuite, a.max_seeds)
        build_corpus()
    elif a.cmd == "list-servers":
        from .config import load_config
        for s in load_config()[1]:
            print(f"{s['name']:28} {str(s.get('version')):10} {s.get('status', '?'):20} {s.get('claims')}")
    elif a.cmd == "run":
        _run(a.servers, a.subset, a.date)
    elif a.cmd == "score":
        from .scorer import score
        score(a.date)
    elif a.cmd == "spotcheck":
        from .scorer import spotcheck
        spotcheck(a.date, a.n)
    elif a.cmd == "report":
        from .report import report
        report(a.date)
    elif a.cmd == "check":
        _check(a.server, a.file)
    elif a.cmd == "all":
        from .report import report
        from .scorer import score
        if a.skip_run:
            print("== skipping run: reusing saved raw replies")
        else:
            print(f"== 1/3 run ({a.subset})")
            _run(a.servers, a.subset, a.date)
        print("== 2/3 score")
        score(a.date)
        print("== 3/3 report")
        report(a.date)
        print("\nDone. Open docs/index.html, or push to update the leaderboard.")


def _run(servers: str, subset: str, day: str) -> None:
    from .adapters import load_adapters
    from .runner import run_all
    adapters = load_adapters(servers)
    if not adapters:
        raise SystemExit("No servers with status: ready in the config.")
    run_all(adapters, subset, day)


def _check(server: str, file: Path) -> None:
    import asyncio
    from mcp import ClientSession
    from mcp.client.stdio import stdio_client
    from .adapters import load_adapters
    found = [x for x in load_adapters("all") if x.name == server]
    if not found:
        raise SystemExit(f"No ready server named {server!r} in {os.environ['EINVOICE_BENCH_CONFIG']}")
    ad = found[0]

    async def once():
        async with stdio_client(ad.server_params()) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                res = await s.call_tool(ad.tool_name(), ad.tool_args(file.read_bytes()))
                return ad.parse(res.model_dump(mode="json"))

    v = asyncio.run(once())
    print(f"valid={v.valid}  rules={v.rules}\n{v.explanation or ''}")