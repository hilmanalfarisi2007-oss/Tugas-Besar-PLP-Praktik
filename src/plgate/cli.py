"""Command-line interface for plgate."""

import argparse
import sys

from .config import ConfigError, load_config
from .gate import analyze_changes
from .git_utils import GitError, collect_changes, resolve_ref
from .report import ERROR, GateReport, combine_status, render_json, render_text
from .upstream import load_pytest_result


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="plgate")
    subparsers = parser.add_subparsers(dest="command", required=True)

    verify_parser = subparsers.add_parser(
        "verify", help="Verify Python changes between base and head commits"
    )
    verify_parser.add_argument("--base", required=True, help="Base git ref")
    verify_parser.add_argument("--head", required=True, help="Head git ref")
    verify_parser.add_argument("--repo", default=".", help="Path to git repository")
    verify_parser.add_argument(
        "--config", default="config.yml", help="Path to plgate YAML config"
    )
    verify_parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format",
    )
    verify_parser.add_argument(
        "--pytest-report",
        default=None,
        help="Path to pytest JUnit XML report",
    )
    verify_parser.add_argument(
        "--output",
        default=None,
        help="Write the report to this file instead of stdout",
    )
    return parser


def _print_report(report: GateReport, fmt: str, output: str | None = None) -> None:
    text = render_json(report) if fmt == "json" else render_text(report)
    if output is None:
        print(text)
        return
    with open(output, "w", encoding="utf-8") as handle:
        handle.write(text + "\n")


def _run_verify(args: argparse.Namespace) -> int:
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        report = GateReport(
            status=ERROR,
            base=args.base,
            head=args.head,
            findings=[],
            errors=[str(exc)],
        )
        _print_report(report, args.format, args.output)
        return 2

    try:
        base_sha = resolve_ref(args.repo, args.base)
        head_sha = resolve_ref(args.repo, args.head)
        changes = collect_changes(args.repo, base_sha, head_sha)
    except GitError as exc:
        report = GateReport(
            status=ERROR,
            base=args.base,
            head=args.head,
            findings=[],
            errors=[str(exc)],
        )
        _print_report(report, args.format, args.output)
        return config.exit_codes["error"]

    upstream = (
        load_pytest_result(args.pytest_report)
        if args.pytest_report is not None
        else None
    )
    findings, errors = analyze_changes(changes, config)
    status = combine_status(findings, errors, upstream=upstream)
    report = GateReport(
        status=status,
        base=base_sha,
        head=head_sha,
        findings=findings,
        errors=errors,
        upstream=upstream,
    )
    _print_report(report, args.format, args.output)
    return config.exit_codes[status.lower()]


def main(argv: list[str] | None = None) -> int:
    """Entry point for the plgate CLI."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "verify":
            return _run_verify(args)
        parser.error(f"Unknown command: {args.command}")
    except OSError as exc:
        print(f"plgate: cannot write output: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"plgate: internal error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
