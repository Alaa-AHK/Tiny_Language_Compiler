"""
===================================================================================
FILE: src/gui/tree_canvas.py
===================================================================================
Member 5 — Syntax Tree Canvas Renderer

Provides the reusable `TreeCanvas(tk.Frame)` widget that renders a laid-out
TINY syntax tree (`TreeLayoutResult`) on a scrollable, zoomable, pannable
Tkinter Canvas matching Louden's Figure 3.9 visual conventions:
  - Statement nodes  -> Rectangles (e.g., read (x), if, assign (fact), repeat, write)
  - Expression nodes -> Ovals      (e.g., op (<), const (0), id (x))
  - Sibling edges    -> Horizontal lines connecting sibling statements
  - Child edges      -> Downward lines connecting parents to children

Public API (for Member 6 — src/gui/app.py):
  - TreeCanvas(parent, theme="dark")   # Supports "dark" (default) and "light"
  - tree_canvas.render(layout)
  - tree_canvas.clear()
  - tree_canvas.zoom_in() / zoom_out() / set_zoom(scale)
  - tree_canvas.reset_view() / fit_to_view()
  - tree_canvas.set_theme("dark" | "light") / toggle_theme()
  - tree_canvas.export_postscript(file_path=None)
===================================================================================
"""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Optional


# =============================================================================
# Theme Palettes (Dark Default + Light Option for Report Screenshots)
# =============================================================================

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "toolbar_bg": "#181825",
        "toolbar_fg": "#E2E8F0",
        "button_bg": "#313244",
        "button_fg": "#F8FAFC",
        "button_active_bg": "#45475A",
        "separator": "#313244",
        "canvas_bg": "#1E1E2E",
        "canvas_border": "#313244",
        "placeholder_fg": "#94A3B8",
        "stmt_fill": "#4A153B",
        "stmt_outline": "#FF2E93",
        "stmt_text": "#FFE4F2",
        "expr_fill": "#3B2F1E",
        "expr_outline": "#F59E0B",
        "expr_text": "#FEF3C7",
        "edge_color": "#94A3B8",
    },
    "light": {
        "toolbar_bg": "#F1F5F9",
        "toolbar_fg": "#1E293B",
        "button_bg": "#E2E8F0",
        "button_fg": "#0F172A",
        "button_active_bg": "#CBD5E1",
        "separator": "#CBD5E1",
        "canvas_bg": "#FAFAFA",
        "canvas_border": "#CBD5E1",
        "placeholder_fg": "#64748B",
        "stmt_fill": "#FDE8F3",
        "stmt_outline": "#DB2777",
        "stmt_text": "#500724",
        "expr_fill": "#FFF7E6",
        "expr_outline": "#8C6239",
        "expr_text": "#2B2118",
        "edge_color": "#334155",
    },
}

BASE_FONT_FAMILY = "Segoe UI"
BASE_FONT_SIZE = 10
CANVAS_PADDING = 48.0

MIN_ZOOM = 0.25
MAX_ZOOM = 2.50
ZOOM_STEP = 1.15


# =============================================================================
# Duck-Typed Helpers (Works with Member 2 & 4 classes AND standalone demos)
# =============================================================================

def _is_statement_node(node: Any) -> bool:
    """Return True if `node` represents a TINY statement (drawn as a rectangle)."""
    kind = getattr(node, "kind", None)
    if kind is None:
        return True
    raw_value = getattr(kind, "value", kind)
    return str(raw_value).strip().lower() == "statement"


def _get_display_text(node: Any) -> str:
    """Return the label text displayed inside a node shape (Figure 3.9 format)."""
    if hasattr(node, "display_text"):
        return str(node.display_text)
    label = str(getattr(node, "label", ""))
    value = getattr(node, "value", None)
    if value is not None:
        return f"{label}\n({value})"
    return label


# =============================================================================
# TreeCanvas Widget
# =============================================================================

