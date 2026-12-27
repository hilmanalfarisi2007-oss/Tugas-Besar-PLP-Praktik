import json
import subprocess
from pathlib import Path

import pytest

from src.plgate.cli import main

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
DEFAULT_CONFIG = ROOT / "config.yml"


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "Tester")
    _git(tmp_path, "config", "commit.gpgsign", "false")
    return tmp_path


def _commit(repo: Path, files: dict[str, str | None]) -> str:
    """Write files (None deletes the file), commit, and return the hash."""
    for name, content in files.items():
        path = repo / name
        if content is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "c")
    return _git(repo, "rev-parse", "HEAD")


def _sample(category: str, name: str) -> str:
    return (SAMPLES / category / name).read_text(encoding="utf-8")


def test_cli_verify_pass_sample_exits_0(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("pass", "base.py")})
    head = _commit(repo, {"app.py": _sample("pass", "head.py")})

    code = main(
        [
            "verify",
            "--base",
            base,
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(DEFAULT_CONFIG),
        ]
    )
    out = capsys.readouterr().out

    assert code == 0
    assert out.splitlines()[0] == "plgate: PASS"


def test_cli_verify_fail_sample_exits_1_and_json_has_finding(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("fail", "base.py")})
    head = _commit(repo, {"app.py": _sample("fail", "head.py")})

    code = main(
        [
            "verify",
            "--base",
            base,
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(DEFAULT_CONFIG),
            "--format",
            "json",
        ]
    )
    out = capsys.readouterr().out
    data = json.loads(out)

    assert code == 1
    assert data["verdict"] == "FAIL"
    assert len(data["findings"]) == 1
    assert data["findings"][0]["rule"] == "RECURSION_INTRODUCED"
    assert data["errors"] == []


def test_cli_verify_error_sample_exits_2(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("error", "base.py")})
    head = _commit(repo, {"app.py": _sample("error", "head.py")})

    code = main(
        [
            "verify",
            "--base",
            base,
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(DEFAULT_CONFIG),
        ]
    )
    out = capsys.readouterr().out

    assert code == 2
    assert out.splitlines()[0] == "plgate: ERROR"
    assert "app.py: syntax error at head" in out


def test_cli_verify_unknown_ref_exits_2(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    head = _commit(repo, {"app.py": _sample("pass", "base.py")})

    code = main(
        [
            "verify",
            "--base",
            "no-such-ref",
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(DEFAULT_CONFIG),
        ]
    )
    out = capsys.readouterr().out

    assert code == 2
    assert out.splitlines()[0] == "plgate: ERROR"


def test_cli_verify_broken_config_exits_2(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("pass", "base.py")})
    head = _commit(repo, {"app.py": _sample("pass", "head.py")})
    bad_cfg = tmp_path / "bad.yml"
    bad_cfg.write_text("language: ruby\n", encoding="utf-8")

    code = main(
        [
            "verify",
            "--base",
            base,
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(bad_cfg),
        ]
    )
    out = capsys.readouterr().out

    assert code == 2
    assert out.splitlines()[0] == "plgate: ERROR"


def test_cli_verify_rule_disabled_exits_0(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("fail", "base.py")})
    head = _commit(repo, {"app.py": _sample("fail", "head.py")})
    cfg = tmp_path / "disabled.yml"
    cfg.write_text(
        """
language: python
rules:
  RECURSION_INTRODUCED:
    enabled: false
    severity: error
exit_codes:
  pass: 0
  fail: 1
  error: 2
""",
        encoding="utf-8",
    )

    code = main(
        [
            "verify",
            "--base",
            base,
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(cfg),
        ]
    )
    out = capsys.readouterr().out

    assert code == 0
    assert out.splitlines()[0] == "plgate: PASS"


def test_cli_verify_format_json_is_valid(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("pass", "base.py")})
    head = _commit(repo, {"app.py": _sample("pass", "head.py")})

    code = main(
        [
            "verify",
            "--base",
            base,
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(DEFAULT_CONFIG),
            "--format",
            "json",
        ]
    )
    out = capsys.readouterr().out
    data = json.loads(out)

    assert code == 0
    assert set(data.keys()) == {"verdict", "base", "head", "upstream", "findings", "errors"}
    assert data["verdict"] == "PASS"
    assert data["base"] == base
    assert data["head"] == head
    assert data["upstream"] is None
    assert data["findings"] == []
    assert data["errors"] == []


def test_cli_verify_pytest_report_pass_exits_0_with_upstream_json(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("pass", "base.py")})
    head = _commit(repo, {"app.py": _sample("pass", "head.py")})
    report_xml = tmp_path / "pytest.xml"
    report_xml.write_text(
        '<testsuite name="pytest" tests="3" errors="0" failures="0" skipped="0"/>',
        encoding="utf-8",
    )

    code = main(
        [
            "verify",
            "--base",
            base,
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(DEFAULT_CONFIG),
            "--pytest-report",
            str(report_xml),
            "--format",
            "json",
        ]
    )
    out = capsys.readouterr().out
    data = json.loads(out)

    assert code == 0
    assert data["verdict"] == "PASS"
    assert data["upstream"] == {
        "status": "PASS",
        "tests": 3,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
        "message": "",
    }


