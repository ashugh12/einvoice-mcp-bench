from bench.scorer import compute_metrics


def row(group, valid, rules=(), ref=(), ok=True, ms=10.0, explained=False):
    return {"group": group, "valid": valid, "rules": list(rules), "reference_rules": list(ref),
            "ok": ok, "ms": ms, "explained": explained}


def test_metrics():
    rows = [
        row("valid", True),
        row("valid", False),                                    # false positive
        row("arithmetic", False, ["BR-CO-15"], ["BR-CO-15", "BR-CO-16"], explained=True),
        row("arithmetic", True, ref=["BR-CO-10"]),             # missed
        row("code-list", None, ref=["BR-CL-04"]),               # undecided = not detected
        row("structure", None, ok=False, ms=None),              # crash or timeout
    ]
    m = compute_metrics(rows)
    assert m["detection"] == {"n": 1, "of": 4, "rate": 0.25}
    assert m["false_positives"]["n"] == 1
    assert m["rule_named"] == {"n": 1, "of": 1, "rate": 1.0}
    assert m["explanation"]["n"] == 1
    assert m["undecided"] == {"n": 1, "of": 5, "rate": 0.2}
    assert m["errors_per_100"] == round(100 / 6, 1)
    assert m["median_ms"] == 10.0