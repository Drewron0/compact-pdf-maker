"""
Interactive non-destructive Slide Editor modal.
Allows adding, moving, and deleting text labels, image overlays, highlights,
rectangles, and arrows directly on a slide.
"""
import os
import tkinter as tk
from tkinter import ttk, filedialog, colorchooser, simpledialog
from typing import Dict, Any, Callable, List, Optional
from PIL import Image, ImageTk

from core.annotations import render_slide_with_annotations
from gui import theme


class SlideEditorDialog(tk.Toplevel):
    """Modal editor for annotating a single slide with text, images, and shapes."""

    def __init__(self, parent, slide: Dict[str, Any], on_save: Callable[[], None]):
        super().__init__(parent)
        self.title(f"Edit Slide — {slide.get('file_name', '')} #{slide.get('slide_num', 1)}")
        self.geometry("1040x720")
        self.minsize(780, 560)
        self.configure(bg=theme.BG_APP)
        self.transient(parent)
        self.grab_set()

        self.slide = slide
        self.on_save = on_save
        # Work on a shallow copy so Cancel leaves original intact
        self.annotations: List[Dict[str, Any]] = [dict(a) for a in slide.get("annotations", [])]

        self.tool_var = tk.StringVar(value="select")
        self.color_var = tk.StringVar(value="#2563EB")
        self.font_size_var = tk.IntVar(value=28)
        self.bg_fill_var = tk.BooleanVar(value=True)

        self._tk_img: Optional[ImageTk.PhotoImage] = None
        self._img_box = (0, 0, 1, 1)  # x0, y0, w, h in canvas pixels
        self._drag_start = None
        self._drag_ann_idx: Optional[int] = None
        self._drag_orig_pos = None
        self._selected_idx: Optional[int] = None
        self._preview_rect_id = None

        self._build_ui()
        self.after(60, self._redraw)

    def _build_ui(self):
        # Top toolbar card
        bar_card = theme.SoftCard(self, padding=6)
        bar_card.pack(fill=tk.X, padx=10, pady=(10, 6))
        bar = bar_card.body

        tools = [
            ("select", "preview", "Select / Drag annotations"),
            ("text", "text", "Click slide to add Text"),
            ("image", "image", "Click slide to place Image"),
            ("highlight", "highlight", "Drag to add Highlight"),
            ("rect", "rect", "Drag to add Rectangle"),
            ("arrow", "arrow", "Drag to add Arrow"),
        ]
        self._tool_btns: Dict[str, ttk.Button] = {}
        for key, icon_name, tip in tools:
            btn = ttk.Button(
                bar,
                image=theme.get_icon(icon_name, 16, theme.TEXT_PRIMARY),
                text=key.capitalize() if key in ("text", "image") else "",
                compound=tk.LEFT,
                style="Soft.TButton",
                command=lambda k=key: self._set_tool(k),
                takefocus=0,
            )
            btn.pack(side=tk.LEFT, padx=2)
            theme.attach_tooltip(btn, tip)
            self._tool_btns[key] = btn

        ttk.Separator(bar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=8)

        # Color swatch & picker
        self.color_btn = tk.Button(
            bar,
            bg=self.color_var.get(),
            width=3,
            height=1,
            relief="flat",
            bd=1,
            cursor="hand2",
            command=self._pick_color,
        )
        self.color_btn.pack(side=tk.LEFT, padx=3)
        theme.attach_tooltip(self.color_btn, "Choose annotation color")

        ttk.Label(bar, text="Size:", style="Card.TLabel").pack(side=tk.LEFT, padx=(6, 2))
        ttk.Spinbox(bar, from_=10, to=96, textvariable=self.font_size_var, width=4).pack(side=tk.LEFT)
        ttk.Checkbutton(bar, text="Text Box", variable=self.bg_fill_var).pack(side=tk.LEFT, padx=(6, 2))

        ttk.Separator(bar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=8)

        undo_btn = ttk.Button(
            bar,
            image=theme.get_icon("undo", 16, theme.TEXT_PRIMARY),
            style="Soft.TButton",
            command=self._undo,
            takefocus=0,
        )
        undo_btn.pack(side=tk.LEFT, padx=2)
        theme.attach_tooltip(undo_btn, "Undo last annotation")

        clear_btn = ttk.Button(
            bar,
            image=theme.get_icon("trash", 16, theme.DANGER_FG),
            style="Danger.TButton",
            command=self._clear_all,
            takefocus=0,
        )
        clear_btn.pack(side=tk.LEFT, padx=2)
        theme.attach_tooltip(clear_btn, "Clear all annotations on this slide")

        # Save / Cancel on right
        ttk.Button(bar, text="Save", style="Accent.TButton", command=self._save_and_close, takefocus=0).pack(side=tk.RIGHT, padx=(4, 0))
        ttk.Button(bar, text="Cancel", command=self.destroy, takefocus=0).pack(side=tk.RIGHT, padx=2)

        # Hint label + main area
        main = tk.Frame(self, bg=theme.BG_APP)
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        # Left: canvas card
        canvas_card = theme.SoftCard(main, padding=6)
        canvas_card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(canvas_card.body, bg="#DCE4F0", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda e: self._redraw())
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)

        # Right: annotation layers card
        side_card = theme.SoftCard(main, padding=8, width=220)
        side_card.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))
        side_card.pack_propagate(False)
        ttk.Label(side_card.body, text="Layers", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 4))

        self.layers_list = tk.Listbox(
            side_card.body,
            bg=theme.BG_INPUT,
            fg=theme.TEXT_PRIMARY,
            selectbackground=theme.ACCENT,
            selectforeground="#FFFFFF",
            relief="flat",
            highlightthickness=1,
            highlightbackground=theme.BORDER_SOFT,
            font=theme.FONT_SMALL,
        )
        self.layers_list.pack(fill=tk.BOTH, expand=True, pady=(0, 6))
        self.layers_list.bind("<<ListboxSelect>>", self._on_layer_select)

        layer_btns = tk.Frame(side_card.body, bg=theme.BG_CARD)
        layer_btns.pack(fill=tk.X)
        del_btn = ttk.Button(
            layer_btns,
            text="Delete Layer",
            image=theme.get_icon("trash", 14, theme.DANGER_FG),
            compound=tk.LEFT,
            style="Danger.TButton",
            command=self._delete_selected_layer,
            takefocus=0,
        )
        del_btn.pack(fill=tk.X, pady=(0, 4))

        self.hint_lbl = ttk.Label(
            side_card.body,
            text="Tip: Pick a tool above.\nText & Image: click slide.\nShapes: drag on slide.\nSelect: drag layer to move.",
            style="CardMuted.TLabel",
            justify=tk.LEFT,
        )
        self.hint_lbl.pack(anchor="w", pady=(6, 0))

        self._set_tool("text")

    def _set_tool(self, tool: str):
        self.tool_var.set(tool)
        for key, btn in self._tool_btns.items():
            btn.configure(style="Accent.TButton" if key == tool else "Soft.TButton")
        self.canvas.configure(cursor="fleur" if tool == "select" else "crosshair")

    def _pick_color(self):
        chosen = colorchooser.askcolor(color=self.color_var.get(), parent=self)[1]
        if chosen:
            self.color_var.set(chosen)
            self.color_btn.configure(bg=chosen)

    def _canvas_to_norm(self, cx: float, cy: float):
        x0, y0, w, h = self._img_box
        nx = max(0.0, min(1.0, (cx - x0) / max(1.0, w)))
        ny = max(0.0, min(1.0, (cy - y0) / max(1.0, h)))
        return nx, ny

    def _redraw(self):
        cw = max(200, self.canvas.winfo_width())
        ch = max(150, self.canvas.winfo_height())

        rendered = render_slide_with_annotations(self.slide["img"], self.annotations)
        rendered.thumbnail((cw - 16, ch - 16), Image.Resampling.LANCZOS)
        self._tk_img = ImageTk.PhotoImage(rendered)

        x0 = (cw - rendered.width) // 2
        y0 = (ch - rendered.height) // 2
        self._img_box = (x0, y0, rendered.width, rendered.height)

        self.canvas.delete("all")
        self.canvas.create_rectangle(x0 - 2, y0 - 2, x0 + rendered.width + 2, y0 + rendered.height + 2, fill="#CBD5E1", outline="")
        self.canvas.create_image(x0, y0, anchor="nw", image=self._tk_img)

        self._refresh_layers_list()

    def _refresh_layers_list(self):
        self.layers_list.delete(0, tk.END)
        for i, ann in enumerate(self.annotations):
            kind = ann.get("type", "text").capitalize()
            detail = ann.get("text", "")[:18] if kind == "Text" else os.path.basename(ann.get("path", ""))[:18]
            label = f"{i + 1}. {kind}" + (f": {detail}" if detail else "")
            self.layers_list.insert(tk.END, label)
        if self._selected_idx is not None and 0 <= self._selected_idx < len(self.annotations):
            self.layers_list.selection_set(self._selected_idx)

    def _on_layer_select(self, event=None):
        sel = self.layers_list.curselection()
        self._selected_idx = sel[0] if sel else None

    def _delete_selected_layer(self):
        sel = self.layers_list.curselection()
        if not sel:
            return
        del self.annotations[sel[0]]
        self._selected_idx = None
        self._redraw()

    def _undo(self):
        if self.annotations:
            self.annotations.pop()
            self._selected_idx = None
            self._redraw()

    def _clear_all(self):
        self.annotations.clear()
        self._selected_idx = None
        self._redraw()

    def _on_press(self, event):
        tool = self.tool_var.get()
        nx, ny = self._canvas_to_norm(event.x, event.y)

        if tool == "text":
            txt = simpledialog.askstring("Add Text", "Enter note/label text:", parent=self)
            if txt and txt.strip():
                self.annotations.append({
                    "type": "text",
                    "text": txt.strip(),
                    "x": nx,
                    "y": ny,
                    "color": self.color_var.get(),
                    "font_size": max(10, self.font_size_var.get()),
                    "bg_fill": self.bg_fill_var.get(),
                    "bg_color": "#FFFFFF",
                })
                self._selected_idx = len(self.annotations) - 1
                self._redraw()
            return

        if tool == "image":
            path = filedialog.askopenfilename(
                parent=self,
                title="Select Image to Place on Slide",
                filetypes=[("Image Files", "*.png *.jpg *.jpeg *.webp *.bmp *.gif"), ("All Files", "*.*")],
            )
            if path and os.path.isfile(path):
                self.annotations.append({
                    "type": "image",
                    "path": os.path.abspath(path),
                    "x": max(0.0, nx - 0.12),
                    "y": max(0.0, ny - 0.12),
                    "x2": min(1.0, nx + 0.12),
                    "y2": min(1.0, ny + 0.12),
                })
                self._selected_idx = len(self.annotations) - 1
                self._redraw()
            return

        if tool == "select":
            hit = None
            for i in range(len(self.annotations) - 1, -1, -1):
                a = self.annotations[i]
                ax1 = float(a.get("x", 0))
                ay1 = float(a.get("y", 0))
                ax2 = float(a.get("x2", ax1 + 0.18))
                ay2 = float(a.get("y2", ay1 + 0.08))
                if min(ax1, ax2) - 0.03 <= nx <= max(ax1, ax2) + 0.03 and min(ay1, ay2) - 0.03 <= ny <= max(ay1, ay2) + 0.03:
                    hit = i
                    break
            self._drag_ann_idx = hit
            self._selected_idx = hit
            self._drag_start = (nx, ny)
            if hit is not None:
                a = self.annotations[hit]
                self._drag_orig_pos = (a.get("x", 0.0), a.get("y", 0.0), a.get("x2"), a.get("y2"))
            return

        # Shape tools: record drag start
        self._drag_start = (event.x, event.y, nx, ny)

    def _on_motion(self, event):
        if self._drag_start is None:
            return
        tool = self.tool_var.get()

        if tool == "select" and self._drag_ann_idx is not None and self._drag_orig_pos is not None:
            nx, ny = self._canvas_to_norm(event.x, event.y)
            sx, sy = self._drag_start
            dx, dy = nx - sx, ny - sy
            ox, oy, ox2, oy2 = self._drag_orig_pos
            ann = self.annotations[self._drag_ann_idx]
            ann["x"] = max(0.0, min(0.98, ox + dx))
            ann["y"] = max(0.0, min(0.98, oy + dy))
            if ox2 is not None and oy2 is not None:
                ann["x2"] = max(0.0, min(1.0, ox2 + dx))
                ann["y2"] = max(0.0, min(1.0, oy2 + dy))
            self._redraw()
            return

        if tool in ("highlight", "rect", "arrow"):
            if self._preview_rect_id:
                self.canvas.delete(self._preview_rect_id)
            sx, sy, _, _ = self._drag_start
            if tool == "arrow":
                self._preview_rect_id = self.canvas.create_line(sx, sy, event.x, event.y, fill=self.color_var.get(), width=3, arrow=tk.LAST)
            else:
                self._preview_rect_id = self.canvas.create_rectangle(sx, sy, event.x, event.y, outline=self.color_var.get(), width=2, dash=(4, 2))

    def _on_release(self, event):
        tool = self.tool_var.get()
        if self._preview_rect_id:
            self.canvas.delete(self._preview_rect_id)
            self._preview_rect_id = None

        if tool in ("highlight", "rect", "arrow") and self._drag_start is not None:
            _, _, x1, y1 = self._drag_start
            x2, y2 = self._canvas_to_norm(event.x, event.y)
            if abs(x2 - x1) > 0.015 or abs(y2 - y1) > 0.015:
                self.annotations.append({
                    "type": tool,
                    "x": x1,
                    "y": y1,
                    "x2": x2,
                    "y2": y2,
                    "color": "#FACC15" if tool == "highlight" and self.color_var.get() == "#2563EB" else self.color_var.get(),
                    "alpha": 95 if tool == "highlight" else 255,
                    "stroke": 3 if tool == "rect" else 4,
                })
                self._selected_idx = len(self.annotations) - 1
                self._redraw()

        self._drag_start = None
        self._drag_ann_idx = None
        self._drag_orig_pos = None

    def _save_and_close(self):
        self.slide["annotations"] = self.annotations
        self.on_save()
        self.destroy()
