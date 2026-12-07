"""
Unit & smoke tests for Member 5's TreeCanvas widget (src/gui/tree_canvas.py).
"""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
import tempfile
import tkinter as tk
from typing import Optional
import unittest

from src.gui.tree_canvas import MAX_ZOOM, MIN_ZOOM, TreeCanvas


class _DummyNodeKind(Enum):
    STATEMENT = "statement"
    EXPRESSION = "expression"


@dataclass
class _TestTreeNode:
    kind: _DummyNodeKind
    label: str
    value: Optional[str] = None

    @property
    def display_text(self) -> str:
        return f"{self.label}\n({self.value})" if self.value is not None else self.label


@dataclass
class _TestPositionedNode:
    node: _TestTreeNode
    x: float
    y: float
    width: float = 84.0
    height: float = 46.0


@dataclass
class _TestLayoutResult:
    nodes: list[_TestPositionedNode]
    child_edges: list[tuple[_TestPositionedNode, _TestPositionedNode]]
    sibling_edges: list[tuple[_TestPositionedNode, _TestPositionedNode]]
    total_width: float
    total_height: float


def _build_figure_3_9_layout() -> _TestLayoutResult:
    """Fixture matching Figure 3.9 (Factorial Program) from the project PDF."""
    S = _DummyNodeKind.STATEMENT
    E = _DummyNodeKind.EXPRESSION

    n_read = _TestPositionedNode(_TestTreeNode(S, "read", "x"), 110, 40)
    n_if = _TestPositionedNode(_TestTreeNode(S, "if"), 310, 40)

    n_lt = _TestPositionedNode(_TestTreeNode(E, "op", "<"), 140, 130)
    n_assign1 = _TestPositionedNode(_TestTreeNode(S, "assign", "fact"), 310, 130)
    n_repeat = _TestPositionedNode(_TestTreeNode(S, "repeat"), 670, 130)
    n_write = _TestPositionedNode(_TestTreeNode(S, "write"), 965, 130)

    n_const0_a = _TestPositionedNode(_TestTreeNode(E, "const", "0"), 80, 225)
    n_id_x_a = _TestPositionedNode(_TestTreeNode(E, "id", "x"), 195, 225)
    n_const1_a = _TestPositionedNode(_TestTreeNode(E, "const", "1"), 310, 225)
    n_assign2 = _TestPositionedNode(_TestTreeNode(S, "assign", "fact"), 440, 225)
    n_assign3 = _TestPositionedNode(_TestTreeNode(S, "assign", "x"), 670, 225)
    n_eq = _TestPositionedNode(_TestTreeNode(E, "op", "="), 840, 225)
    n_id_fact_w = _TestPositionedNode(_TestTreeNode(E, "id", "fact"), 965, 225)

    n_mul = _TestPositionedNode(_TestTreeNode(E, "op", "*"), 440, 320)
    n_sub = _TestPositionedNode(_TestTreeNode(E, "op", "-"), 670, 320)
    n_id_x_eq = _TestPositionedNode(_TestTreeNode(E, "id", "x"), 785, 320)
    n_const0_b = _TestPositionedNode(_TestTreeNode(E, "const", "0"), 895, 320)

    n_id_fact_m = _TestPositionedNode(_TestTreeNode(E, "id", "fact"), 385, 415)
    n_id_x_m = _TestPositionedNode(_TestTreeNode(E, "id", "x"), 495, 415)
    n_id_x_s = _TestPositionedNode(_TestTreeNode(E, "id", "x"), 615, 415)
    n_const1_b = _TestPositionedNode(_TestTreeNode(E, "const", "1"), 725, 415)

    nodes = [
        n_read, n_if,
        n_lt, n_assign1, n_repeat, n_write,
        n_const0_a, n_id_x_a, n_const1_a, n_assign2, n_assign3, n_eq, n_id_fact_w,
        n_mul, n_sub, n_id_x_eq, n_const0_b,
        n_id_fact_m, n_id_x_m, n_id_x_s, n_const1_b,
    ]
    sibling_edges = [
        (n_read, n_if),
        (n_assign1, n_repeat),
        (n_repeat, n_write),
        (n_assign2, n_assign3),
    ]
    child_edges = [
        (n_if, n_lt), (n_if, n_assign1),
        (n_lt, n_const0_a), (n_lt, n_id_x_a),
        (n_assign1, n_const1_a),
        (n_repeat, n_assign2), (n_repeat, n_eq),
        (n_write, n_id_fact_w),
        (n_assign2, n_mul), (n_assign3, n_sub),
        (n_eq, n_id_x_eq), (n_eq, n_const0_b),
        (n_mul, n_id_fact_m), (n_mul, n_id_x_m),
        (n_sub, n_id_x_s), (n_sub, n_const1_b),
    ]
    return _TestLayoutResult(
        nodes=nodes,
        child_edges=child_edges,
        sibling_edges=sibling_edges,
        total_width=1040.0,
        total_height=470.0,
    )


