from pathlib import Path

import pytest

from src.plgate.config import Config, ConfigError, RuleConfig, load_config

ROOT = Path(__file__).resolve().parent.parent


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "config.yml"
    path.write_text(text, encoding="utf-8")
    return path


def test_load_root_config_yml() -> None:
    cfg = load_config(ROOT / "config.yml")

    assert cfg == Config(
        language="python",
        rules={"RECURSION_INTRODUCED": RuleConfig(enabled=True, severity="error")},
        exit_codes={"pass": 0, "fail": 1, "error": 2},
        samples_dir="samples",
        queries_dir="queries",
    )


def test_paths_are_optional_with_defaults(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        """
language: python
rules:
  RECURSION_INTRODUCED:
    enabled: true
    severity: warning
exit_codes:
  pass: 0
  fail: 1
  error: 2
""",
    )

    cfg = load_config(path)

    assert cfg.samples_dir == "samples"
    assert cfg.queries_dir == "queries"
    assert cfg.rules["RECURSION_INTRODUCED"] == RuleConfig(enabled=True, severity="warning")


def test_missing_file_raises_config_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        load_config(tmp_path / "does-not-exist.yml")


def test_malformed_yaml_raises_config_error(tmp_path: Path) -> None:
    path = _write(tmp_path, "language: [python\n")

    with pytest.raises(ConfigError):
        load_config(path)


def test_non_mapping_root_raises_config_error(tmp_path: Path) -> None:
    path = _write(tmp_path, "- item1\n- item2\n")

    with pytest.raises(ConfigError, match="mapping"):
        load_config(path)


def test_invalid_language_raises_config_error(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        """
language: javascript
rules: {}
exit_codes:
  pass: 0
  fail: 1
  error: 2
""",
    )

    with pytest.raises(ConfigError, match="language"):
        load_config(path)


def test_non_mapping_rules_raises_config_error(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        """
language: python
rules: []
exit_codes:
  pass: 0
  fail: 1
  error: 2
""",
    )

    with pytest.raises(ConfigError, match="rules"):
        load_config(path)


def test_unknown_rule_raises_config_error(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        """
language: python
rules:
  UNKNOWN_RULE:
    enabled: true
    severity: error
exit_codes:
  pass: 0
  fail: 1
  error: 2
""",
    )

    with pytest.raises(ConfigError, match="UNKNOWN_RULE"):
        load_config(path)


def test_non_bool_enabled_raises_config_error(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        """
language: python
rules:
  RECURSION_INTRODUCED:
    enabled: "yes"
    severity: error
exit_codes:
  pass: 0
  fail: 1
  error: 2
""",
    )

    with pytest.raises(ConfigError, match="enabled"):
        load_config(path)


def test_invalid_severity_raises_config_error(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        """
language: python
rules:
  RECURSION_INTRODUCED:
    enabled: true
    severity: info
exit_codes:
  pass: 0
  fail: 1
  error: 2
""",
    )

    with pytest.raises(ConfigError, match="severity"):
        load_config(path)


def test_incomplete_exit_codes_raises_config_error(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        """
language: python
rules: {}
exit_codes:
  pass: 0
  fail: 1
""",
    )

    with pytest.raises(ConfigError, match="exit_codes"):
        load_config(path)


@pytest.mark.parametrize("bad_value", [-1, 256, "1", True])
def test_invalid_exit_code_value_raises_config_error(tmp_path: Path, bad_value: object) -> None:
    yaml_val = "true" if bad_value is True else repr(bad_value)
    path = _write(
        tmp_path,
        f"""
language: python
rules: {{}}
exit_codes:
  pass: 0
  fail: {yaml_val}
  error: 2
""",
    )

    with pytest.raises(ConfigError, match="exit_codes"):
        load_config(path)


def test_duplicate_exit_codes_raises_config_error(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        """
language: python
rules: {}
exit_codes:
  pass: 0
  fail: 1
  error: 1
""",
    )

    with pytest.raises(ConfigError, match="exit_codes"):
        load_config(path)
