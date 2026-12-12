"""Check every offline expression against its LaTeX source, including the wheel data."""

import json
from xml.etree import ElementTree as ET

from etf_lab.content import formulas, teaching
from etf_lab.reports import theme


def test_mathml_is_complete_and_preserves_tex():
    compiled = json.loads(formulas.OUTPUT.read_text(encoding="utf8"))
    assert set(compiled) == {
        tex for _, _, *lines in formulas.FORMULAS.values() for tex in lines
    }
    for tex, markup in compiled.items():
        tree = ET.fromstring(markup)
        assert tree.tag == "math" and tree.get("display") == "block"
        assert (
            tree.findtext("semantics/annotation[@encoding='application/x-tex']") == tex
        )
        assert not any(
            el.tag in {"merror", "script", "annotation-xml"} for el in tree.iter()
        )
        assert not any("href" in el.attrib for el in tree.iter())


def test_all_cards_embed_equations():
    for key in teaching.CARDS:
        html = theme.card_html(key)
        assert formulas.block(key) in html
        assert html.count("<math ") == len(formulas.FORMULAS[key]) - 2
    assert "<mfrac>" in formulas.block("greeks")
    assert "<msqrt>" in formulas.block("volatility")
    assert "<msup>" in formulas.block("annualized_return")
