"""
===================================================================================
FILE: src/gui/app.py
===================================================================================
Member 6 — Main Desktop GUI Application (TINY Language Compiler)

Integrates the Scanner, Token Loader, Recursive-Descent Parser, Tree Layout Engine,
and TreeCanvas Renderer into a cohesive Tkinter desktop application.

Modes supported:
  1. TINY Source Code Mode: Edit/open `.tiny` code -> Scan -> Parse -> Render Tree
  2. Token List Mode:       Edit/open `value, type` tokens -> Parse -> Render Tree

Entry points:
  - launch_gui()
  - python -m src.gui.app
  - python main.py
===================================================================================
"""

from __future__ import annotations

from pathlib import Path
import re
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List, Optional

# Ensure project root is importable when running `python src/gui/app.py` directly.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.gui.tree_canvas import TreeCanvas
from src.io.file_handler import (
    normalize_source_input,
    read_source_file,
    write_token_file,
)
from src.io.token_loader import TokenInputError, load_tokens_from_text
from src.parser.ast_nodes import ParserError, TreeNode
from src.parser.expressions import format_tree_text
from src.parser.parser import Parser
from src.parser.tree_layout import TreeLayoutResult, layout_tree
from src.scanner.scanner import Scanner
from src.scanner.tokens import Token, TokenType


THEME: Dict[str, str] = {
    "bg": "#11111B",
    "panel_bg": "#181825",
    "surface": "#1E1E2E",
    "header_bg": "#0B0B14",
    "header_fg": "#F8FAFC",
    "header_sub": "#A78BFA",
    "fg": "#E2E8F0",
    "fg_sub": "#94A3B8",
    "border": "#313244",
    "editor_bg": "#181825",
    "editor_fg": "#E2E8F0",
    "gutter_bg": "#11111B",
    "gutter_fg": "#64748B",
    "cursor": "#C084FC",
    "select_bg": "#3B2D66",
    "tree_bg": "#181825",
    "tree_row_even": "#181825",
    "tree_row_odd": "#1E1E2E",
    "tree_fg": "#E2E8F0",
    "tree_header_bg": "#11111B",
    "tree_header_fg": "#C4B5FD",
    "tree_select_bg": "#5B21B6",
    "tree_select_fg": "#FFFFFF",
    "error_bg": "#3B1219",
    "error_fg": "#FCA5A5",
    "primary_accent": "#7C3AED",
    "primary_accent_hover": "#6D28D9",
    "btn_sec_bg": "#252538",
    "btn_sec_fg": "#E2E8F0",
    "btn_sec_hover": "#313244",
    "badge_ok_bg": "#064E3B",
    "badge_ok_fg": "#6EE7B7",
    "badge_err_bg": "#450A0A",
    "badge_err_fg": "#FCA5A5",
    "badge_neutral_bg": "#2E1065",
    "badge_neutral_fg": "#DDD6FE",
    "badge_info_bg": "#1E293B",
    "badge_info_fg": "#93C5FD",
    "syntax_keyword": "#C084FC",
    "syntax_comment": "#64748B",
    "syntax_number": "#F59E0B",
    "syntax_assign": "#FF2E93",
    "syntax_symbol": "#38BDF8",
    "syntax_error": "#F87171",
    "token_glow_bg": "#5B21B6",
    "token_glow_fg": "#FFFFFF",
    "error_line_bg": "#3B1219",
}

KEYWORD_TYPES = frozenset({
    TokenType.IF,
    TokenType.THEN,
    TokenType.ELSE,
    TokenType.END,
    TokenType.REPEAT,
    TokenType.UNTIL,
    TokenType.READ,
    TokenType.WRITE,
})

BUILTIN_SAMPLES: Dict[str, tuple[str, str]] = {
    "Factorial (Figure 3.9)": (
        "source",
        (
            "{ Sample program in TINY language - computes factorial }\n"
            "read x;\n"
            "if 0 < x then\n"
            "  fact := 1;\n"
            "  repeat\n"
            "    fact := fact * x;\n"
            "    x := x - 1\n"
            "  until x = 0;\n"
            "  write fact\n"
            "end\n"
        ),
    ),
    "Full Specification Test": ("file", "sample_test.tiny"),
    "If-Then-Else Statement": (
        "source",
        (
            "read x;\n"
            "if 0 < x then\n"
            "  write x\n"
            "else\n"
            "  write 0\n"
            "end\n"
        ),
    ),
    "Precedence: 1 + 2 * 3": ("source", "write 1 + 2 * 3\n"),
    "Lexical Error Sample": ("file", "sample_errors.tiny"),
    "Syntax Error (Missing 'end')": (
        "source",
        "read x;\nif 0 < x then\n  write x\n",
    ),
    "Token List Sample": (
        "tokens",
        (
            "read, READ\n"
            "x, IDENTIFIER\n"
            ";, SEMICOLON\n"
            "write, WRITE\n"
            "x, IDENTIFIER\n"
            "+, PLUS\n"
            "2, NUMBER\n"
            "*, MULT\n"
            "3, NUMBER\n"
        ),
    ),
}


