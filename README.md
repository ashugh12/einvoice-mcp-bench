# einvoice-mcp-bench

**Can AI agents trust the e-invoice MCP tools they call?** This benchmark sends 190 German
e-invoices (XRechnung 3.0, UBL), 180 of them with one deliberately planted error, to local
open-source MCP validation servers, and compares every answer with Germany's official
reference validator (KoSIT). Every raw server response is published.

**Leaderboard: <https://ashugh12.github.io/einvoice-mcp-bench/>** · [Full results](RESULTS.md) ·
[Method](#method) · [Limitations](#limitations)

> Preliminary results, run 2026-12-04. Server authors are being sent their results;
> corrections and fixes will be linked here.

<img width="1498" height="754" alt="Leaderboard screenshot" src="https://github.com/user-attachments/assets/f72cef20-c1a5-464e-ac6b-4fc567a53711" />

## Key findings

- **Only one setup catches most errors:** mcp-einvoicing-de *with* its optional `[xslt2]` extra
  caught **87%** (141/162) of the planted errors in invoices it accepted, including every
  arithmetic and code-list error.
- **False positives are common.** One server rejects **8 of 10** invoices the official
  validator accepts; another rejects **5 of 10**. An agent using them would tell users that
  correct invoices are broken.
- **A default install that checks nothing.** Without the `[xslt2]` extra, mcp-einvoicing-de
  cannot run the XRechnung rules but still answers `is_valid: false` for every invoice. This
  benchmark scores those replies as *undecided*, not as detections.
- **Malformed input slips through.** A date written `2016/04/04` passed every server that
  accepted the original invoice, and two of the servers called an invoice with its closing XML
  tag cut off *valid*.

## Why this matters

AI agents don't validate invoices themselves: they call a tool over MCP and act on its answer.
If the tool is wrong, a perfectly reasoning agent still does the wrong thing, and nothing in the
transcript looks wrong. Tool reliability caps agent reliability, so it should be measured.

## Results

| Server (version) | Check type | Seeds accepted | Detection | Missing field | Arithmetic | Code list | Structure | Flagged (any reason) | False positives | Rule named | Explained | Errors /100 | Median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e-rechnung-inbox (0.1.2) | structural | 5/10 | 11% (10/89) | 5/39 | 5/20 | 0/20 | 0/10 | 101/180 | 5/10 | 0/101 | 101/101 | 0.0 | 8.4 |
| einvoice-mcp-makririch (0.1.5) | hand-coded rules | 2/10 | 28% (10/36) | 10/16 | 0/8 | 0/8 | 0/4 | 148/180 | 8/10 | 0/148 | 144/148 | 0.0 | 1.1 |
| mcp-einvoicing-de (0.11.5) | schematron (default install, no XSLT 2.0) | 0/10 | - | - | - | - | - | 0/180 | 0/10 | - | - | 0.0 | 9.9 |
| mcp-einvoicing-de-xslt2 (0.11.5) | schematron (Saxon-HE, KoSIT ruleset 2.6.0) | 9/10 | 87% (141/162) | 59/71 | 36/36 | 37/37 | 9/18 | 159/180 | 1/10 | 128/159 | 159/159 | 0.0 | 989.5 |
| einvoice-mcp-mavengence (0.1.0) | KoSIT validator (wrapped), per its listing | not run |  |  |  |  |  |  |  |  |  |  |  |

**Detection** counts only broken copies of invoices the server itself accepted, so a server
cannot score by rejecting everything; **Flagged (any reason)** is the raw count. All column
definitions are in [RESULTS.md](RESULTS.md). Each server name on the
[leaderboard](https://ashugh12.github.io/einvoice-mcp-bench/) links to its raw responses.

## Use it

- **Pick a server:** read the [leaderboard](https://ashugh12.github.io/einvoice-mcp-bench/).
- **Verify a number:** every raw MCP response is in [`results/raw/`](results/raw/), and the
  expected result for every invoice is in [`corpus/manifest.json`](corpus/manifest.json).
- **Test your own server:** no Java needed, because the invoices and their ground truth are
  committed. Write a one-entry YAML (copy any entry in `servers.yaml`), then:

      uv sync
      uv run einvoice-bench --config my-server.yaml check --server <name> --file corpus/broken/<file>.xml
      uv run einvoice-bench --config my-server.yaml all

- **Get listed:** open a pull request adding your server to `servers.yaml`.

## Reproduce

Requires Python 3.11+, [uv](https://docs.astral.sh/uv/), Node 18+ (for the npm servers).

    git clone https://github.com/ashugh12/einvoice-mcp-bench && cd einvoice-mcp-bench
    uv sync --extra dev
    uv run einvoice-bench all            # run every server, score, rebuild RESULTS.md and the page
    uv run einvoice-bench all --skip-run # rescore and rebuild from the saved raw responses
    uv run pytest -q

Rebuilding the corpus itself (`uv run einvoice-bench corpus`) also needs Java 11+, the
[KoSIT validator](https://github.com/itplr-kosit/validator) 1.6.3 in `tools/kosit/validator/`,
its [XRechnung configuration](https://github.com/itplr-kosit/validator-configuration-xrechnung)
(3.0.2, release 2026-08-31) in `tools/kosit/xrechnung/`, and the
[XRechnung test suite](https://github.com/itplr-kosit/xrechnung-testsuite) cloned into `vendor/`.

## How it works

1. **Seeds:** UBL invoices from the official XRechnung test suite that KoSIT accepts with zero
   errors (10 kept).
2. **Mutators:** 19 mutators in 4 groups (missing field, arithmetic, code list, structure) each
   change exactly one thing in a seed.
3. **Ground truth:** KoSIT validates every broken file; the rules it reports are the expected
   result. Mutants KoSIT still accepts are dropped (10, listed in `manifest.json`).
4. **Runner:** an MCP client starts each server over stdio, runs `initialize` and `tools/list`,
   sends every invoice with `tools/call`, and saves the raw reply before parsing it.
5. **Scorer:** a config-driven adapter turns each reply into a verdict and compares it with
   KoSIT.
6. **Report:** `RESULTS.md`, the GitHub Pages leaderboard and `docs/scores.json`.

## Method

- Ground truth: KoSIT validator 1.6.3 with XRechnung configuration 3.0.2 (2026-08-31). The
  benchmark never decides by itself whether an invoice is valid.
- One change per broken file; a change may break several rules, and all of them count.
- Only servers that validate locally are included; servers that forward invoices to a vendor
  API are listed in `servers.yaml` under `excluded`, with the reason.
- Every server version is pinned. One untimed warm-up call per server.
- A reply that reports a setup problem instead of a verdict counts as *undecided*. Undecided
  replies count as not detected. e-rechnung-inbox's `status: warning` counts as valid.
- 10 random cases were checked by hand against the raw responses.
- Dispute a score: open an issue naming the server and the case file; it is rechecked against
  KoSIT and the raw response, and corrected publicly.

## Limitations

- One format: XRechnung 3.0, UBL syntax, invoices only (no credit notes, no CII).
- 10 seeds from the official test suite; scripted mutations are not real-world invoices.
- Local stdio servers only; four configurations from three projects.
- Rule ids are found by regex, so a server that uses its own codes scores 0 on *Rule named*.
- One run on one machine: latency is comparable between servers here, not across machines.

## Licence and data

Code: [Apache-2.0](LICENSE). Seed invoices are taken from the KoSIT
[xrechnung-testsuite](https://github.com/itplr-kosit/xrechnung-testsuite), licensed Apache-2.0;
the broken invoices in `corpus/broken/` are modified versions of them.