"""Extract a minimal function and call model from Python syntax trees."""

import tree_sitter

from .errors import SourceSyntaxError
from .model import CallSite, FunctionInfo, ProgramModel
from .parser import has_syntax_error, parse_source


def build_model(file: str, source: bytes) -> ProgramModel:
    """Build a model of functions and direct call names from source."""
    tree = parse_source(source)
    if has_syntax_error(tree):
        raise SourceSyntaxError(f"Syntax error in {file}")
    functions: dict[str, FunctionInfo] = {}
    _collect_functions(tree.root_node, file, source, (), False, functions)
    return ProgramModel(file=file, functions=functions)


def _collect_functions(
    node: tree_sitter.Node,
    file: str,
    source: bytes,
    scope: tuple[str, ...],
    in_class: bool,
    functions: dict[str, FunctionInfo],
) -> None:
    """Walk syntax nodes and record each function in its lexical scope."""
    if node.type == "class_definition":
        # class_definition nodes extend the qualified class scope.
        name_node = node.child_by_field_name("name")
        if name_node is not None:
            class_name = source[name_node.start_byte:name_node.end_byte].decode()
            for child in node.named_children:
                _collect_functions(child, file, source, scope + (class_name,), True, functions)
        return
    if node.type == "function_definition":
        # function_definition nodes own their body calls and nested functions.
        name_node = node.child_by_field_name("name")
        body = node.child_by_field_name("body")
        if name_node is not None and body is not None:
            name = source[name_node.start_byte:name_node.end_byte].decode()
            qualified_name = ".".join(scope + (name,))
            parameters = node.child_by_field_name("parameters")
            shadowed_names = _collect_parameters(parameters, source) if parameters is not None else set()
            shadowed_names.update(_collect_local_bindings(body, source))
            class_name = scope[-1] if in_class and scope else None
            calls = _collect_calls(body, source, in_class, class_name)
            kind = "method" if in_class and len(scope) == 1 else "nested"
            if not in_class:
                kind = "nested" if scope else "function"
            functions[qualified_name] = FunctionInfo(
                qualified_name,
                file,
                node.start_point.row + 1,
                calls,
                kind,
                shadowed_names,
            )
            for child in body.named_children:
                _collect_functions(child, file, source, scope + (name,), in_class, functions)
        return
    for child in node.named_children:
        _collect_functions(child, file, source, scope, in_class, functions)


def _collect_calls(
    body: tree_sitter.Node,
    source: bytes,
    in_class: bool,
    class_name: str | None,
) -> list[CallSite]:
    """Collect recognized calls without attributing nested definitions outward."""
    calls: list[CallSite] = []
    pending = list(reversed(body.named_children))
    while pending:
        node = pending.pop()
        if node.type in {"function_definition", "class_definition", "lambda"}:
            continue
        if node.type == "call":
            # call nodes identify the callee through their function field.
            callee = node.child_by_field_name("function")
            if callee is not None:
                name, kind = _callee_name(callee, source, in_class, class_name)
                if name is not None:
                    calls.append(CallSite(name, node.start_point.row + 1, kind))
        pending.extend(reversed(node.named_children))
    return calls


def _callee_name(
    node: tree_sitter.Node,
    source: bytes,
    in_class: bool,
    class_name: str | None,
) -> tuple[str | None, str]:
    """Return a simple identifier or eligible self/cls attribute name."""
    if node.type == "identifier":
        # identifier nodes are the supported bare-callee shape.
        return source[node.start_byte:node.end_byte].decode(), "bare"
    if node.type == "attribute":
        # attribute nodes expose their receiver and selected attribute as fields.
        receiver = node.child_by_field_name("object")
        attribute = node.child_by_field_name("attribute")
        if receiver is not None and attribute is not None and in_class:
            # identifier receivers distinguish self/cls from arbitrary objects.
            if receiver.type == "identifier":
                receiver_name = source[receiver.start_byte:receiver.end_byte].decode()
                if receiver_name in {"self", "cls"} or receiver_name == class_name:
                    return source[attribute.start_byte:attribute.end_byte].decode(), "attribute"
    return None, "bare"


def _collect_parameters(parameters: tree_sitter.Node, source: bytes) -> set[str]:
    names: set[str] = set()
    for node in parameters.named_children:
        if node.type == "identifier":
            names.add(source[node.start_byte:node.end_byte].decode())
            continue
        name = node.child_by_field_name("name")
        if name is not None:
            if name.type == "identifier":
                names.add(source[name.start_byte:name.end_byte].decode())
            else:
                for identifier in _identifier_nodes(name):
                    names.add(source[identifier.start_byte:identifier.end_byte].decode())
    return names


def _collect_local_bindings(body: tree_sitter.Node, source: bytes) -> set[str]:
    names: set[str] = set()
    pending = [body]
    while pending:
        node = pending.pop()
        if node != body and node.type in {"function_definition", "class_definition", "lambda"}:
            continue
        if node.type in {"assignment", "augmented_assignment", "named_expression"}:
            target = node.child_by_field_name("left") or node.child_by_field_name("name")
            if target is not None:
                for identifier in _identifier_nodes(target):
                    names.add(source[identifier.start_byte:identifier.end_byte].decode())
        if node.type in {"for_statement", "with_statement"}:
            for field in ("left", "right", "name", "alias"):
                target = node.child_by_field_name(field)
                if target is not None:
                    for identifier in _identifier_nodes(target):
                        names.add(source[identifier.start_byte:identifier.end_byte].decode())
        pending.extend(reversed(node.named_children))
    return names


def _identifier_nodes(node: tree_sitter.Node) -> list[tree_sitter.Node]:
    if node.type == "identifier":
        return [node]
    identifiers: list[tree_sitter.Node] = []
    for child in node.named_children:
        identifiers.extend(_identifier_nodes(child))
    return identifiers
