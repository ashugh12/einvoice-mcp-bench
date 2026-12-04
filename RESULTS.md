# Results

> Preliminary. Server authors have been sent their results.

Run 2026-12-04, commit d7dd04a. 10 valid and 180 broken XRechnung 3.0 UBL invoices (10 mutants dropped because KoSIT accepted them). Ground truth: KoSIT validator-1.6.3-standalone.jar with xrechnung-3.0.2-validator-configuration-2026-08-31.

Command: `einvoice-bench all`

| Server (version) | Check type | Seeds accepted | Detection | Missing field | Arithmetic | Code list | Structure | Flagged (any reason) | False positives | Rule named | Explained | Errors /100 | Median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e-rechnung-inbox (0.1.2) | structural | 5/10 | 11% (10/89) | 5/39 | 5/20 | 0/20 | 0/10 | 101/180 | 5/10 | 0/101 | 101/101 | 0.0 | 8.4 |
| einvoice-mcp-makririch (0.1.5) | hand-coded rules | 2/10 | 28% (10/36) | 10/16 | 0/8 | 0/8 | 0/4 | 148/180 | 8/10 | 0/148 | 144/148 | 0.0 | 1.1 |
| mcp-einvoicing-de (0.11.5) | schematron (default install, no XSLT 2.0) | 0/10 | - | - | - | - | - | 0/180 | 0/10 | - | - | 0.0 | 9.9 |
| mcp-einvoicing-de-xslt2 (0.11.5) | schematron (Saxon-HE, KoSIT ruleset 2.6.0) | 9/10 | 87% (141/162) | 59/71 | 36/36 | 37/37 | 9/18 | 159/180 | 1/10 | 128/159 | 159/159 | 0.0 | 989.5 |
| einvoice-mcp-mavengence (0.1.0) | KoSIT validator (wrapped), per its listing | not run |  |  |  |  |  |  |  |  |  |  |  |

Seeds accepted: valid invoices the server accepted. Detection: broken copies of those accepted seeds that the server flagged invalid; copies of seeds it already rejected are excluded, since flagging them says nothing about the change. Flagged (any reason): all broken invoices flagged invalid. False positives: valid invoices flagged invalid. Rule named: flagged cases where the server named a rule KoSIT also reported. Explained: flagged cases with a sentence of five or more words. Undecided replies count as not detected.

Raw responses: [results/raw/2026-12-04/](results/raw/2026-12-04/) · Per-case verdicts: [results/2026-12-04/cases.json](results/2026-12-04/cases.json)

## Setup notes

- **mcp-einvoicing-de**: Default install has no XSLT 2.0 engine; answers is_valid=false for every invoice without running the XRechnung rules. Needs the [xslt2] extra.
- **einvoice-mcp-mavengence**: Install command not documented; skipped for v0.1.
