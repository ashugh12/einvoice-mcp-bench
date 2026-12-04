from pathlib import Path

import pytest
from lxml import etree

from bench.mutators import MUTATORS

SEEDS = sorted(Path("corpus/valid").glob("*.xml"))


@pytest.mark.skipif(not SEEDS, reason="run `einvoice-bench corpus` first")
@pytest.mark.parametrize("m", MUTATORS, ids=lambda m: m.name)
def test_mutator_changes_seed(m):
    xml = SEEDS[0].read_bytes()
    out = m.apply(xml)
    if out is None:
        pytest.skip("path not present in this seed")
    assert out != xml
    if m.name != "unclosed_tag":
        etree.fromstring(out)   # still well-formed XML