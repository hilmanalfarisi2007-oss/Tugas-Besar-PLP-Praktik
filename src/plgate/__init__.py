"""Tree-sitter based Python recursion analysis."""

from .errors import SourceSyntaxError
from .extractor import build_model
from .model import CallSite, Finding, FunctionInfo, ProgramModel
from .parser import has_syntax_error, parse_source
from .rules import check_recursion_introduced, is_directly_recursive

__all__ = [
    "CallSite",
    "Finding",
    "FunctionInfo",
    "ProgramModel",
    "SourceSyntaxError",
    "build_model",
    "check_recursion_introduced",
    "has_syntax_error",
    "is_directly_recursive",
    "parse_source",
]
