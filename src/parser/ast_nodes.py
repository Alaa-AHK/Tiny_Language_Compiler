"""
Define the shared syntax-tree data model for the TINY parser, together with the
error type raised when the token stream is rejected.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterator, List, Optional


class NodeKind(Enum):
    """Visual / semantic category of a syntax-tree node."""

    STATEMENT = "statement"  # Drawn as a RECTANGLE (read, if, assign, repeat, write)
    EXPRESSION = "expression"  # Drawn as an OVAL (op, const, id)


@dataclass
class TreeNode:
    """
    A single node of the TINY syntax tree.

    Attributes:
        kind     : STATEMENT (rectangle) or EXPRESSION (oval).
        label    : "read", "if", "assign", "repeat", "write", "op", "const", "id".
        value    : "x", "fact", "<", "0", "*" ... (None for "if", "repeat", "write").
        children : Vertical child links (sub-expressions / sub-statement-sequences).
        sibling  : Horizontal link to the next statement in a stmt-sequence.
        line     : 1-indexed source line the node originated from.
        column   : 1-indexed source column the node originated from.
    """

    kind: NodeKind
    label: str
    value: Optional[str] = None
    children: List["TreeNode"] = field(default_factory=list, repr=False)
    sibling: Optional["TreeNode"] = None
    line: int = 1
    column: int = 1

    # ------------------------------------------------------------------ #
    # Rendering contract (used by Members 4 & 5)
    # ------------------------------------------------------------------ #
    @property
    def display_text(self) -> str:
        """Text rendered inside the node, matching Figure 3.9."""
        if self.value is not None:
            return f"{self.label}\n({self.value})"
        return self.label

    @property
    def is_statement(self) -> bool:
        """True when this node must be drawn as a rectangle."""
        return self.kind is NodeKind.STATEMENT

    @property
    def is_expression(self) -> bool:
        """True when this node must be drawn as an oval."""
        return self.kind is NodeKind.EXPRESSION

    # ------------------------------------------------------------------ #
    # Small construction helpers (keep the parser code readable)
    # ------------------------------------------------------------------ #
    def add_child(self, child: Optional["TreeNode"]) -> "TreeNode":
        """Append `child` (ignored when None) and return self for chaining."""
        if child is not None:
            self.children.append(child)
        return self

    def append_sibling(self, next_node: Optional["TreeNode"]) -> "TreeNode":
        """
        Link `next_node` at the END of this node's sibling chain.

        Returns self, so a stmt-sequence can be built with a simple loop.
        """
        if next_node is None:
            return self
        last = self
        while last.sibling is not None:
            last = last.sibling
        last.sibling = next_node
        return self

    # ------------------------------------------------------------------ #
    # Traversal helpers (handy for tests, layout and the text printer)
    # ------------------------------------------------------------------ #
    def iter_siblings(self) -> Iterator["TreeNode"]:
        """Yield this node and every node reachable through `.sibling`."""
        current: Optional[TreeNode] = self
        while current is not None:
            yield current
            current = current.sibling

    def walk(self) -> Iterator["TreeNode"]:
        """Yield every node of the whole tree (children first, then siblings)."""
        yield self
        for child in self.children:
            yield from child.walk()
        if self.sibling is not None:
            yield from self.sibling.walk()

    def __repr__(self) -> str:  # Compact, non-recursive representation
        value_part = f", value={self.value!r}" if self.value is not None else ""
        return (
            f"TreeNode({self.kind.name}, {self.label!r}{value_part}, "
            f"children={len(self.children)}, "
            f"sibling={'yes' if self.sibling else 'no'}, "
            f"line={self.line}, col={self.column})"
        )


class ParserError(Exception):
    """Raised when the token stream does not conform to the TINY grammar."""

    def __init__(self, message: str, line: int = 1, column: int = 1):
        super().__init__(f"Syntax Error at line {line}, col {column}: {message}")
        self.message = message
        self.line = line
        self.column = column


# --------------------------------------------------------------------- #
# Convenience factories - used by Members 2 and 3 so that every node is
# created with a consistent kind / label pair.
# --------------------------------------------------------------------- #
def make_statement(label: str, value: Optional[str] = None,
                   line: int = 1, column: int = 1) -> TreeNode:
    """Create a STATEMENT node (rectangle)."""
    return TreeNode(NodeKind.STATEMENT, label, value, line=line, column=column)


def make_expression(label: str, value: Optional[str] = None,
                    line: int = 1, column: int = 1) -> TreeNode:
    """Create an EXPRESSION node (oval)."""
    return TreeNode(NodeKind.EXPRESSION, label, value, line=line, column=column)


__all__ = [
    "NodeKind",
    "TreeNode",
    "ParserError",
    "make_statement",
    "make_expression",
]
