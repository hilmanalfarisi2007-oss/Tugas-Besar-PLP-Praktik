"""Analyze changed Python files against configured recursion gate rules."""

from dataclasses import replace

from .config import Config
from .errors import SourceSyntaxError
from .extractor import build_model
from .git_utils import FileChange
from .model import Finding
from .rules import check_recursion_introduced


def analyze_changes(
    changes: list[FileChange],
    config: Config,
) -> tuple[list[Finding], list[str]]:
    """Analyze changed Python files and return sorted findings and errors."""
    findings: list[Finding] = []
    errors: list[str] = []

    for change in changes:
        if change.status == "D":
            continue

        base_source = b"" if change.base_source is None else change.base_source
        head_source = b"" if change.head_source is None else change.head_source

        try:
            base_model = build_model(change.path, base_source)
        except SourceSyntaxError:
            errors.append(f"{change.path}: syntax error at base")
            continue

        try:
            head_model = build_model(change.path, head_source)
        except SourceSyntaxError:
            errors.append(f"{change.path}: syntax error at head")
            continue

        for finding in check_recursion_introduced(base_model, head_model):
            rule_cfg = config.rules.get(finding.rule)
            if rule_cfg is not None:
                if not rule_cfg.enabled:
                    continue
                finding = replace(finding, severity=rule_cfg.severity)
            findings.append(finding)

    findings.sort(key=lambda finding: (finding.file, finding.line))
    return findings, errors
