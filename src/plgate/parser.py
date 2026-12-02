"""Parse Python source with Tree-sitter."""

import tree_sitter
import tree_sitter_python


def parse_source(source: bytes) -> tree_sitter.Tree:
    """Parse source bytes into a Tree-sitter tree."""
    language = tree_sitter.Language(tree_sitter_python.language())
    parser = tree_sitter.Parser(language)
    return parser.parse(source)


def has_syntax_error(tree: tree_sitter.Tree) -> bool:
    """Return whether the tree's root node contains a syntax error."""
    return tree.root_node.has_error
