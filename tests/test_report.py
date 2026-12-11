import json

from src.plgate.model import Finding
from src.plgate.report import (
    ERROR,
    FAIL,
    PASS,
    GateReport,
    combine_status,
    render_json,
    render_text,
)


def _finding(severity: str = "error") -> Finding:
    return Finding(
        rule="RECURSION_INTRODUCED",
        severity=severity,
        file="src/app.py",
        line=12,
        message="Direct recursion introduced in fact",
        before="not recursive",
        after="calls itself at line 12",
    )


def test_combine_status_errors_returns_error() -> None:
    assert combine_status([], ["a.py: syntax error at head"]) == ERROR
    assert combine_status([_finding("error")], ["boom"]) == ERROR


def test_combine_status_error_finding_returns_fail() -> None:
    assert combine_status([_finding("error")], []) == FAIL


def test_combine_status_warning_finding_does_not_fail() -> None:
    assert combine_status([_finding("warning")], []) == PASS


def test_combine_status_clean_returns_pass() -> None:
    assert combine_status([], []) == PASS


def test_render_json_has_complete_keys() -> None:
    finding = _finding("error")
    report = GateReport(
        status=FAIL,
        base="abc123",
        head="def456",
        findings=[finding],
        errors=[],
    )

    data = json.loads(render_json(report))

    assert set(data.keys()) == {"status", "base", "head", "findings", "errors"}
    assert data["status"] == FAIL
    assert data["base"] == "abc123"
    assert data["head"] == "def456"
    assert data["findings"] == [
        {
            "rule": "RECURSION_INTRODUCED",
            "severity": "error",
            "file": "src/app.py",
            "line": 12,
            "message": "Direct recursion introduced in fact",
            "before": "not recursive",
            "after": "calls itself at line 12",
        }
    ]
    assert data["errors"] == []


def test_render_text_contains_status_range_finding_and_errors() -> None:
    report = GateReport(
        status=ERROR,
        base="v1",
        head="v2",
        findings=[_finding("warning")],
        errors=["broken.py: syntax error at head"],
    )

    text = render_text(report)
    lines = text.splitlines()

    assert lines[0] == "plgate: ERROR"
    assert lines[1] == "v1..v2"
    assert (
        "src/app.py:12 [RECURSION_INTRODUCED/warning] "
        "Direct recursion introduced in fact (not recursive -> calls itself at line 12)"
    ) in text
    assert "broken.py: syntax error at head" in text