class LineNumberedEditor(ttk.Frame):
    """Code/token editor with synchronized line-number gutter and TINY syntax coloring."""

    def __init__(self, parent: tk.Misc, theme: Dict[str, str], on_cursor_move=None):
        super().__init__(parent)
        self.theme = theme
        self.on_cursor_move = on_cursor_move
        self._syntax_enabled = True

        self.gutter = tk.Text(
            self,
            width=4,
            padx=6,
            pady=8,
            takefocus=0,
            border=0,
            background=theme["gutter_bg"],
            foreground=theme["gutter_fg"],
            state="disabled",
            wrap="none",
            font=("Consolas", 11),
        )
        self.gutter.pack(side=tk.LEFT, fill=tk.Y)

        self.text = tk.Text(
            self,
            wrap="none",
            undo=True,
            font=("Consolas", 11),
            padx=10,
            pady=8,
            border=0,
            background=theme["editor_bg"],
            foreground=theme["editor_fg"],
            insertbackground=theme["cursor"],
            selectbackground=theme["select_bg"],
        )
        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.vsb = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self._on_vsb)
        self.vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.text.configure(yscrollcommand=self._on_text_scroll)

        self._setup_tags()
        self.text.bind("<KeyRelease>", self._on_user_action)
        self.text.bind("<ButtonRelease-1>", self._on_user_action)
        self.text.bind("<MouseWheel>", lambda _e: self.after_idle(self._sync_gutter))
        self.text.bind("<<Modified>>", self._on_modified)
        self.update_line_numbers()

    def _setup_tags(self) -> None:
        t = self.theme
        self.text.tag_configure("syntax_keyword", foreground=t["syntax_keyword"], font=("Consolas", 11, "bold"))
        self.text.tag_configure("syntax_comment", foreground=t["syntax_comment"], font=("Consolas", 11, "italic"))
        self.text.tag_configure("syntax_number", foreground=t["syntax_number"], font=("Consolas", 11))
        self.text.tag_configure("syntax_assign", foreground=t["syntax_assign"], font=("Consolas", 11, "bold"))
        self.text.tag_configure("syntax_symbol", foreground=t["syntax_symbol"], font=("Consolas", 11))
        self.text.tag_configure("syntax_error", foreground=t["syntax_error"], font=("Consolas", 11, "bold", "underline"))
        self.text.tag_configure("token_glow", background=t["token_glow_bg"], foreground=t["token_glow_fg"], font=("Consolas", 11, "bold"))
        self.text.tag_configure("error_line", background=t["error_line_bg"])
        self.text.tag_lower("error_line")

    def set_syntax_highlighting(self, enabled: bool) -> None:
        self._syntax_enabled = enabled
        self.highlight_syntax()

    def _on_vsb(self, *args) -> None:
        self.text.yview(*args)
        self.gutter.yview(*args)

    def _on_text_scroll(self, *args) -> None:
        self.vsb.set(*args)
        self.gutter.yview_moveto(args[0])

    def _sync_gutter(self) -> None:
        self.gutter.yview_moveto(self.text.yview()[0])

    def _on_modified(self, _event=None) -> None:
        if self.text.edit_modified():
            self.update_line_numbers()
            self.highlight_syntax()
            self.text.edit_modified(False)

    def _on_user_action(self, _event=None) -> None:
        self.update_line_numbers()
        if self.on_cursor_move:
            row, col = self.text.index(tk.INSERT).split(".")
            self.on_cursor_move(int(row), int(col) + 1)

    def update_line_numbers(self) -> None:
        line_count = int(self.text.index("end-1c").split(".")[0])
        lines_text = "\n".join(str(i) for i in range(1, line_count + 1))
        self.gutter.config(state="normal")
        self.gutter.delete("1.0", tk.END)
        self.gutter.insert("1.0", lines_text)
        self.gutter.config(state="disabled")
        self._sync_gutter()

    def highlight_syntax(self) -> None:
        tags = ("syntax_keyword", "syntax_comment", "syntax_number", "syntax_assign", "syntax_symbol", "syntax_error")
        for tag in tags:
            self.text.tag_remove(tag, "1.0", tk.END)

        content = self.get_text()
        if not content or not self._syntax_enabled:
            return

        for m in re.finditer(r"\{[^}]*\}", content, flags=re.DOTALL):
            self.text.tag_add("syntax_comment", f"1.0+{m.start()}c", f"1.0+{m.end()}c")

        for m in re.finditer(r"\{[^}]*$", content, flags=re.DOTALL):
            if "}" not in m.group(0):
                self.text.tag_add("syntax_error", f"1.0+{m.start()}c", f"1.0+{m.end()}c")

        for m in re.finditer(r"\b(if|then|else|end|repeat|until|read|write)\b", content):
            start = f"1.0+{m.start()}c"
            if "syntax_comment" not in self.text.tag_names(start):
                self.text.tag_add("syntax_keyword", start, f"1.0+{m.end()}c")

        for m in re.finditer(r"\b\d+\b", content):
            start = f"1.0+{m.start()}c"
            if "syntax_comment" not in self.text.tag_names(start):
                self.text.tag_add("syntax_number", start, f"1.0+{m.end()}c")

        for m in re.finditer(r":=", content):
            start = f"1.0+{m.start()}c"
            if "syntax_comment" not in self.text.tag_names(start):
                self.text.tag_add("syntax_assign", start, f"1.0+{m.end()}c")

        for m in re.finditer(r"[;<=+\-*/()]", content):
            start = f"1.0+{m.start()}c"
            if "syntax_comment" not in self.text.tag_names(start):
                self.text.tag_add("syntax_symbol", start, f"1.0+{m.end()}c")

    def clear_highlights(self) -> None:
        self.text.tag_remove("token_glow", "1.0", tk.END)
        self.text.tag_remove("error_line", "1.0", tk.END)

    def highlight_token_at(self, line: int, col: int, length: int) -> None:
        self.text.tag_remove("token_glow", "1.0", tk.END)
        start_idx = f"{max(1, line)}.{max(0, col - 1)}"
        end_idx = f"{max(1, line)}.{max(0, col - 1 + max(1, length))}"
        self.text.tag_add("token_glow", start_idx, end_idx)
        self.text.mark_set(tk.INSERT, start_idx)
        self.text.see(start_idx)

    def highlight_error_line(self, line: int, col: int = 1) -> None:
        self.text.tag_remove("error_line", "1.0", tk.END)
        safe_line = max(1, line)
        self.text.tag_add("error_line", f"{safe_line}.0", f"{safe_line}.0 lineend +1c")
        target = f"{safe_line}.{max(0, col - 1)}"
        self.text.mark_set(tk.INSERT, target)
        self.text.see(target)

    def get_text(self) -> str:
        return self.text.get("1.0", "end-1c")

    def set_text(self, content: str) -> None:
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", normalize_source_input(content))
        self.clear_highlights()
        self.update_line_numbers()
        self.highlight_syntax()

    def clear(self) -> None:
        self.text.delete("1.0", tk.END)
        self.clear_highlights()
        self.update_line_numbers()
        self.highlight_syntax()

    def line_count(self) -> int:
        return int(self.text.index("end-1c").split(".")[0])


