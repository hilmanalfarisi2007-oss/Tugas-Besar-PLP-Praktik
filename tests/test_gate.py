from pathlib import Path

from src.plgate.config import Config, RuleConfig
from src.plgate.gate import analyze_changes
from src.plgate.git_utils import FileChange

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def _config(enabled: bool = True, severity: str = "error") -> Config:
    return Config(
        language="python",
        rules={"RECURSION_INTRODUCED": RuleConfig(enabled=enabled, severity=severity)},
        exit_codes={"pass": 0, "fail": 1, "error": 2},
        samples_dir="samples",
        queries_dir="queries",
    )


def _read_sample(category: str, name: str) -> bytes:
    return (SAMPLES / category / name).read_bytes()


def test_analyze_changes_pass_sample_has_no_findings() -> None:
    change = FileChange(
        path="pass_sample.py",
        status="M",
        base_source=_read_sample("pass", "base.py"),
        head_source=_read_sample("pass", "head.py"),
    )

    findings, errors = analyze_changes([change], _config())

    assert findings == []
    assert errors == []


def test_analyze_changes_fail_sample_reports_recursion_introduced() -> None:
    change = FileChange(
        path="fail_sample.py",
        status="M",
        base_source=_read_sample("fail", "base.py"),
        head_source=_read_sample("fail", "head.py"),
    )

    findings, errors = analyze_changes([change], _config())

    assert errors == []
    assert len(findings) == 1
    assert findings[0].rule == "RECURSION_INTRODUCED"
    assert findings[0].severity == "error"
    assert findings[0].file == "fail_sample.py"


def test_analyze_changes_error_sample_reports_syntax_error_and_continues() -> None:
    bad_change = FileChange(
        path="broken.py",
        status="M",
        base_source=_read_sample("error", "base.py"),
        head_source=_read_sample("error", "head.py"),
    )
    good_fail_change = FileChange(
        path="other.py",
        status="M",
        base_source=_read_sample("fail", "base.py"),
        head_source=_read_sample("fail", "head.py"),
    )

    findings, errors = analyze_changes([bad_change], _config())
    assert findings == []
    assert errors == ["broken.py: syntax error at head"]

    findings_all, errors_all = analyze_changes([bad_change, good_fail_change], _config())
    assert errors_all == ["broken.py: syntax error at head"]
    assert len(findings_all) == 1
    assert findings_all[0].file == "other.py"


def test_analyze_changes_skips_deleted_file() -> None:
    deleted = FileChange(
        path="removed.py",
        status="D",
        base_source=_read_sample("fail", "head.py"),
        head_source=None,
    )

    findings, errors = analyze_changes([deleted], _config())

    assert findings == []
    assert errors == []


def test_analyze_changes_new_recursive_file_reports_finding() -> None:
    added = FileChange(
        path="new_rec.py",
        status="A",
        base_source=None,
        head_source=_read_sample("fail", "head.py"),
    )

    findings, errors = analyze_changes([added], _config())

    assert errors == []
    assert len(findings) == 1
    assert findings[0].rule == "RECURSION_INTRODUCED"
    assert findings[0].file == "new_rec.py"


def test_analyze_changes_rule_disabled_returns_no_findings() -> None:
    change = FileChange(
        path="fail_sample.py",
        status="M",
        base_source=_read_sample("fail", "base.py"),
        head_source=_read_sample("fail", "head.py"),
    )

    findings, errors = analyze_changes([change], _config(enabled=False))

    assert findings == []
    assert errors == []


def test_analyze_changes_applies_warning_severity() -> None:
    change = FileChange(
        path="fail_sample.py",
        status="M",
        base_source=_read_sample("fail", "base.py"),
        head_source=_read_sample("fail", "head.py"),
    )

    findings, errors = analyze_changes([change], _config(enabled=True, severity="warning"))

    assert errors == []
    assert len(findings) == 1
    assert findings[0].severity == "warning"


def test_analyze_changes_sorts_findings_by_file_and_line() -> None:
    changes = [
        FileChange(
            path="z_file.py",
            status="M",
            base_source=_read_sample("fail", "base.py"),
            head_source=_read_sample("fail", "head.py"),
        ),
        FileChange(
            path="a_file.py",
            status="M",
            base_source=_read_sample("fail", "base.py"),
            head_source=_read_sample("fail", "head.py"),
        ),
    ]

    findings, errors = analyze_changes(changes, _config())

    assert errors == []
    assert [finding.file for finding in findings] == ["a_file.py", "z_file.py"]
