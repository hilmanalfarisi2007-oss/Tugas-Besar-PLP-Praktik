import subprocess
import sys
from pathlib import Path

from src.plgate.upstream import UpstreamResult, load_pytest_result


def _write_xml(tmp_path: Path, content: str, name: str = "pytest.xml") -> Path:
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return path


def test_load_pytest_result_all_pass(tmp_path: Path) -> None:
    xml_path = _write_xml(
        tmp_path,
        """<?xml version="1.0" encoding="utf-8"?>
<testsuite name="pytest" tests="3" errors="0" failures="0" skipped="1">
  <testcase classname="tests.test_a" name="test_one"/>
  <testcase classname="tests.test_a" name="test_two"/>
  <testcase classname="tests.test_a" name="test_three"><skipped/></testcase>
</testsuite>
""",
    )

    result = load_pytest_result(xml_path)

    assert result == UpstreamResult(
        status="PASS",
        tests=3,
        failures=0,
        errors=0,
        skipped=1,
        message="",
    )


def test_load_pytest_result_with_failures_limits_to_five_names(tmp_path: Path) -> None:
    cases = "\n".join(
        f'  <testcase classname="tests.test_mod" name="test_{i}"><failure message="boom"/></testcase>'
        for i in range(7)
    )
    xml_path = _write_xml(
        tmp_path,
        f'<testsuite name="pytest" tests="7" errors="0" failures="7" skipped="0">\n{cases}\n</testsuite>',
    )

    result = load_pytest_result(xml_path)

    assert result.status == "FAIL"
    assert result.tests == 7
    assert result.failures == 7
    assert result.errors == 0
    names = [part.strip() for part in result.message.split(",")]
    assert len(names) == 5
    assert names[0] == "tests.test_mod::test_0"
    assert names[4] == "tests.test_mod::test_4"


def test_load_pytest_result_with_error(tmp_path: Path) -> None:
    xml_path = _write_xml(
        tmp_path,
        """<testsuite name="pytest" tests="2" errors="1" failures="0" skipped="0">
  <testcase classname="tests.test_err" name="test_setup"><error message="fixture"/></testcase>
  <testcase classname="tests.test_err" name="test_ok"/>
</testsuite>""",
    )

    result = load_pytest_result(xml_path)

    assert result.status == "FAIL"
    assert result.tests == 2
    assert result.failures == 0
    assert result.errors == 1
    assert "tests.test_err::test_setup" in result.message


def test_load_pytest_result_sums_multiple_suites(tmp_path: Path) -> None:
    xml_path = _write_xml(
        tmp_path,
        """<testsuites>
  <testsuite name="s1" tests="2" errors="0" failures="0" skipped="1"/>
  <testsuite name="s2" tests="3" errors="0" failures="0" skipped="0"/>
</testsuites>""",
    )

    result = load_pytest_result(xml_path)

    assert result == UpstreamResult(
        status="PASS",
        tests=5,
        failures=0,
        errors=0,
        skipped=1,
        message="",
    )


def test_load_pytest_result_missing_file(tmp_path: Path) -> None:
    result = load_pytest_result(tmp_path / "missing.xml")

    assert result.status == "ERROR"
    assert result.message != ""


def test_load_pytest_result_empty_file(tmp_path: Path) -> None:
    xml_path = _write_xml(tmp_path, "   \n")

    result = load_pytest_result(xml_path)

    assert result.status == "ERROR"
    assert result.message != ""


def test_load_pytest_result_malformed_xml(tmp_path: Path) -> None:
    xml_path = _write_xml(tmp_path, "<testsuite><unclosed>")

    result = load_pytest_result(xml_path)

    assert result.status == "ERROR"
    assert result.message != ""


def test_load_pytest_result_unknown_root(tmp_path: Path) -> None:
    xml_path = _write_xml(tmp_path, "<report tests='1'/>")

    result = load_pytest_result(xml_path)

    assert result.status == "ERROR"
    assert result.message != ""


def test_load_pytest_result_invalid_number_attr(tmp_path: Path) -> None:
    xml_path = _write_xml(
        tmp_path,
        '<testsuite name="pytest" tests="abc" errors="0" failures="0" skipped="0"/>',
    )

    result = load_pytest_result(xml_path)

    assert result.status == "ERROR"
    assert result.message != ""


def test_load_pytest_result_negative_number_attr(tmp_path: Path) -> None:
    xml_path = _write_xml(
        tmp_path,
        '<testsuite name="pytest" tests="2" errors="0" failures="-1" skipped="0"/>',
    )

    result = load_pytest_result(xml_path)

    assert result.status == "ERROR"
    assert result.message != ""


def test_load_pytest_result_zero_tests_is_error(tmp_path: Path) -> None:
    xml_path = _write_xml(
        tmp_path,
        '<testsuite name="pytest" tests="0" errors="0" failures="0" skipped="0"/>',
    )

    result = load_pytest_result(xml_path)

    assert result.status == "ERROR"
    assert result.tests == 0
    assert "tidak ada test yang dijalankan" in result.message


def test_load_pytest_result_integration_with_real_pytest(tmp_path: Path) -> None:
    test_file = tmp_path / "test_mini.py"
    test_file.write_text(
        "def test_ok():\n    assert 1 + 1 == 2\n\n"
        "def test_ok_two():\n    assert 'a'.upper() == 'A'\n",
        encoding="utf-8",
    )
    xml_path = tmp_path / "junit.xml"

    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", str(test_file), f"--junitxml={xml_path}"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 0
    result = load_pytest_result(xml_path)
    assert result == UpstreamResult(
        status="PASS",
        tests=2,
        failures=0,
        errors=0,
        skipped=0,
        message="",
    )
