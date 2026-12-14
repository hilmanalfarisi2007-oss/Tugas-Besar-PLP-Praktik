"""Load and validate plgate YAML configuration."""

from dataclasses import dataclass
from pathlib import Path

import yaml

KNOWN_RULES = {"RECURSION_INTRODUCED"}
_VALID_SEVERITIES = {"error", "warning"}
_REQUIRED_EXIT_CODES = ("pass", "fail", "error")


class ConfigError(Exception):
    """Raised when configuration cannot be read or fails validation."""


@dataclass(frozen=True)
class RuleConfig:
    """Configuration for a single gate rule."""

    enabled: bool
    severity: str


@dataclass(frozen=True)
class Config:
    """Validated plgate configuration."""

    language: str
    rules: dict[str, RuleConfig]
    exit_codes: dict[str, int]
    samples_dir: str
    queries_dir: str


def load_config(path: str | Path) -> Config:
    """Read and validate a YAML config file from path."""
    config_path = Path(path)
    try:
        content = config_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"Cannot read config file '{config_path}': {exc}") from exc

    try:
        raw = yaml.safe_load(content)
    except yaml.YAMLError as exc:
        raise ConfigError(f"Malformed YAML in '{config_path}': {exc}") from exc

    if not isinstance(raw, dict):
        raise ConfigError("Config root must be a mapping")

    language = raw.get("language")
    if language != "python":
        raise ConfigError("Invalid 'language': must be 'python'")

    raw_rules = raw.get("rules")
    if not isinstance(raw_rules, dict):
        raise ConfigError("Invalid 'rules': must be a mapping")

    rules: dict[str, RuleConfig] = {}
    for rule_name, rule_data in raw_rules.items():
        if rule_name not in KNOWN_RULES:
            raise ConfigError(f"Unknown rule in 'rules': '{rule_name}'")
        if not isinstance(rule_data, dict):
            raise ConfigError(f"Invalid 'rules.{rule_name}': must be a mapping")

        enabled = rule_data.get("enabled")
        if not isinstance(enabled, bool):
            raise ConfigError(
                f"Invalid 'rules.{rule_name}.enabled': must be a boolean"
            )

        severity = rule_data.get("severity")
        if not isinstance(severity, str) or severity not in _VALID_SEVERITIES:
            raise ConfigError(
                f"Invalid 'rules.{rule_name}.severity': must be 'error' or 'warning'"
            )

        rules[rule_name] = RuleConfig(enabled=enabled, severity=severity)

    raw_exit_codes = raw.get("exit_codes")
    if not isinstance(raw_exit_codes, dict):
        raise ConfigError("Invalid 'exit_codes': must be a mapping")

    missing_codes = [key for key in _REQUIRED_EXIT_CODES if key not in raw_exit_codes]
    if missing_codes:
        raise ConfigError(
            f"Missing required keys in 'exit_codes': {', '.join(missing_codes)}"
        )

    exit_codes: dict[str, int] = {}
    for key in _REQUIRED_EXIT_CODES:
        value = raw_exit_codes[key]
        if isinstance(value, bool) or not isinstance(value, int) or not (0 <= value <= 255):
            raise ConfigError(
                f"Invalid 'exit_codes.{key}': must be an integer between 0 and 255"
            )
        exit_codes[key] = value

    if len(set(exit_codes.values())) != len(exit_codes):
        raise ConfigError(
            "Invalid 'exit_codes': pass, fail, and error must have distinct values"
        )

    raw_paths = raw.get("paths")
    if raw_paths is None:
        samples_dir = "samples"
        queries_dir = "queries"
    else:
        if not isinstance(raw_paths, dict):
            raise ConfigError("Invalid 'paths': must be a mapping")
        samples_dir = raw_paths.get("samples", "samples")
        queries_dir = raw_paths.get("queries", "queries")
        if not isinstance(samples_dir, str):
            raise ConfigError("Invalid 'paths.samples': must be a string")
        if not isinstance(queries_dir, str):
            raise ConfigError("Invalid 'paths.queries': must be a string")

    return Config(
        language=language,
        rules=rules,
        exit_codes=exit_codes,
        samples_dir=samples_dir,
        queries_dir=queries_dir,
    )
