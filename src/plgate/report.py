"""Reporting and status aggregation for plgate."""

import json
from dataclasses import asdict, dataclass

from .model import Finding

PASS = "PASS"
FAIL = "FAIL"
ERROR = "ERROR"


@dataclass
class GateReport:
    """Aggregated result of running plgate on a commit range."""

    status: str
    base: str
    head: str
    findings: list[Finding]
    errors: list[str]


def combine_status(findings: list[Finding], errors: list[str]) -> str:
    """Combine rule findings and errors into a gate status."""
    if errors:
        return ERROR
    if any(finding.severity == "error" for finding in findings):
        return FAIL
    return PASS


def render_text(report: GateReport) -> str:
    """Render a GateReport as human-readable plain text."""
    lines = [
        f"plgate: {report.status}",
        f"{report.base}..{report.head}",
    ]
    for finding in report.findings:
        before = finding.before if finding.before is not None else "-"
        after = finding.after if finding.after is not None else "-"
        lines.append(
            f"{finding.file}:{finding.line} [{finding.rule}/{finding.severity}] "
            f"{finding.message} ({before} -> {after})"
        )
    for error in report.errors:
        lines.append(f"error: {error}")
    return "\n".join(lines)


def render_json(report: GateReport) -> str:
    """Render a GateReport as a formatted JSON string."""
    payload = {
        "status": report.status,
        "base": report.base,
        "head": report.head,
        "findings": [asdict(finding) for finding in report.findings],
        "errors": list(report.errors),
    }
    return json.dumps(payload, indent=2)
