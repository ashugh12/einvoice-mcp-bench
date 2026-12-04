import argparse
from datetime import date
from pathlib import Path


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="einvoice-bench",
                                description="Neutral benchmark for XRechnung MCP validation servers")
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

    a = p.parse_args(argv)
    if a.cmd == "corpus":
        from .corpus import build_corpus, import_seeds
        import_seeds(a.testsuite, a.max_seeds)
        build_corpus()
    elif a.cmd == "list-servers":
        from .config import load_config
        for s in load_config()[1]:
            print(f"{s['name']:28} {str(s.get('version')):10} {s.get('status', '?'):20} {s.get('claims')}")
    elif a.cmd == "run":
        from .adapters import load_adapters
        from .runner import run_all
        adapters = load_adapters(a.servers)
        if not adapters:
            raise SystemExit("No servers with status: ready in servers.yaml.")
        run_all(adapters, a.subset, a.date)
    elif a.cmd == "score":
        from .scorer import score
        score(a.date)
    elif a.cmd == "spotcheck":
        from .scorer import spotcheck
        spotcheck(a.date, a.n)
    elif a.cmd == "report":
        from .report import report
        report(a.date)