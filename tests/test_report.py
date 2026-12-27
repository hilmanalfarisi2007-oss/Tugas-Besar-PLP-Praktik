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
from src.plgate.upstream import UpstreamResult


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


def _upstream(status: str, message: str = "") -> UpstreamResult:
    failures = 1 if status == FAIL else 0
    tests = 0 if status == ERROR else 4
    return UpstreamResult(
        status=status,
        tests=tests,
        failures=failures,
        errors=0,
        skipped=0,
        message=message,
    )


def test_combine_status_errors_returns_error() -> None:
    assert combine_status([], ["a.py: syntax error at head"]) == ERROR
    assert combine_status([_finding("error")], ["boom"], _upstream(PASS)) == ERROR
    assert combine_status([], ["boom"], _upstream(FAIL)) == ERROR


def test_combine_status_upstream_error_returns_error() -> None:
    assert combine_status([], [], _upstream(ERROR, "xml rusak")) == ERROR
    assert combine_status([_finding("error")], [], _upstream(ERROR, "xml rusak")) == ERROR


def test_combine_status_upstream_fail_returns_fail() -> None:
    assert combine_status([], [], _upstream(FAIL, "tests.test_a::test_x")) == FAIL
    assert combine_status([_finding("warning")], [], _upstream(FAIL, "tests.test_a::test_x")) == FAIL


def test_combine_status_error_finding_returns_fail() -> None:
    assert combine_status([_finding("error")], []) == FAIL
    assert combine_status([_finding("error")], [], _upstream(PASS)) == FAIL


def test_combine_status_warning_finding_does_not_fail() -> None:
    assert combine_status([_finding("warning")], []) == PASS
    assert combine_status([_finding("warning")], [], _upstream(PASS)) == PASS


def test_combine_status_clean_returns_pass() -> None:
    assert combine_status([], []) == PASS
    assert combine_status([], [], None) == PASS
    assert combine_status([], [], _upstream(PASS)) == PASS


def test_render_json_has_complete_keys_without_upstream() -> None:
    finding = _finding("error")
    report = GateReport(
        status=FAIL,
        base="abc123",
        head="def456",
        findings=[finding],
        errors=[],
    )

    data = json.loads(render_json(report))

    assert set(data.keys()) == {"verdict", "base", "head", "upstream", "findings", "errors"}
    assert data["verdict"] == FAIL
    assert data["base"] == "abc123"
    assert data["head"] == "def456"
    assert data["upstream"] is None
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


def test_render_json_includes_upstream_dict() -> None:
    upstream = _upstream(PASS)
    report = GateReport(
        status=PASS,
        base="abc123",
        head="def456",
        findings=[],
        errors=[],
        upstream=upstream,
    )

    data = json.loads(render_json(report))

    assert data["upstream"] == {
        "status": "PASS",
        "tests": 4,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
        "message": "",
    }


def test_render_json_uses_verdict_not_status_at_top_level() -> None:
    for verdict in (PASS, FAIL, ERROR):
        report = GateReport(
            status=verdict,
            base="a",
            head="b",
            findings=[],
            errors=[],
            upstream=_upstream(FAIL, "x"),
        )

        data = json.loads(render_json(report))

        assert data["verdict"] == verdict
        assert "status" not in data
        assert data["upstream"]["status"] == FAIL


def test_render_text_contains_status_range_upstream_finding_and_errors() -> None:
    report = GateReport(
        status=ERROR,
        base="v1",
        head="v2",
        findings=[_finding("warning")],
        errors=["broken.py: syntax error at head"],
        upstream=_upstream(FAIL, "tests.test_a::test_x"),
    )

    text = render_text(report)
    lines = text.splitlines()

    assert lines[0] == "plgate: ERROR"
    assert lines[1] == "v1..v2"
    assert (
        "upstream (pytest): FAIL - tests=4 failures=1 errors=0 skipped=0 "
        "(tests.test_a::test_x)"
    ) in text
    assert (
        "src/app.py:12 [RECURSION_INTRODUCED/warning] "
        "Direct recursion introduced in fact (not recursive -> calls itself at line 12)"
    ) in text
    assert "broken.py: syntax error at head" in text