class TreeCanvas(tk.Frame):
    """
    Reusable Tkinter widget for rendering a TINY syntax tree with scrollbars,
    zoom controls, click-drag panning, dark/light theme support, and export.
    """

    def __init__(self, master: tk.Misc, theme: str = "dark", **kwargs: Any) -> None:
        if theme not in THEMES:
            raise ValueError(f"Unsupported theme '{theme}'. Choose from: {list(THEMES)}")

        self._theme_name: str = theme
        self._palette: dict[str, str] = THEMES[theme]
        super().__init__(master, bg=self._palette["toolbar_bg"], **kwargs)

        self._layout: Optional[Any] = None
        self._scale: float = 1.0
        self._placeholder_text: str = "Parse a TINY program to view its syntax tree."
        self._toolbar_buttons: list[tk.Button] = []
        self._toolbar_labels: list[tk.Label] = []
        self._toolbar_separators: list[tk.Frame] = []

        self._build_toolbar()
        self._build_canvas_area()
        self._bind_events()
        self._apply_theme_to_widgets()
        self._draw_placeholder()

    # -------------------------------------------------------------------------
    # UI Construction
    # -------------------------------------------------------------------------

    def _make_toolbar_button(
        self, parent: tk.Widget, text: str, command: Any, width: Optional[int] = None
    ) -> tk.Button:
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            relief=tk.FLAT,
            bd=0,
            padx=8,
            pady=3,
            font=(BASE_FONT_FAMILY, 9),
            cursor="hand2",
            **({"width": width} if width is not None else {}),
        )
        self._toolbar_buttons.append(btn)
        return btn

    def _build_toolbar(self) -> None:
        self._toolbar = tk.Frame(self, padx=8, pady=6)
        self._toolbar.grid(row=0, column=0, columnspan=2, sticky="ew")

        title_lbl = tk.Label(
            self._toolbar,
            text="Syntax Tree",
            font=(BASE_FONT_FAMILY, 10, "bold"),
        )
        title_lbl.pack(side=tk.LEFT, padx=(2, 12))
        self._toolbar_labels.append(title_lbl)

        self._make_toolbar_button(self._toolbar, "−", self.zoom_out, width=2).pack(
            side=tk.LEFT, padx=2
        )

        self._zoom_var = tk.StringVar(value="100%")
        zoom_lbl = tk.Label(
            self._toolbar,
            textvariable=self._zoom_var,
            width=5,
            anchor="center",
            font=(BASE_FONT_FAMILY, 9),
        )
        zoom_lbl.pack(side=tk.LEFT, padx=2)
        self._toolbar_labels.append(zoom_lbl)

        self._make_toolbar_button(self._toolbar, "+", self.zoom_in, width=2).pack(
            side=tk.LEFT, padx=2
        )

        sep = tk.Frame(self._toolbar, width=1, height=18)
        sep.pack(side=tk.LEFT, padx=8, pady=2)
        self._toolbar_separators.append(sep)

        self._make_toolbar_button(self._toolbar, "Fit", self.fit_to_view).pack(
            side=tk.LEFT, padx=2
        )
        self._make_toolbar_button(self._toolbar, "Reset", self.reset_view).pack(
            side=tk.LEFT, padx=2
        )

        self._make_toolbar_button(
            self._toolbar, "Export (.ps)", self.export_postscript
        ).pack(side=tk.RIGHT, padx=2)

        self._theme_btn = self._make_toolbar_button(
            self._toolbar, "Light Mode", self.toggle_theme
        )
        self._theme_btn.pack(side=tk.RIGHT, padx=(2, 6))

    def _build_canvas_area(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self.canvas = tk.Canvas(
            self,
            bg=self._palette["canvas_bg"],
            highlightthickness=1,
            highlightbackground=self._palette["canvas_border"],
        )
        self._v_scroll = ttk.Scrollbar(
            self, orient=tk.VERTICAL, command=self.canvas.yview
        )
        self._h_scroll = ttk.Scrollbar(
            self, orient=tk.HORIZONTAL, command=self.canvas.xview
        )

        self.canvas.configure(
            xscrollcommand=self._h_scroll.set,
            yscrollcommand=self._v_scroll.set,
        )

        self.canvas.grid(row=1, column=0, sticky="nsew")
        self._v_scroll.grid(row=1, column=1, sticky="ns")
        self._h_scroll.grid(row=2, column=0, sticky="ew")

    def _bind_events(self) -> None:
        # Click-and-drag panning
        self.canvas.bind("<ButtonPress-1>", self._on_pan_start)
        self.canvas.bind("<B1-Motion>", self._on_pan_move)
        self.canvas.bind("<ButtonRelease-1>", self._on_pan_end)

        # Mouse wheel scrolling & Ctrl+Wheel zooming (Windows / macOS)
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind("<Shift-MouseWheel>", self._on_shift_mousewheel)
        self.canvas.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)

        # Linux scrollwheel bindings
        self.canvas.bind("<Button-4>", lambda _e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind("<Button-5>", lambda _e: self.canvas.yview_scroll(1, "units"))

        # Re-center placeholder on canvas resize when empty
        self.canvas.bind("<Configure>", self._on_canvas_configure)

    # -------------------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------------------

    @property
    def theme(self) -> str:
        """Current active theme name ('dark' or 'light')."""
        return self._theme_name

    def set_theme(self, theme: str) -> None:
        """Switch between 'dark' and 'light' themes and re-render."""
        if theme not in THEMES:
            raise ValueError(f"Unsupported theme '{theme}'. Choose from: {list(THEMES)}")
        self._theme_name = theme
        self._palette = THEMES[theme]
        self._apply_theme_to_widgets()
        if self._layout is not None:
            self._redraw()
        else:
            self._draw_placeholder()

    def toggle_theme(self) -> None:
        """Toggle between 'dark' and 'light' themes."""
        next_theme = "light" if self._theme_name == "dark" else "dark"
        self.set_theme(next_theme)

    def render(self, layout: Optional[Any]) -> None:
        """
        Render a `TreeLayoutResult` onto the canvas.
        Passing `None` or an empty layout safely resets to the placeholder state.
        """
        if layout is None or not getattr(layout, "nodes", None):
            self.clear()
            return

        self._layout = layout
        self._scale = 1.0
        self._update_zoom_label()
        self._redraw()
        self.canvas.xview_moveto(0.0)
        self.canvas.yview_moveto(0.0)

    def clear(self, message: Optional[str] = None) -> None:
        """Clear the canvas and show a placeholder message."""
        self._layout = None
        self._scale = 1.0
        self._update_zoom_label()
        if message is not None:
            self._placeholder_text = message
        self._draw_placeholder()

    def zoom_in(self) -> None:
        """Increase zoom scale (clamped at MAX_ZOOM)."""
        if self._layout is None:
            return
        self.set_zoom(self._scale * ZOOM_STEP)

    def zoom_out(self) -> None:
        """Decrease zoom scale (clamped at MIN_ZOOM)."""
        if self._layout is None:
            return
        self.set_zoom(self._scale / ZOOM_STEP)

    def set_zoom(self, scale: float) -> None:
        """Set an explicit zoom scale factor and re-render cleanly."""
        clamped = max(MIN_ZOOM, min(MAX_ZOOM, float(scale)))
        if abs(clamped - self._scale) < 1e-6:
            return
        self._scale = clamped
        self._update_zoom_label()
        if self._layout is not None:
            self._redraw()

    def reset_view(self) -> None:
        """Reset zoom to 100% and scroll back to the top-left origin."""
        if self._layout is None:
            return
        self._scale = 1.0
        self._update_zoom_label()
        self._redraw()
        self.canvas.xview_moveto(0.0)
        self.canvas.yview_moveto(0.0)

    def fit_to_view(self) -> None:
        """Scale the tree so the entire syntax tree fits inside the current viewport."""
        if self._layout is None:
            return

        self.canvas.update_idletasks()
        view_w = max(1, self.canvas.winfo_width())
        view_h = max(1, self.canvas.winfo_height())

        content_w = float(getattr(self._layout, "total_width", 0.0)) + 2 * CANVAS_PADDING
        content_h = float(getattr(self._layout, "total_height", 0.0)) + 2 * CANVAS_PADDING

        if content_w <= 0 or content_h <= 0:
            return

        scale_x = view_w / content_w
        scale_y = view_h / content_h
        target_scale = min(scale_x, scale_y, 1.0)
        self._scale = max(MIN_ZOOM, min(MAX_ZOOM, target_scale))
        self._update_zoom_label()
        self._redraw()
        self.canvas.xview_moveto(0.0)
        self.canvas.yview_moveto(0.0)

    def export_postscript(self, file_path: Optional[str] = None) -> Optional[str]:
        """
        Save the rendered syntax tree to a PostScript (.ps) file.
        If `file_path` is None, opens a Save As dialog.
        Returns the saved file path, or None if cancelled/empty.
        """
        if self._layout is None:
            messagebox.showinfo("Export Tree", "There is no syntax tree to export yet.")
            return None

        if file_path is None:
            file_path = filedialog.asksaveasfilename(
                title="Export Syntax Tree",
                defaultextension=".ps",
                filetypes=[("PostScript files", "*.ps"), ("All files", "*.*")],
            )
            if not file_path:
                return None

        bbox = self.canvas.bbox("all")
        if not bbox:
            return None

        x1, y1, x2, y2 = bbox
        pad = 20
        try:
            self.canvas.postscript(
                file=file_path,
                colormode="color",
                x=x1 - pad,
                y=y1 - pad,
                width=(x2 - x1) + 2 * pad,
                height=(y2 - y1) + 2 * pad,
            )
        except OSError as err:
            messagebox.showerror("Export Failed", f"Could not save file:\n{err}")
            return None
        return file_path

    # -------------------------------------------------------------------------
    # Rendering Logic
    # -------------------------------------------------------------------------

    def _apply_theme_to_widgets(self) -> None:
        p = self._palette
        self.configure(bg=p["toolbar_bg"])
        self._toolbar.configure(bg=p["toolbar_bg"])
        self.canvas.configure(
            bg=p["canvas_bg"],
            highlightbackground=p["canvas_border"],
        )

        for lbl in self._toolbar_labels:
            lbl.configure(bg=p["toolbar_bg"], fg=p["toolbar_fg"])

        for btn in self._toolbar_buttons:
            btn.configure(
                bg=p["button_bg"],
                fg=p["button_fg"],
                activebackground=p["button_active_bg"],
                activeforeground=p["button_fg"],
            )

        for sep in self._toolbar_separators:
            sep.configure(bg=p["separator"])

        self._theme_btn.configure(
            text="Light Mode" if self._theme_name == "dark" else "Dark Mode"
        )

    def _draw_placeholder(self) -> None:
        self.canvas.delete("all")
        w = max(self.canvas.winfo_width(), 400)
        h = max(self.canvas.winfo_height(), 300)
        self.canvas.configure(scrollregion=(0, 0, w, h))
        self.canvas.create_text(
            w / 2,
            h / 2,
            text=self._placeholder_text,
            fill=self._palette["placeholder_fg"],
            font=(BASE_FONT_FAMILY, 11),
            justify=tk.CENTER,
            tags=("placeholder",),
        )

    def _redraw(self) -> None:
        self.canvas.delete("all")
        if self._layout is None:
            self._draw_placeholder()
            return

        s = self._scale
        line_w = max(1.0, 1.6 * s)
        outline_w = max(1.0, 1.5 * s)
        font_size = max(6, int(round(BASE_FONT_SIZE * s)))
        node_font = (BASE_FONT_FAMILY, font_size)

        # 1. Draw all edges FIRST so they sit cleanly underneath node shapes
        for left_pn, right_pn in getattr(self._layout, "sibling_edges", []):
            self._draw_sibling_edge(left_pn, right_pn, s, line_w)

        for parent_pn, child_pn in getattr(self._layout, "child_edges", []):
            self._draw_child_edge(parent_pn, child_pn, s, line_w)

        # 2. Draw all node shapes and centered labels ON TOP of edges
        for pn in getattr(self._layout, "nodes", []):
            self._draw_node(pn, s, outline_w, node_font)

        # 3. Update canvas scrollregion with padding
        total_w = float(getattr(self._layout, "total_width", 0.0))
        total_h = float(getattr(self._layout, "total_height", 0.0))

        # Fallback to actual drawn bbox if layout totals were omitted
        bbox = self.canvas.bbox("all")
        region_w = (total_w + 2 * CANVAS_PADDING) * s
        region_h = (total_h + 2 * CANVAS_PADDING) * s
        if bbox:
            region_w = max(region_w, bbox[2] + CANVAS_PADDING * s)
            region_h = max(region_h, bbox[3] + CANVAS_PADDING * s)

        self.canvas.configure(scrollregion=(0, 0, region_w, region_h))

    def _to_canvas_coords(self, x: float, y: float, scale: float) -> tuple[float, float]:
        return ((x + CANVAS_PADDING) * scale, (y + CANVAS_PADDING) * scale)

    def _draw_sibling_edge(
        self, left_pn: Any, right_pn: Any, scale: float, line_width: float
    ) -> None:
        lx, ly = self._to_canvas_coords(left_pn.x, left_pn.y, scale)
        rx, ry = self._to_canvas_coords(right_pn.x, right_pn.y, scale)
        l_hw = (left_pn.width / 2.0) * scale
        r_hw = (right_pn.width / 2.0) * scale

        if lx <= rx:
            start_x, end_x = lx + l_hw, rx - r_hw
        else:
            start_x, end_x = lx - l_hw, rx + r_hw

        self.canvas.create_line(
            start_x,
            ly,
            end_x,
            ry,
            fill=self._palette["edge_color"],
            width=line_width,
            tags=("edge", "sibling_edge"),
        )

    def _draw_child_edge(
        self, parent_pn: Any, child_pn: Any, scale: float, line_width: float
    ) -> None:
        px, py = self._to_canvas_coords(parent_pn.x, parent_pn.y, scale)
        cx, cy = self._to_canvas_coords(child_pn.x, child_pn.y, scale)
        p_hh = (parent_pn.height / 2.0) * scale
        c_hh = (child_pn.height / 2.0) * scale

        self.canvas.create_line(
            px,
            py + p_hh,
            cx,
            cy - c_hh,
            fill=self._palette["edge_color"],
            width=line_width,
            tags=("edge", "child_edge"),
        )

    def _draw_node(
        self,
        pn: Any,
        scale: float,
        outline_width: float,
        font: tuple[str, int],
    ) -> None:
        cx, cy = self._to_canvas_coords(pn.x, pn.y, scale)
        hw = (pn.width / 2.0) * scale
        hh = (pn.height / 2.0) * scale
        x1, y1, x2, y2 = cx - hw, cy - hh, cx + hw, cy + hh

        p = self._palette
        is_stmt = _is_statement_node(pn.node)
        text = _get_display_text(pn.node)

        if is_stmt:
            self.canvas.create_rectangle(
                x1,
                y1,
                x2,
                y2,
                fill=p["stmt_fill"],
                outline=p["stmt_outline"],
                width=outline_width,
                tags=("node", "stmt_node"),
            )
            text_color = p["stmt_text"]
        else:
            self.canvas.create_oval(
                x1,
                y1,
                x2,
                y2,
                fill=p["expr_fill"],
                outline=p["expr_outline"],
                width=outline_width,
                tags=("node", "expr_node"),
            )
            text_color = p["expr_text"]

        self.canvas.create_text(
            cx,
            cy,
            text=text,
            fill=text_color,
            font=font,
            justify=tk.CENTER,
            tags=("node_text",),
        )

    # -------------------------------------------------------------------------
    # Event Handlers
    # -------------------------------------------------------------------------

    def _update_zoom_label(self) -> None:
        self._zoom_var.set(f"{int(round(self._scale * 100))}%")

    def _on_pan_start(self, event: tk.Event) -> None:
        self.canvas.scan_mark(event.x, event.y)
        self.canvas.configure(cursor="fleur")

    def _on_pan_move(self, event: tk.Event) -> None:
        self.canvas.scan_dragto(event.x, event.y, gain=1)

    def _on_pan_end(self, _event: tk.Event) -> None:
        self.canvas.configure(cursor="")

    def _on_mousewheel(self, event: tk.Event) -> None:
        if event.delta:
            self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def _on_shift_mousewheel(self, event: tk.Event) -> None:
        if event.delta:
            self.canvas.xview_scroll(int(-event.delta / 120), "units")

    def _on_ctrl_mousewheel(self, event: tk.Event) -> None:
        if event.delta > 0:
            self.zoom_in()
        elif event.delta < 0:
            self.zoom_out()

    def _on_canvas_configure(self, _event: tk.Event) -> None:
        if self._layout is None:
            self._draw_placeholder()
