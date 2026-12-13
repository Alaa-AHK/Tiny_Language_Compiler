"""
Tests for the syntax-tree layout engine (Member 4, src/parser/tree_layout.py).

These run headless: the layout module does not import Tkinter.
"""

import unittest

from src.io.token_loader import scan_tiny_source
from src.parser.ast_nodes import make_expression, make_statement
from src.parser.parser import Parser
from src.parser.tree_layout import (
    MIN_NODE_WIDTH,
    NODE_HEIGHT,
    ROW_HEIGHT,
    TreeLayoutResult,
    layout_source,
    layout_tree,
    node_width,
)

FACTORIAL = """
{ Sample program in TINY language - computes factorial }
read x;
if 0 < x then
  fact := 1;
  repeat
    fact := fact * x;
    x := x - 1
  until x = 0;
  write fact
end
"""


def _layout(source: str) -> TreeLayoutResult:
    return layout_tree(Parser(scan_tiny_source(source)).parse())


def _by_label(layout, label, value=None):
    return [
        pn for pn in layout.nodes
        if pn.node.label == label and (value is None or pn.node.value == value)
    ]


class TestFactorialLayout(unittest.TestCase):
    """Figure 3.9: same counts as the hand-built fixture in test_tree_canvas.py."""

    def setUp(self):
        self.layout = _layout(FACTORIAL)

    def test_counts_match_figure_3_9(self):
        stmts = [pn for pn in self.layout.nodes if pn.node.is_statement]
        exprs = [pn for pn in self.layout.nodes if pn.node.is_expression]
        self.assertEqual(len(self.layout.nodes), 21)
        self.assertEqual(len(stmts), 7)
        self.assertEqual(len(exprs), 14)
        self.assertEqual(len(self.layout.sibling_edges), 4)
        self.assertEqual(len(self.layout.child_edges), 16)

    def test_top_level_statements_share_first_row(self):
        read, = _by_label(self.layout, "read", "x")
        if_node, = _by_label(self.layout, "if")
        self.assertEqual(read.y, if_node.y)
        self.assertLess(read.x, if_node.x)
        self.assertIn((read, if_node), self.layout.sibling_edges)

    def test_then_body_is_one_row_below_if(self):
        if_node, = _by_label(self.layout, "if")
        repeat, = _by_label(self.layout, "repeat")
        write, = _by_label(self.layout, "write")
        self.assertEqual(repeat.y, if_node.y + ROW_HEIGHT)
        self.assertEqual(repeat.y, write.y)
        self.assertLess(repeat.x, write.x)

    def test_if_connects_to_condition_and_first_body_statement(self):
        if_node, = _by_label(self.layout, "if")
        targets = [c.node for p, c in self.layout.child_edges if p is if_node]
        self.assertEqual([(n.label, n.value) for n in targets],
                         [("op", "<"), ("assign", "fact")])

    def test_children_are_below_parents(self):
        for parent, child in self.layout.child_edges:
            self.assertGreater(child.y, parent.y)
            self.assertEqual(child.depth, parent.depth + 1)

    def test_sibling_edges_stay_on_one_row_left_to_right(self):
        for left, right in self.layout.sibling_edges:
            self.assertEqual(left.y, right.y)
            self.assertLess(left.right, right.left)

    def test_no_overlap_within_a_row(self):
        rows = {}
        for pn in self.layout.nodes:
            rows.setdefault(pn.y, []).append(pn)
        for row in rows.values():
            row.sort(key=lambda pn: pn.x)
            for a, b in zip(row, row[1:]):
                self.assertLessEqual(a.right, b.left,
                                     f"{a.node!r} overlaps {b.node!r}")

    def test_operator_children_are_left_then_right(self):
        for op in _by_label(self.layout, "op"):
            kids = [c for p, c in self.layout.child_edges if p is op]
            self.assertEqual(len(kids), 2)
            self.assertLess(kids[0].x, op.x)
            self.assertGreater(kids[1].x, op.x)

    def test_totals_cover_every_node(self):
        self.assertGreater(self.layout.total_width, 0)
        for pn in self.layout.nodes:
            self.assertGreaterEqual(pn.left, 0)
            self.assertGreaterEqual(pn.top, 0)
            self.assertLessEqual(pn.right, self.layout.total_width)
            self.assertLessEqual(pn.bottom, self.layout.total_height)
        deepest = max(pn.depth for pn in self.layout.nodes)
        self.assertEqual(deepest, 4)

    def test_every_node_appears_once(self):
        ids = [id(pn.node) for pn in self.layout.nodes]
        self.assertEqual(len(ids), len(set(ids)))
        root = Parser(scan_tiny_source(FACTORIAL)).parse()
        self.assertEqual(len(layout_tree(root).nodes), len(list(root.walk())))


class TestEdgeCases(unittest.TestCase):
    def test_none_gives_empty_layout(self):
        layout = layout_tree(None)
        self.assertTrue(layout.is_empty)
        self.assertEqual(layout.child_edges, [])
        self.assertEqual(layout.sibling_edges, [])
        self.assertEqual(layout.total_width, 0.0)

    def test_single_node(self):
        layout = layout_tree(make_statement("read", "x"))
        self.assertEqual(len(layout.nodes), 1)
        pn = layout.nodes[0]
        self.assertEqual(pn.width, MIN_NODE_WIDTH)
        self.assertEqual(pn.height, NODE_HEIGHT)
        self.assertEqual(layout.total_width, pn.right)

    def test_if_else_has_three_children(self):
        layout = _layout("if x then write 1 else write 2 end")
        if_node, = _by_label(layout, "if")
        kids = [c for p, c in layout.child_edges if p is if_node]
        self.assertEqual(len(kids), 3)
        self.assertTrue(kids[0].x < kids[1].x < kids[2].x)

    def test_parent_centred_over_its_children(self):
        layout = _layout("write 1 + 2")
        plus, = _by_label(layout, "op", "+")
        kids = [c for p, c in layout.child_edges if p is plus]
        self.assertAlmostEqual(plus.x, (kids[0].x + kids[1].x) / 2.0)

    def test_long_labels_widen_the_node(self):
        long_node = make_expression("id", "averyveryverylongname")
        self.assertGreater(node_width(long_node), MIN_NODE_WIDTH)
        layout = layout_tree(make_statement("write").add_child(long_node))
        self.assertEqual(layout.nodes[1].width, node_width(long_node))

    def test_wide_subtrees_push_siblings_apart(self):
        layout = _layout("write (1 + 2) * (3 + 4); read y")
        write, = _by_label(layout, "write")
        read, = _by_label(layout, "read", "y")
        rightmost_under_write = max(
            pn.right for pn in layout.nodes
            if pn is not write and pn is not read
        )
        self.assertLess(rightmost_under_write, read.left)

    def test_layout_source_helper(self):
        self.assertEqual(len(layout_source(FACTORIAL).nodes), 21)


if __name__ == "__main__":
    unittest.main()