class TestTreeCanvas(unittest.TestCase):
    def setUp(self) -> None:
        self.root = tk.Tk()
        self.root.withdraw()
        self.widget = TreeCanvas(self.root)
        self.widget.pack(fill=tk.BOTH, expand=True)
        self.root.update_idletasks()

    def tearDown(self) -> None:
        self.root.destroy()

    def test_initial_placeholder_shown(self) -> None:
        placeholders = self.widget.canvas.find_withtag("placeholder")
        self.assertEqual(len(placeholders), 1)
        self.assertEqual(len(self.widget.canvas.find_withtag("node")), 0)

    def test_render_figure_3_9_counts(self) -> None:
        self.widget.render(_build_figure_3_9_layout())

        self.assertEqual(len(self.widget.canvas.find_withtag("placeholder")), 0)
        self.assertEqual(len(self.widget.canvas.find_withtag("stmt_node")), 7)
        self.assertEqual(len(self.widget.canvas.find_withtag("expr_node")), 14)
        self.assertEqual(len(self.widget.canvas.find_withtag("node_text")), 21)
        self.assertEqual(len(self.widget.canvas.find_withtag("sibling_edge")), 4)
        self.assertEqual(len(self.widget.canvas.find_withtag("child_edge")), 16)

    def test_clear_and_render_none(self) -> None:
        self.widget.render(_build_figure_3_9_layout())
        self.widget.clear("Custom empty message")
        self.assertEqual(len(self.widget.canvas.find_withtag("node")), 0)
        self.assertEqual(len(self.widget.canvas.find_withtag("placeholder")), 1)

        self.widget.render(None)
        self.assertEqual(len(self.widget.canvas.find_withtag("placeholder")), 1)

    def test_zoom_and_clamping(self) -> None:
        self.widget.render(_build_figure_3_9_layout())
        self.assertEqual(self.widget._zoom_var.get(), "100%")

        self.widget.zoom_in()
        self.assertGreater(self.widget._scale, 1.0)

        self.widget.set_zoom(99.0)
        self.assertAlmostEqual(self.widget._scale, MAX_ZOOM)

        self.widget.set_zoom(0.01)
        self.assertAlmostEqual(self.widget._scale, MIN_ZOOM)

        self.widget.reset_view()
        self.assertAlmostEqual(self.widget._scale, 1.0)
        self.assertEqual(self.widget._zoom_var.get(), "100%")

    def test_theme_switching(self) -> None:
        self.assertEqual(self.widget.theme, "dark")
        self.widget.render(_build_figure_3_9_layout())

        self.widget.toggle_theme()
        self.assertEqual(self.widget.theme, "light")
        self.assertEqual(self.widget.canvas.cget("bg"), "#FAFAFA")

        self.widget.set_theme("dark")
        self.assertEqual(self.widget.theme, "dark")
        self.assertEqual(self.widget.canvas.cget("bg"), "#1E1E2E")

        with self.assertRaises(ValueError):
            self.widget.set_theme("invalid")

    def test_export_postscript(self) -> None:
        self.widget.render(_build_figure_3_9_layout())
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "tree.ps"
            saved = self.widget.export_postscript(str(out_path))
            self.assertEqual(saved, str(out_path))
            self.assertTrue(out_path.exists())
            self.assertGreater(out_path.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
