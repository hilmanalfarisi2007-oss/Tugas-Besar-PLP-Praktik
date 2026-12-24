import pytest

from src.plgate import (
    SourceSyntaxError,
    ProgramModel,
    build_model,
    check_recursion_introduced,
)


def _models(before: str, after: str) -> tuple[ProgramModel, ProgramModel]:
    """Build base and head models from source strings."""
    return (
        build_model("sample.py", before.encode()),
        build_model("sample.py", after.encode()),
    )


def test_new_recursion_in_existing_function_is_reported() -> None:
    """Report recursion added to a function already in base."""
    base, head = _models("def fact(n):\n    return n\n", "def fact(n):\n    return fact(n - 1)\n")
    findings = check_recursion_introduced(base, head)

    assert len(findings) == 1
    assert findings[0].before == "not recursive"
    assert findings[0].after == "calls itself at line 2"


def test_new_recursive_function_is_reported() -> None:
    """Report a newly added recursive function."""
    base, head = _models("", "def fact(n):\n    return fact(n - 1)\n")

    findings = check_recursion_introduced(base, head)

    assert len(findings) == 1
    assert findings[0].before == "function did not exist"


def test_nonrecursive_function_remains_nonrecursive() -> None:
    """Ignore functions that remain nonrecursive."""
    base, head = _models("def value():\n    return 1\n", "def value():\n    return 2\n")

    assert check_recursion_introduced(base, head) == []


def test_recursion_present_in_base_and_head_is_not_reported() -> None:
    """Ignore recursion already present in base."""
    source = "def fact(n):\n    return fact(n - 1)\n"
    base, head = _models(source, source)

    assert check_recursion_introduced(base, head) == []


def test_removed_recursion_is_not_reported() -> None:
    """Ignore recursion removed from head."""
    base, head = _models(
        "def fact(n):\n    return fact(n - 1)\n",
        "def fact(n):\n    return n\n",
    )

    assert check_recursion_introduced(base, head) == []


def test_method_recursion_through_self_is_reported() -> None:
    """Detect direct method recursion through self."""
    base, head = _models(
        "class Calc:\n    def fact(self, n):\n        return n\n",
        "class Calc:\n    def fact(self, n):\n        return self.fact(n - 1)\n",
    )

    findings = check_recursion_introduced(base, head)

    assert len(findings) == 1
    assert findings[0].line == 3


def test_nested_function_call_belongs_only_to_inner_function() -> None:
    """Assign nested function calls to the nested function."""
    base, head = _models(
        "",
        "def outer():\n"
        "    def inner(n):\n"
        "        return inner(n - 1)\n"
        "    return 0\n",
    )

    findings = check_recursion_introduced(base, head)

    assert [finding.message for finding in findings] == [
        "Direct recursion introduced in outer.inner"
    ]


def test_name_in_comment_or_string_is_not_a_call() -> None:
    """Ignore code-like text in comments and strings."""
    base, head = _models(
        "def fact():\n    return 1\n",
        "def fact():\n    # fact()\n    text = 'fact()'\n    return 1\n",
    )

    assert check_recursion_introduced(base, head) == []


def test_formatting_only_change_does_not_introduce_recursion() -> None:
    """Ignore whitespace-only changes in nonrecursive code."""
    base, head = _models(
        "def value():\n return 1\n",
        "\ndef value ( ) :\n\n    return 1\n",
    )

    assert check_recursion_introduced(base, head) == []


def test_syntax_error_raises_source_syntax_error() -> None:
    """Reject invalid source before building an analysis model."""
    with pytest.raises(SourceSyntaxError):
        build_model("broken.py", b"def broken(:\n    pass\n")


def test_only_self_or_cls_attributes_in_class_are_eligible() -> None:
    """Ignore self-style calls outside class scope."""
    base, head = _models(
        "def fact(self, n):\n    return n\n",
        "def fact(self, n):\n    return self.fact(n - 1)\n",
    )

    assert check_recursion_introduced(base, head) == []


def test_arbitrary_attributes_and_lambda_body_are_ignored() -> None:
    """Ignore arbitrary attribute calls and calls inside lambda bodies."""
    base, head = _models(
        "class Calc:\n    def fact(self, n):\n        return n\n",
        "class Calc:\n"
        "    def fact(self, n):\n"
        "        obj.fact(n)\n"
        "        return (lambda: self.fact(n - 1))()\n",
    )

    assert check_recursion_introduced(base, head) == []


def test_method_bare_builtin_call_is_not_recursion() -> None:
    base, head = _models(
        "class A:\n    def open(self, p):\n        return p\n",
        "class A:\n    def open(self, p):\n        return open(p)\n",
    )

    assert check_recursion_introduced(base, head) == []


def test_parameter_shadowing_function_name_is_not_recursion() -> None:
    base, head = _models(
        "def f():\n    return 1\n",
        "def f(f):\n    return f()\n",
    )

    assert check_recursion_introduced(base, head) == []


def test_local_binding_shadowing_function_name_is_not_recursion() -> None:
    base, head = _models(
        "def f():\n    return 1\n",
        "def f():\n    f = lambda: 1\n    return f()\n",
    )

    assert check_recursion_introduced(base, head) == []


def test_qualified_class_method_call_is_reported() -> None:
    base, head = _models(
        "class A:\n    def f(self, n):\n        return n\n",
        "class A:\n    def f(self, n):\n        return A.f(self, n - 1)\n",
    )

    findings = check_recursion_introduced(base, head)

    assert len(findings) == 1
    assert findings[0].line == 3


def test_nested_function_inside_method_is_reported() -> None:
    base, head = _models(
        "class A:\n"
        "    def outer(self):\n"
        "        def inner(n):\n"
        "            return n\n"
        "        return 0\n",
        "class A:\n"
        "    def outer(self):\n"
        "        def inner(n):\n"
        "            return inner(n - 1)\n"
        "        return 0\n"
    )

    findings = check_recursion_introduced(base, head)

    assert [finding.message for finding in findings] == [
        "Direct recursion introduced in A.outer.inner"
    ]
