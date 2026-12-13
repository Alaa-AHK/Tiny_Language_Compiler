"""
===================================================================================
FILE: src/parser/tree_layout.py
===================================================================================
Member 4 — Syntax Tree Layout Engine

Turns the `TreeNode` root produced by `Parser.parse()` into a
`TreeLayoutResult`: every node gets an (x, y) centre and a size, and every
child / sibling link becomes an edge. Member 5's `TreeCanvas.render()` draws
exactly this object, so this file is the bridge between the parser and the GUI.

Layout rules (Louden, Figure 3.9):
  - Statements in one stmt-sequence (linked by `.sibling`) sit on the SAME row,
    left to right, joined by horizontal sibling edges.
  - Children (`.children`) go one row lower and are centred under their parent.
  - Each node reserves a horizontal "block" wide enough for its whole subtree,
    so subtrees never overlap.

Pipeline (for Member 6 — src/gui/app.py):
    tokens = scan_tiny_source(text)
    root   = Parser(tokens).parse()
    layout = layout_tree(root)
    tree_canvas.render(layout)

This module has no Tkinter dependency, so it can be unit-tested headless.
===================================================================================
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from src.parser.ast_nodes import TreeNode

# ----------------------------------------------------------------------------- #
# Geometry constants (match the Figure 3.9 fixture in tests/test_tree_canvas.py)
# ----------------------------------------------------------------------------- #
MIN_NODE_WIDTH: float = 84.0
NODE_HEIGHT: float = 46.0
CHAR_WIDTH: float = 7.5          # approx. width of one character at the base font
TEXT_PADDING: float = 24.0       # horizontal padding inside a node
H_GAP: float = 26.0              # horizontal gap between neighbouring blocks
ROW_HEIGHT: float = 95.0         # vertical distance between row centres
TOP_Y: float = 40.0              # y of the first row's centres


@dataclass(eq=False)
class PositionedNode:
    """A `TreeNode` together with its centre position and size on the canvas."""

    node: TreeNode
    x: float
    y: float
    width: float = MIN_NODE_WIDTH
    height: float = NODE_HEIGHT
    depth: int = 0

    @property
    def left(self) -> float:
        return self.x - self.width / 2.0

    @property
    def right(self) -> float:
        return self.x + self.width / 2.0

    @property
    def top(self) -> float:
        return self.y - self.height / 2.0

    @property
    def bottom(self) -> float:
        return self.y + self.height / 2.0


Edge = Tuple[PositionedNode, PositionedNode]


@dataclass
class TreeLayoutResult:
    """Everything `TreeCanvas.render()` needs to draw a tree."""

    nodes: List[PositionedNode] = field(default_factory=list)
    child_edges: List[Edge] = field(default_factory=list)    # (parent, child)
    sibling_edges: List[Edge] = field(default_factory=list)  # (left, right)
    total_width: float = 0.0
    total_height: float = 0.0

    @property
    def is_empty(self) -> bool:
        return not self.nodes


# ----------------------------------------------------------------------------- #
# Sizing helpers
# ----------------------------------------------------------------------------- #
def node_width(node: TreeNode) -> float:
    """Width of a node's shape, grown so its longest label line fits."""
    lines = str(node.display_text).split("\n")
    longest = max((len(line) for line in lines), default=0)
    return max(MIN_NODE_WIDTH, longest * CHAR_WIDTH + TEXT_PADDING)


class _LayoutBuilder:
    """Two passes: measure every subtree, then place nodes left to right."""

    def __init__(self) -> None:
        self._subtree_width: Dict[int, float] = {}
        self.result = TreeLayoutResult()

    # ---- pass 1: measure ------------------------------------------------- #
    def chain_width(self, first: Optional[TreeNode]) -> float:
        """Width of a whole sibling chain (one stmt-sequence on one row)."""
        widths = [self.subtree_width(n) for n in _iter_chain(first)]
        if not widths:
            return 0.0
        return sum(widths) + H_GAP * (len(widths) - 1)

    def subtree_width(self, node: TreeNode) -> float:
        """Width reserved for `node` and everything below it (not its siblings)."""
        key = id(node)
        if key not in self._subtree_width:
            children = [c for c in node.children if c is not None]
            below = sum(self.chain_width(c) for c in children)
            below += H_GAP * max(0, len(children) - 1)
            self._subtree_width[key] = max(node_width(node), below)
        return self._subtree_width[key]

    # ---- pass 2: place --------------------------------------------------- #
    def place_chain(self, first: Optional[TreeNode], left: float,
                    depth: int) -> List[PositionedNode]:
        """Place a sibling chain starting at `left`; return its positioned nodes."""
        placed: List[PositionedNode] = []
        for node in _iter_chain(first):
            pn = self.place_subtree(node, left, depth)
            if placed:
                self.result.sibling_edges.append((placed[-1], pn))
            placed.append(pn)
            left += self.subtree_width(node) + H_GAP
        return placed

    def place_subtree(self, node: TreeNode, left: float,
                      depth: int) -> PositionedNode:
        block = self.subtree_width(node)
        pn = PositionedNode(
            node=node,
            x=left + block / 2.0,
            y=TOP_Y + depth * ROW_HEIGHT,
            width=node_width(node),
            height=NODE_HEIGHT,
            depth=depth,
        )
        self.result.nodes.append(pn)

        children = [c for c in node.children if c is not None]
        if children:
            total = sum(self.chain_width(c) for c in children)
            total += H_GAP * (len(children) - 1)
            child_left = left + (block - total) / 2.0
            for child in children:
                chain = self.place_chain(child, child_left, depth + 1)
                # The parent connects to the FIRST node of each child chain;
                # the rest of that chain hangs off it through sibling edges.
                self.result.child_edges.append((pn, chain[0]))
                child_left += self.chain_width(child) + H_GAP
        return pn


def _iter_chain(first: Optional[TreeNode]):
    current = first
    seen = set()
    while current is not None and id(current) not in seen:  # guard against cycles
        seen.add(id(current))
        yield current
        current = current.sibling


# ----------------------------------------------------------------------------- #
# Public API
# ----------------------------------------------------------------------------- #
def layout_tree(root: Optional[TreeNode]) -> TreeLayoutResult:
    """
    Compute positions for every node of the tree rooted at `root`.

    `root` is the first statement of the program; following statements are
    reached through `.sibling`. Passing `None` returns an empty result, which
    `TreeCanvas.render()` shows as its placeholder.
    """
    builder = _LayoutBuilder()
    if root is None:
        return builder.result

    builder.place_chain(root, 0.0, 0)
    result = builder.result
    result.total_width = max(pn.right for pn in result.nodes)
    result.total_height = max(pn.bottom for pn in result.nodes)
    return result


def layout_source(source_code: str) -> TreeLayoutResult:
    """Convenience: scan + parse + lay out TINY source text in one call.

    Raises `ParserError` (or a scanner error) when the source is rejected.
    """
    from src.io.token_loader import scan_tiny_source
    from src.parser.parser import Parser

    return layout_tree(Parser(scan_tiny_source(source_code)).parse())


__all__ = [
    "PositionedNode",
    "TreeLayoutResult",
    "layout_tree",
    "layout_source",
    "node_width",
]
