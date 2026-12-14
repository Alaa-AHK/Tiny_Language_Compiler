"""
Unit & smoke tests for Member 6's TinyCompilerApp GUI (src/gui/app.py).
"""

import tkinter as tk
import unittest

from src.gui.app import TinyCompilerApp


class TestTinyCompilerApp(unittest.TestCase):
    def setUp(self) -> None:
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = TinyCompilerApp(self.root)
        self.root.update_idletasks()

    def tearDown(self) -> None:
        self.root.destroy()

    def test_initial_factorial_sample_accepted(self) -> None:
        self.assertEqual(self.app.chip_status.cget("text"), "ACCEPTED")
        self.assertIsNotNone(self.app.current_tree)
        self.assertIsNotNone(self.app.current_layout)
        self.assertEqual(len(self.app.current_layout.nodes), 21)
        self.assertEqual(len(self.app.tree_canvas.canvas.find_withtag("node")), 21)

    def test_syntax_error_is_rejected_and_clears_canvas(self) -> None:
        self.app.input_mode_var.set("source")
        self.app._on_input_mode_changed()
        self.app.editor.set_text("if x then write x")
        self.app.run_pipeline()

        self.assertEqual(self.app.chip_status.cget("text"), "REJECTED")
        self.assertIsNone(self.app.current_tree)
        self.assertEqual(len(self.app.tree_canvas.canvas.find_withtag("node")), 0)
        self.assertEqual(len(self.app.tree_canvas.canvas.find_withtag("placeholder")), 1)

    def test_lexical_error_flags_error(self) -> None:
        self.app.input_mode_var.set("source")
        self.app._on_input_mode_changed()
        self.app.editor.set_text("x := 5 @ 3")
        self.app.run_pipeline()

        self.assertEqual(self.app.chip_status.cget("text"), "LEXICAL ERROR")
        self.assertIsNone(self.app.current_tree)
        self.assertGreater(len(self.app.current_tokens), 0)

    def test_token_list_mode_accepts_spec_casing_and_uppercase(self) -> None:
        self.app.input_mode_var.set("tokens")
        self.app._on_input_mode_changed()
        self.app.strict_uppercase_var.set(False)
        self.app.editor.set_text("read, READ\nx, Identifier\n;, SEMICOLON\nwrite, WRITE\n4, number")
        self.app.run_pipeline()

        self.assertEqual(self.app.chip_status.cget("text"), "ACCEPTED")
        self.assertEqual(len(self.app.current_tokens), 5)
        self.assertEqual(len(self.app.current_layout.nodes), 3)

    def test_clear_resets_state(self) -> None:
        self.app.clear_all()
        self.assertEqual(self.app.editor.get_text(), "")
        self.assertEqual(self.app.current_tokens, [])
        self.assertIsNone(self.app.current_tree)
        self.assertEqual(self.app.chip_status.cget("text"), "READY")
        self.assertEqual(len(self.app.tree_canvas.canvas.find_withtag("node")), 0)


if __name__ == "__main__":
    unittest.main()
