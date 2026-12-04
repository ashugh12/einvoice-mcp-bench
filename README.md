# einvoice-mcp-bench
<img width="1498" height="754" alt="image" src="https://github.com/user-attachments/assets/f72cef20-c1a5-464e-ac6b-4fc567a53711" />


> Preliminary results (<date>). Server authors were sent their results on <date>; fixes will be linked here.

Which e-invoice MCP servers actually catch invoice errors? This benchmark sends <N> deliberately
broken XRechnung 3.0 invoices to <N> local MCP servers and publishes every response.

<paste the table from RESULTS.md>

Full results: [RESULTS.md](RESULTS.md) · Scoreboard: <Pages URL> · [Method](#method) · [Limitations](#limitations)

## Reproduce

    git clone https://github.com/<you>/einvoice-mcp-bench && cd einvoice-mcp-bench
    python -m venv .venv && source .venv/bin/activate && pip install -e .
    # tools: Java 11+, Node 18+, uv; KoSIT validator + XRechnung config in tools/kosit/ (see below)
    einvoice-bench corpus && einvoice-bench run --subset quick && einvoice-bench score && einvoice-bench report

## Method

- Ground truth: KoSIT validator <version> with XRechnung configuration <version>; a broken file's
  expected rules are exactly what KoSIT reports. Mutants KoSIT accepts are dropped (listed in manifest.json).
- One change per broken file; 19 mutators in 4 groups (missing field, arithmetic, code list, structure).
- Metrics: <definitions>. Undecided replies count as not detected; status "warning" counts as valid.
- Servers are scored only on formats they claim. One untimed warm-up call per server.
- 10 random cases were checked by hand against the raw responses: <result>.
- Dispute a score: open an issue naming the case file; it is rechecked against KoSIT and corrected publicly.

## Limitations

- One format: XRechnung 3.0, UBL syntax, invoices only (no credit notes, no CII).
- Seeds come from the KoSIT test suite; scripted mutations are not real-world invoices.
- Local stdio servers only; hosted servers are listed in servers.yaml with the reason.
- Rule ids are extracted by regex; ids in unusual formats may be missed.
- One run on one machine: latency is comparable between servers here, not across machines.

## Add a server

Add an entry to servers.yaml, check it in the MCP Inspector, set status: ready, run.

## Licence and data

Code: Apache-2.0. Seed invoices: KoSIT xrechnung-testsuite, <its licence>.
