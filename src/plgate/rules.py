"""Rules for identifying newly introduced direct recursion."""

from .model import Finding, FunctionInfo, ProgramModel


def is_directly_recursive(fn: FunctionInfo) -> bool:
    """Return whether a function calls its own simple name."""
    simple_name = fn.qualified_name.rsplit(".", 1)[-1]
    shadowed_names = fn.shadowed_names or set()
    if simple_name in shadowed_names:
        return False
    return any(
        call.name == simple_name
        and (call.kind == "attribute" or fn.kind != "method" or call.kind != "bare")
        and not (fn.kind == "method" and call.kind == "bare")
        for call in fn.calls
    )


def check_recursion_introduced(base: ProgramModel, head: ProgramModel) -> list[Finding]:
    """Report recursive functions newly present or changed in the head model."""
    findings: list[Finding] = []
    for qualified_name, fn in head.functions.items():
        shadowed_names = fn.shadowed_names or set()
        simple_name = qualified_name.rsplit(".", 1)[-1]
        recursive_calls = [
            call for call in fn.calls
            if call.name == simple_name
            and simple_name not in shadowed_names
            and not (fn.kind == "method" and call.kind == "bare")
        ]
        if not recursive_calls:
            continue
        old_fn = base.functions.get(qualified_name)
        if old_fn is not None and is_directly_recursive(old_fn):
            continue
        first_call = min(recursive_calls, key=lambda call: call.line)
        before = "not recursive" if old_fn is not None else "function did not exist"
        findings.append(
            Finding(
                rule="RECURSION_INTRODUCED",
                severity="error",
                file=fn.file,
                line=first_call.line,
                message=f"Direct recursion introduced in {qualified_name}",
                before=before,
                after=f"calls itself at line {first_call.line}",
            )
        )
    return sorted(findings, key=lambda finding: (finding.file, finding.line))