def test_cli_verify_pytest_report_failure_exits_1(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("pass", "base.py")})
    head = _commit(repo, {"app.py": _sample("pass", "head.py")})
    report_xml = tmp_path / "pytest.xml"
    report_xml.write_text(
        '<testsuite name="pytest" tests="2" errors="0" failures="1" skipped="0">'
        '<testcase classname="tests.test_app" name="test_fail"><failure message="bad"/></testcase>'
        "</testsuite>",
        encoding="utf-8",
    )

    code = main(
        [
            "verify",
            "--base",
            base,
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(DEFAULT_CONFIG),
            "--pytest-report",
            str(report_xml),
            "--format",
            "json",
        ]
    )
    out = capsys.readouterr().out
    data = json.loads(out)

    assert code == 1
    assert data["verdict"] == "FAIL"
    assert data["upstream"]["status"] == "FAIL"
    assert data["upstream"]["failures"] == 1
    assert "tests.test_app::test_fail" in data["upstream"]["message"]


def test_cli_verify_pytest_report_malformed_xml_exits_2(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("pass", "base.py")})
    head = _commit(repo, {"app.py": _sample("pass", "head.py")})
    report_xml = tmp_path / "broken.xml"
    report_xml.write_text("<testsuite><broken", encoding="utf-8")

    code = main(
        [
            "verify",
            "--base",
            base,
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(DEFAULT_CONFIG),
            "--pytest-report",
            str(report_xml),
            "--format",
            "json",
        ]
    )
    out = capsys.readouterr().out
    data = json.loads(out)

    assert code == 2
    assert data["verdict"] == "ERROR"
    assert data["upstream"]["status"] == "ERROR"


def test_cli_verify_pytest_report_missing_file_exits_2(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("pass", "base.py")})
    head = _commit(repo, {"app.py": _sample("pass", "head.py")})

    code = main(
        [
            "verify",
            "--base",
            base,
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(DEFAULT_CONFIG),
            "--pytest-report",
            str(tmp_path / "does-not-exist.xml"),
            "--format",
            "json",
        ]
    )
    out = capsys.readouterr().out
    data = json.loads(out)

    assert code == 2
    assert data["verdict"] == "ERROR"
    assert data["upstream"]["status"] == "ERROR"


def test_cli_verify_invalid_config_with_pytest_report_exits_2(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("pass", "base.py")})
    head = _commit(repo, {"app.py": _sample("pass", "head.py")})
    bad_cfg = tmp_path / "bad.yml"
    bad_cfg.write_text("language: ruby\n", encoding="utf-8")
    report_xml = tmp_path / "pytest.xml"
    report_xml.write_text(
        '<testsuite name="pytest" tests="1" errors="0" failures="0" skipped="0"/>',
        encoding="utf-8",
    )

    code = main(
        [
            "verify",
            "--base",
            base,
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(bad_cfg),
            "--pytest-report",
            str(report_xml),
        ]
    )
    out = capsys.readouterr().out

    assert code == 2
    assert out.splitlines()[0] == "plgate: ERROR"



def _verify_args(repo: Path, base: str, head: str, *extra: str) -> list[str]:
    return [
        "verify",
        "--base",
        base,
        "--head",
        head,
        "--repo",
        str(repo),
        "--config",
        str(DEFAULT_CONFIG),
        *extra,
    ]


@pytest.mark.parametrize(
    ("category", "verdict", "exit_code"),
    [("pass", "PASS", 0), ("fail", "FAIL", 1), ("error", "ERROR", 2)],
)
def test_cli_verify_json_verdict_matches_exit_code(
    repo: Path,
    capsys: pytest.CaptureFixture[str],
    category: str,
    verdict: str,
    exit_code: int,
) -> None:
    base = _commit(repo, {"app.py": _sample(category, "base.py")})
    head = _commit(repo, {"app.py": _sample(category, "head.py")})

    code = main(_verify_args(repo, base, head, "--format", "json"))
    data = json.loads(capsys.readouterr().out)

    assert code == exit_code
    assert data["verdict"] == verdict
    assert "status" not in data


def test_cli_verify_output_writes_json_file_and_not_stdout(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("fail", "base.py")})
    head = _commit(repo, {"app.py": _sample("fail", "head.py")})
    out_file = tmp_path / "gate.json"

    code = main(
        _verify_args(repo, base, head, "--format", "json", "--output", str(out_file))
    )
    captured = capsys.readouterr()

    assert code == 1
    assert captured.out == ""
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["verdict"] == "FAIL"
    assert len(data["findings"]) == 1


def test_cli_verify_output_writes_text_file(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("pass", "base.py")})
    head = _commit(repo, {"app.py": _sample("pass", "head.py")})
    out_file = tmp_path / "gate.txt"

    code = main(_verify_args(repo, base, head, "--output", str(out_file)))

    assert code == 0
    assert capsys.readouterr().out == ""
    assert out_file.read_text(encoding="utf-8").splitlines()[0] == "plgate: PASS"


def test_cli_verify_output_written_on_config_error(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    head = _commit(repo, {"app.py": _sample("pass", "base.py")})
    bad_cfg = tmp_path / "bad.yml"
    bad_cfg.write_text("language: ruby\n", encoding="utf-8")
    out_file = tmp_path / "gate.json"

    code = main(
        [
            "verify",
            "--base",
            head,
            "--head",
            head,
            "--repo",
            str(repo),
            "--config",
            str(bad_cfg),
            "--format",
            "json",
            "--output",
            str(out_file),
        ]
    )

    assert code == 2
    assert json.loads(out_file.read_text(encoding="utf-8"))["verdict"] == "ERROR"


def test_cli_verify_output_unwritable_path_exits_2_without_traceback(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _commit(repo, {"app.py": _sample("pass", "base.py")})
    head = _commit(repo, {"app.py": _sample("pass", "head.py")})
    out_file = tmp_path / "no-such-dir" / "gate.json"

    code = main(_verify_args(repo, base, head, "--output", str(out_file)))
    captured = capsys.readouterr()

    assert code == 2
    assert "plgate: cannot write output" in captured.err
    assert "Traceback" not in captured.err
