from pathlib import Path

from src.plgate.parser import parse_source, has_syntax_error
from src.plgate.extractor import build_model
from src.plgate.rules import check_recursion_introduced

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def _read(category: str, name: str) -> bytes:
    return (SAMPLES / category / name).read_bytes()


# ADAPTER: sesuaikan HANYA bagian ini dengan signature asli di src/plgate/
def _model(source: bytes, path: str):
    return build_model(path, source)


def _findings(category: str):
    base = _model(_read(category, "base.py"), "sample.py")
    head = _model(_read(category, "head.py"), "sample.py")
    return check_recursion_introduced(base, head)


def test_sample_pass_has_no_finding():
    assert _findings("pass") == []


def test_sample_fail_has_one_recursion_finding():
    findings = _findings("fail")
    assert len(findings) == 1
    assert findings[0].rule == "RECURSION_INTRODUCED"


def test_sample_error_head_has_syntax_error():
    tree = parse_source(_read("error", "head.py"))
    assert has_syntax_error(tree)