class TinyCompilerApp:
    """
    Main Tkinter desktop application for the TINY Scanner & Parser.

    Provides:
      - TINY Source Code & Token List input modes
      - Interactive Syntax Tree canvas (via `TreeCanvas`)
      - Filterable Token Table with editor jump-to-token
      - Indented Text Tree & Diagnostics tab
      - Open / Save Tokens / Export Tree (.ps) / Built-in Samples
    """

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("TINY Language Compiler — Scanner & Syntax Tree Parser")
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        init_w = min(1180, max(900, int(screen_w * 0.90)))
        init_h = min(760, max(580, int(screen_h * 0.86)))
        self.root.geometry(f"{init_w}x{init_h}")
        self.root.minsize(880, 560)

        self.theme = THEME
        self.input_mode_var = tk.StringVar(value="source")
        self.strict_uppercase_var = tk.BooleanVar(value=False)
        self.search_var = tk.StringVar()
        self.active_category_filter = "All"
        self.search_filter_query = ""

        self.current_tokens: List[Token] = []
        self.current_tree: Optional[TreeNode] = None
        self.current_layout: Optional[TreeLayoutResult] = None
        self.current_file_path: Optional[str] = None

        self._setup_ttk_styles()
        self._build_header()
        self._build_toolbar()
        self._build_main_pane()
        self._build_status_bar()
        self._bind_shortcuts()

        self.load_sample_by_name("Factorial (Figure 3.9)")

    # -------------------------------------------------------------------------
    # Styling & Layout Construction
    # -------------------------------------------------------------------------

    def _setup_ttk_styles(self) -> None:
        t = self.theme
        self.root.configure(bg=t["bg"])
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("TNotebook", background=t["panel_bg"], borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            background=t["btn_sec_bg"],
            foreground=t["fg_sub"],
            padding=(12, 6),
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", t["primary_accent"]), ("active", t["btn_sec_hover"])],
            foreground=[("selected", "#FFFFFF"), ("active", t["fg"])],
        )
        style.configure(
            "Treeview",
            font=("Segoe UI", 9),
            rowheight=25,
            background=t["tree_bg"],
            foreground=t["tree_fg"],
            fieldbackground=t["tree_bg"],
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 9, "bold"),
            background=t["tree_header_bg"],
            foreground=t["tree_header_fg"],
            relief=tk.FLAT,
        )
        style.map("Treeview.Heading", background=[("active", t["border"])])
        style.map(
            "Treeview",
            background=[("selected", t["tree_select_bg"])],
            foreground=[("selected", t["tree_select_fg"])],
        )

    def _make_sec_btn(self, parent: tk.Misc, text: str, command) -> tk.Button:
        t = self.theme
        return tk.Button(
            parent,
            text=text,
            font=("Segoe UI", 9),
            bg=t["btn_sec_bg"],
            fg=t["btn_sec_fg"],
            activebackground=t["btn_sec_hover"],
            activeforeground="#FFFFFF",
            relief=tk.FLAT,
            padx=10,
            pady=5,
            cursor="hand2",
            command=command,
        )

    def _build_header(self) -> None:
        t = self.theme
        self.header_frame = tk.Frame(self.root, bg=t["header_bg"], padx=16, pady=10)
        self.header_frame.pack(side=tk.TOP, fill=tk.X)

        left_brand = tk.Frame(self.header_frame, bg=t["header_bg"])
        left_brand.pack(side=tk.LEFT)

        tk.Label(
            left_brand,
            text="TINY Language Compiler",
            font=("Segoe UI", 15, "bold"),
            bg=t["header_bg"],
            fg=t["header_fg"],
        ).pack(side=tk.LEFT)

        tk.Label(
            left_brand,
            text="Scanner & Parser",
            font=("Segoe UI", 8, "bold"),
            bg=t["badge_neutral_bg"],
            fg=t["badge_neutral_fg"],
            padx=7,
            pady=2,
        ).pack(side=tk.LEFT, padx=8)

        stats = tk.Frame(self.header_frame, bg=t["header_bg"])
        stats.pack(side=tk.RIGHT)

        self.chip_status = self._make_chip(stats, "READY", t["badge_neutral_bg"], t["badge_neutral_fg"])
        self.chip_tokens = self._make_chip(stats, "0 Tokens", t["badge_info_bg"], t["badge_info_fg"])
        self.chip_nodes = self._make_chip(stats, "0 Nodes", t["badge_neutral_bg"], t["badge_neutral_fg"])
        self.chip_lines = self._make_chip(stats, "1 Lines", t["badge_info_bg"], t["badge_info_fg"])

    def _make_chip(self, parent: tk.Misc, text: str, bg: str, fg: str) -> tk.Label:
        chip = tk.Label(
            parent,
            text=text,
            font=("Segoe UI", 8, "bold"),
            bg=bg,
            fg=fg,
            padx=8,
            pady=3,
        )
        chip.pack(side=tk.LEFT, padx=3)
        return chip

    def _build_toolbar(self) -> None:
        t = self.theme
        self.toolbar = tk.Frame(self.root, bg=t["panel_bg"], padx=12, pady=7)
        self.toolbar.pack(side=tk.TOP, fill=tk.X)

        self.btn_run = tk.Button(
            self.toolbar,
            text="Scan & Parse (F5)",
            font=("Segoe UI", 9, "bold"),
            bg=t["primary_accent"],
            fg="#FFFFFF",
            activebackground=t["primary_accent_hover"],
            activeforeground="#FFFFFF",
            relief=tk.FLAT,
            padx=12,
            pady=5,
            cursor="hand2",
            command=self.run_pipeline,
        )
        self.btn_run.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_open = self._make_sec_btn(self.toolbar, "Open", self.open_file)
        self.btn_open.pack(side=tk.LEFT, padx=3)

        self.btn_save_tokens = self._make_sec_btn(self.toolbar, "Save Tokens", self.save_tokens)
        self.btn_save_tokens.pack(side=tk.LEFT, padx=3)

        self.btn_export_tree = self._make_sec_btn(self.toolbar, "Export Tree", self.export_tree)
        self.btn_export_tree.pack(side=tk.LEFT, padx=3)

        self.btn_clear = self._make_sec_btn(self.toolbar, "Clear", self.clear_all)
        self.btn_clear.pack(side=tk.LEFT, padx=3)

        # Sample picker on the right
        self.btn_load_sample = self._make_sec_btn(self.toolbar, "Load", self.load_selected_sample)
        self.btn_load_sample.pack(side=tk.RIGHT, padx=(4, 0))

        self.sample_combo = ttk.Combobox(
            self.toolbar,
            state="readonly",
            values=list(BUILTIN_SAMPLES.keys()),
            width=22,
            font=("Segoe UI", 9),
        )
        self.sample_combo.current(0)
        self.sample_combo.pack(side=tk.RIGHT, padx=4)
        self.sample_combo.bind("<<ComboboxSelected>>", lambda _e: self.load_selected_sample())

        tk.Label(
            self.toolbar,
            text="Sample:",
            font=("Segoe UI", 9),
            bg=t["panel_bg"],
            fg=t["fg_sub"],
        ).pack(side=tk.RIGHT, padx=(8, 2))

    def _build_main_pane(self) -> None:
        t = self.theme
        container = tk.Frame(self.root, bg=t["bg"], padx=12, pady=10)
        container.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.paned = ttk.PanedWindow(container, orient=tk.HORIZONTAL)
        self.paned.pack(fill=tk.BOTH, expand=True)

        # Left pane: Source / Token List Editor
        self.left_card = tk.Frame(self.paned, bg=t["panel_bg"], padx=2, pady=2)
        self.paned.add(self.left_card, weight=4)

        editor_header = tk.Frame(self.left_card, bg=t["panel_bg"], padx=10, pady=6)
        editor_header.pack(side=tk.TOP, fill=tk.X)

        self.editor_title = tk.Label(
            editor_header,
            text="SOURCE CODE (TINY)",
            font=("Segoe UI", 10, "bold"),
            bg=t["panel_bg"],
            fg=t["fg"],
        )
        self.editor_title.pack(side=tk.LEFT)

        self.editor_file_badge = tk.Label(
            editor_header,
            text="Untitled",
            font=("Segoe UI", 8),
            bg=t["border"],
            fg=t["header_sub"],
            padx=8,
            pady=2,
        )
        self.editor_file_badge.pack(side=tk.RIGHT)

        mode_bar = tk.Frame(self.left_card, bg=t["panel_bg"], padx=10, pady=4)
        mode_bar.pack(side=tk.TOP, fill=tk.X)

        tk.Label(
            mode_bar,
            text="Input Mode:",
            font=("Segoe UI", 8),
            bg=t["panel_bg"],
            fg=t["fg_sub"],
        ).pack(side=tk.LEFT, padx=(0, 4))

        for label, value in (("TINY Source", "source"), ("Token List", "tokens")):
            rb = tk.Radiobutton(
                mode_bar,
                text=label,
                variable=self.input_mode_var,
                value=value,
                command=self._on_input_mode_changed,
                bg=t["panel_bg"],
                fg=t["fg"],
                selectcolor=t["primary_accent"],
                activebackground=t["panel_bg"],
                activeforeground=t["fg"],
                indicatoron=False,
                relief=tk.FLAT,
                padx=8,
                pady=2,
                font=("Segoe UI", 8, "bold"),
                cursor="hand2",
            )
            rb.pack(side=tk.LEFT, padx=2)

        self.strict_chk = tk.Checkbutton(
            mode_bar,
            text="Strict UPPERCASE",
            variable=self.strict_uppercase_var,
            bg=t["panel_bg"],
            fg=t["fg_sub"],
            selectcolor=t["surface"],
            activebackground=t["panel_bg"],
            activeforeground=t["fg"],
            font=("Segoe UI", 8),
        )
        self._strict_chk_packed = False

        self.editor = LineNumberedEditor(
            self.left_card,
            theme=t,
            on_cursor_move=self._on_editor_cursor_move,
        )
        self.editor.pack(fill=tk.BOTH, expand=True)

        # Right pane: Notebook (Syntax Tree | Tokens | Text Tree & Diagnostics)
        self.right_card = tk.Frame(self.paned, bg=t["panel_bg"], padx=2, pady=2)
        self.paned.add(self.right_card, weight=7)

        self.notebook = ttk.Notebook(self.right_card)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self._build_tree_tab()
        self._build_tokens_tab()
        self._build_diagnostics_tab()

    def _build_tree_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=self.theme["surface"])
        self.notebook.add(tab, text="Syntax Tree")
        self.tree_canvas = TreeCanvas(tab, theme="dark")
        self.tree_canvas.pack(fill=tk.BOTH, expand=True)

    def _build_tokens_tab(self) -> None:
        t = self.theme
        tab = tk.Frame(self.notebook, bg=t["panel_bg"])
        self.notebook.add(tab, text="Tokens Table")

        header = tk.Frame(tab, bg=t["panel_bg"], padx=10, pady=6)
        header.pack(side=tk.TOP, fill=tk.X)

        tk.Label(
            header,
            text="SCANNED / LOADED TOKENS",
            font=("Segoe UI", 10, "bold"),
            bg=t["panel_bg"],
            fg=t["fg"],
        ).pack(side=tk.LEFT)

        self.search_var.trace_add("write", lambda *_args: self._on_filter_changed())
        search_box = tk.Entry(
            header,
            textvariable=self.search_var,
            font=("Segoe UI", 9),
            bg=t["surface"],
            fg=t["fg"],
            insertbackground=t["cursor"],
            relief=tk.FLAT,
            width=22,
        )
        search_box.pack(side=tk.RIGHT, padx=4)

        tk.Label(
            header,
            text="Filter:",
            font=("Segoe UI", 9),
            bg=t["panel_bg"],
            fg=t["fg_sub"],
        ).pack(side=tk.RIGHT)

        cat_bar = tk.Frame(tab, bg=t["panel_bg"], padx=10, pady=4)
        cat_bar.pack(side=tk.TOP, fill=tk.X)

        self.filter_buttons: Dict[str, tk.Button] = {}
        for cat in ("All", "Keywords", "Identifiers", "Numbers", "Symbols", "Errors"):
            active = cat == "All"
            btn = tk.Button(
                cat_bar,
                text=cat,
                font=("Segoe UI", 8, "bold" if active else "normal"),
                bg=t["primary_accent"] if active else t["btn_sec_bg"],
                fg="#FFFFFF" if active else t["fg_sub"],
                activebackground=t["primary_accent_hover"],
                activeforeground="#FFFFFF",
                relief=tk.FLAT,
                padx=8,
                pady=2,
                cursor="hand2",
                command=lambda c=cat: self._set_category_filter(c),
            )
            btn.pack(side=tk.LEFT, padx=2)
            self.filter_buttons[cat] = btn

        table_frame = tk.Frame(tab, bg=t["panel_bg"])
        table_frame.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        columns = ("index", "value", "type", "category", "line", "col")
        self.token_table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        headings = (
            ("index", "#", 45, tk.CENTER),
            ("value", "Lexeme", 150, tk.W),
            ("type", "Token Type", 130, tk.W),
            ("category", "Category", 100, tk.CENTER),
            ("line", "Line", 55, tk.CENTER),
            ("col", "Col", 55, tk.CENTER),
        )
        for col_id, title, width, anchor in headings:
            self.token_table.heading(col_id, text=title)
            self.token_table.column(col_id, width=width, minwidth=40, anchor=anchor)

        vsb = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.token_table.yview)
        hsb = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=self.token_table.xview)
        self.token_table.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.token_table.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.token_table.bind("<<TreeviewSelect>>", self._on_token_selected)

    def _build_diagnostics_tab(self) -> None:
        t = self.theme
        tab = tk.Frame(self.notebook, bg=t["panel_bg"])
        self.notebook.add(tab, text="Text Tree & Diagnostics")

        frame = tk.Frame(tab, bg=t["panel_bg"], padx=8, pady=8)
        frame.pack(fill=tk.BOTH, expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        self.diag_text = tk.Text(
            frame,
            wrap="word",
            font=("Consolas", 10),
            bg=t["surface"],
            fg=t["fg"],
            border=0,
            padx=12,
            pady=10,
            state="disabled",
        )
        vsb = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self.diag_text.yview)
        self.diag_text.configure(yscrollcommand=vsb.set)
        self.diag_text.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

    def _build_status_bar(self) -> None:
        t = self.theme
        bar = tk.Frame(self.root, bg=t["header_bg"], padx=14, pady=6)
        bar.pack(side=tk.BOTTOM, fill=tk.X)

        self.status_msg = tk.Label(
            bar,
            text="Ready. Enter TINY code or a token list and click Scan & Parse.",
            font=("Segoe UI", 9),
            bg=t["header_bg"],
            fg=t["fg_sub"],
            anchor=tk.W,
        )
        self.status_msg.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.cursor_pos_lbl = tk.Label(
            bar,
            text="Ln 1, Col 1",
            font=("Segoe UI", 9),
            bg=t["header_bg"],
            fg=t["fg_sub"],
            anchor=tk.E,
        )
        self.cursor_pos_lbl.pack(side=tk.RIGHT)

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-o>", lambda _e: self.open_file())
        self.root.bind("<Control-s>", lambda _e: self.save_tokens())
        self.root.bind("<F5>", lambda _e: self.run_pipeline())
        self.root.bind("<Control-Return>", lambda _e: self.run_pipeline())
        self.root.bind("<Control-n>", lambda _e: self.clear_all())

    # -------------------------------------------------------------------------
    # Pipeline: Scan / Load -> Parse -> Layout -> Render
    # -------------------------------------------------------------------------

    def run_pipeline(self) -> None:
        """Execute scanning/loading, parsing, tree layout, and UI updates."""
        self.editor.clear_highlights()
        raw_text = self.editor.get_text()
        line_count = self.editor.line_count()

        if not raw_text.strip():
            self._set_empty_state(line_count, "Input is empty. Enter TINY code or a token list.")
            return

        mode = self.input_mode_var.get()
        tokens, load_error = self._acquire_tokens(raw_text, mode)
        self.current_tokens = tokens
        self._refresh_token_table()

        if load_error is not None:
            self._handle_rejection(
                badge_text="LEXICAL ERROR" if mode == "source" else "INPUT ERROR",
                title="Input / Lexical Error",
                message=load_error[0],
                line=load_error[1],
                col=load_error[2],
                line_count=line_count,
            )
            return

        if not tokens:
            self._set_empty_state(
                line_count,
                "No tokens found (input contains only comments or whitespace).",
            )
            return

        try:
            tree = Parser(tokens).parse()
            layout = layout_tree(tree)
        except ParserError as err:
            self._handle_rejection(
                badge_text="REJECTED",
                title="Syntax Error (Rejected)",
                message=str(err),
                line=err.line,
                col=err.column,
                line_count=line_count,
            )
            return

        self.current_tree = tree
        self.current_layout = layout
        self.tree_canvas.render(layout)
        self._set_diagnostics_text(
            f"STATUS: ACCEPTED\n"
            f"Tokens: {len(tokens)} | Tree Nodes: {len(layout.nodes)}\n"
            f"{'-' * 60}\n\n"
            f"{format_tree_text(tree)}"
        )
        self._update_chips("ACCEPTED", len(tokens), len(layout.nodes), line_count, ok=True)
        self.set_status(
            f"ACCEPTED — Parsed {len(tokens)} token(s) into {len(layout.nodes)} syntax tree node(s)."
        )

    def _acquire_tokens(
        self, raw_text: str, mode: str
    ) -> tuple[List[Token], Optional[tuple[str, int, int]]]:
        """Return `(tokens_without_endfile, error_tuple)` for the active mode."""
        if mode == "tokens":
            try:
                loaded = load_tokens_from_text(
                    raw_text,
                    strict_uppercase=self.strict_uppercase_var.get(),
                )
            except TokenInputError as err:
                return [], (str(err), err.line, 1)
            tokens = [t for t in loaded if t.type is not TokenType.ENDFILE]
            return tokens, None

        tokens = Scanner(raw_text).scan_all()
        errors = [t for t in tokens if t.type is TokenType.ERROR]
        if errors:
            err_tok = errors[0]
            msg = (
                f"Lexical Error at line {err_tok.line}, col {err_tok.column}: "
                f"unrecognized token '{err_tok.value}'"
            )
            return tokens, (msg, err_tok.line, err_tok.column)
        return tokens, None

    def _handle_rejection(
        self,
        badge_text: str,
        title: str,
        message: str,
        line: int,
        col: int,
        line_count: int,
    ) -> None:
        self.current_tree = None
        self.current_layout = None
        self.editor.highlight_error_line(line, col)
        self.tree_canvas.clear(f"{title}\n\n{message}")
        self._set_diagnostics_text(f"STATUS: {badge_text}\n\n{message}")
        self._update_chips(badge_text, len(self.current_tokens), 0, line_count, ok=False)
        self.set_status(message, is_error=True)

    def _set_empty_state(self, line_count: int, msg: str) -> None:
        self.current_tokens = []
        self.current_tree = None
        self.current_layout = None
        self._refresh_token_table()
        self.tree_canvas.clear(msg)
        self._set_diagnostics_text(msg)
        self._update_chips("READY", 0, 0, line_count, ok=None)
        self.set_status(msg)

    # -------------------------------------------------------------------------
    # UI Actions & Helpers
    # -------------------------------------------------------------------------

    def _on_input_mode_changed(self) -> None:
        mode = self.input_mode_var.get()
        if mode == "tokens":
            self.editor_title.config(text="TOKEN LIST (value, type)")
            self.btn_run.config(text="Parse Tokens (F5)")
            self.editor.set_syntax_highlighting(False)
            if not self._strict_chk_packed:
                self.strict_chk.pack(side=tk.LEFT, padx=(6, 0))
                self._strict_chk_packed = True
        else:
            self.editor_title.config(text="SOURCE CODE (TINY)")
            self.btn_run.config(text="Scan & Parse (F5)")
            self.editor.set_syntax_highlighting(True)
            if self._strict_chk_packed:
                self.strict_chk.pack_forget()
                self._strict_chk_packed = False

    def open_file(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Open TINY Source or Token File",
            filetypes=[
                ("TINY & Text Files", "*.tiny;*.txt"),
                ("TINY Source (*.tiny)", "*.tiny"),
                ("Text Files (*.txt)", "*.txt"),
                ("All Files (*.*)", "*.*"),
            ],
        )
        if not file_path:
            return

        try:
            content = read_source_file(file_path)
        except Exception as ex:
            messagebox.showerror("Error Opening File", f"Could not open file:\n{ex}")
            self.set_status(f"Error reading file: {ex}", is_error=True)
            return

        self.current_file_path = file_path
        self.editor_file_badge.config(text=Path(file_path).name)

        # Auto-detect token list files if they end with _tokens.txt
        if Path(file_path).name.lower().endswith("_tokens.txt"):
            self.input_mode_var.set("tokens")
        else:
            self.input_mode_var.set("source")
        self._on_input_mode_changed()

        self.editor.set_text(content)
        self.run_pipeline()

    def save_tokens(self) -> None:
        if not self.current_tokens:
            messagebox.showwarning("No Tokens", "Scan or load valid tokens before saving.")
            return

        initial = "tokens_output.txt"
        if self.current_file_path:
            initial = Path(self.current_file_path).stem + "_tokens.txt"

        output_path = filedialog.asksaveasfilename(
            title="Save Tokens",
            initialfile=initial,
            defaultextension=".txt",
            filetypes=[("Text Files (*.txt)", "*.txt"), ("All Files (*.*)", "*.*")],
        )
        if not output_path:
            return

        try:
            write_token_file(self.current_tokens, output_path, use_spec_casing=True)
        except Exception as ex:
            messagebox.showerror("Save Failed", f"Could not write token file:\n{ex}")
            self.set_status(f"Error saving tokens: {ex}", is_error=True)
            return

        self.set_status(f"Saved {len(self.current_tokens)} tokens to '{Path(output_path).name}'.")

    def export_tree(self) -> None:
        saved = self.tree_canvas.export_postscript()
        if saved:
            self.set_status(f"Exported syntax tree to '{Path(saved).name}'.")

    def clear_all(self) -> None:
        self.editor.clear()
        self.current_file_path = None
        self.editor_file_badge.config(text="Untitled")
        self._set_empty_state(1, "Cleared. Enter TINY code or a token list to parse.")

    def load_selected_sample(self) -> None:
        self.load_sample_by_name(self.sample_combo.get())

    def load_sample_by_name(self, name: str) -> None:
        entry = BUILTIN_SAMPLES.get(name)
        if not entry:
            return

        kind, payload = entry
        if kind == "file":
            sample_path = _PROJECT_ROOT / "samples" / payload
            if not sample_path.exists():
                return
            content = read_source_file(sample_path)
            self.input_mode_var.set("source")
            self.current_file_path = str(sample_path)
            self.editor_file_badge.config(text=sample_path.name)
        else:
            content = payload
            self.input_mode_var.set("tokens" if kind == "tokens" else "source")
            self.current_file_path = None
            self.editor_file_badge.config(text=name)

        self._on_input_mode_changed()
        self.editor.set_text(content)
        self.run_pipeline()

    # -------------------------------------------------------------------------
    # Token Table Filtering & Editor Sync
    # -------------------------------------------------------------------------

    @staticmethod
    def _classify_token(token: Token) -> str:
        if token.type is TokenType.ERROR:
            return "Errors"
        if token.type in KEYWORD_TYPES:
            return "Keywords"
        if token.type is TokenType.IDENTIFIER:
            return "Identifiers"
        if token.type is TokenType.NUMBER:
            return "Numbers"
        return "Symbols"

    def _set_category_filter(self, category: str) -> None:
        t = self.theme
        self.active_category_filter = category
        for cat, btn in self.filter_buttons.items():
            active = cat == category
            btn.config(
                bg=t["primary_accent"] if active else t["btn_sec_bg"],
                fg="#FFFFFF" if active else t["fg_sub"],
                font=("Segoe UI", 8, "bold" if active else "normal"),
            )
        self._refresh_token_table()

    def _on_filter_changed(self) -> None:
        self.search_filter_query = self.search_var.get().strip().lower()
        self._refresh_token_table()

    def _refresh_token_table(self) -> None:
        t = self.theme
        for item in self.token_table.get_children():
            self.token_table.delete(item)

        self.token_table.tag_configure("evenrow", background=t["tree_row_even"], foreground=t["tree_fg"])
        self.token_table.tag_configure("oddrow", background=t["tree_row_odd"], foreground=t["tree_fg"])
        self.token_table.tag_configure(
            "errortoken",
            background=t["error_bg"],
            foreground=t["error_fg"],
            font=("Segoe UI", 9, "bold"),
        )

        visible = 0
        for idx, token in enumerate(self.current_tokens, start=1):
            category = self._classify_token(token)
            if self.active_category_filter != "All" and category != self.active_category_filter:
                continue

            if self.search_filter_query:
                q = self.search_filter_query
                if not (
                    q in token.value.lower()
                    or q in token.display_type.lower()
                    or q in token.type.name.lower()
                    or q in category.lower()
                    or q in str(token.line)
                ):
                    continue

            visible += 1
            is_err = token.type is TokenType.ERROR
            tag = "errortoken" if is_err else ("evenrow" if visible % 2 == 0 else "oddrow")
            cat_label = "ERROR" if is_err else category[:-1]
            self.token_table.insert(
                "",
                tk.END,
                values=(idx, token.value, token.display_type, cat_label, token.line, token.column),
                tags=(tag,),
            )

    def _on_token_selected(self, _event=None) -> None:
        selection = self.token_table.selection()
        if not selection:
            return
        values = self.token_table.item(selection[0], "values")
        if len(values) >= 6:
            lexeme = str(values[1])
            line = int(values[4])
            col = int(values[5])
            if self.input_mode_var.get() == "tokens":
                self.editor.highlight_error_line(line, 1)
            else:
                self.editor.highlight_token_at(line, col, len(lexeme))

    def _on_editor_cursor_move(self, row: int, col: int) -> None:
        self.cursor_pos_lbl.config(text=f"Ln {row}, Col {col}")

    def _set_diagnostics_text(self, text: str) -> None:
        self.diag_text.config(state="normal")
        self.diag_text.delete("1.0", tk.END)
        self.diag_text.insert("1.0", text)
        self.diag_text.config(state="disabled")

    def _update_chips(
        self,
        status_text: str,
        token_count: int,
        node_count: int,
        line_count: int,
        ok: Optional[bool],
    ) -> None:
        t = self.theme
        if ok is True:
            bg, fg = t["badge_ok_bg"], t["badge_ok_fg"]
        elif ok is False:
            bg, fg = t["badge_err_bg"], t["badge_err_fg"]
        else:
            bg, fg = t["badge_neutral_bg"], t["badge_neutral_fg"]

        self.chip_status.config(text=status_text, bg=bg, fg=fg)
        self.chip_tokens.config(text=f"{token_count} Tokens")
        self.chip_nodes.config(text=f"{node_count} Nodes")
        self.chip_lines.config(text=f"{line_count} Lines")

    def set_status(self, message: str, is_error: bool = False) -> None:
        color = self.theme["syntax_error"] if is_error else self.theme["fg_sub"]
        self.status_msg.config(text=message, fg=color)


def launch_gui() -> None:
    """Create the root Tk window and start the TINY Compiler GUI."""
    root = tk.Tk()
    TinyCompilerApp(root)
    root.mainloop()


__all__ = ["TinyCompilerApp", "LineNumberedEditor", "launch_gui"]


if __name__ == "__main__":
    launch_gui()
