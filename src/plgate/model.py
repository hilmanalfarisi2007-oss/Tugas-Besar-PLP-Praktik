"""Intermediate representation for Python source analysis."""

from dataclasses import dataclass


@dataclass
class CallSite:
    """Represent a recognized function call."""

    name: str
    line: int
    kind: str = "bare"


@dataclass
class FunctionInfo:
    """Represent one function and its recognized calls."""

    qualified_name: str
    file: str
    line: int
    calls: list[CallSite]
    kind: str = "function"
    shadowed_names: set[str] | None = None


@dataclass
class ProgramModel:
    """Represent functions extracted from one source file."""

    file: str
    functions: dict[str, FunctionInfo]


@dataclass
class Finding:
    """Represent a rule violation in a source file."""

    rule: str
    severity: str
    file: str
    line: int
    message: str
    before: str | None
    after: str | None
