"""
Sections manager dialog.
Allows creating, editing, and removing named sections where each section can
define its own page size (preset/custom mm), orientation, grid, margins, and headers.
"""
import uuid
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Callable, List, Optional

from core.layout_config import PAGE_SIZE_PRESETS, SectionConfig
from gui import theme


class SectionsDialog(tk.Toplevel):
    def __init__(self, parent, sections: List[SectionConfig], on_change: Callable[[List[SectionConfig]], None]):
        super().__init__(parent)
        self.title("Document Sections & Per-Section Layouts")
        self.geometry("760x500")
        self.minsize(640, 440)
        self.configure(bg=theme.BG_APP)
        self.transient(parent)
        self.grab_set()

        self.sections = sections
        self.on_change = on_change
        self._active_idx: Optional[int] = 0 if sections else None

        self.name_var = tk.StringVar()
        self.cols_var = tk.IntVar(value=4)
        self.rows_var = tk.IntVar(value=3)
        self.landscape_var = tk.BooleanVar(value=True)
        self.page_size_var = tk.StringVar(value="A4")
        self.custom_w_var = tk.DoubleVar(value=210.0)
        self.custom_h_var = tk.DoubleVar(value=297.0)
        self.margin_mode_var = tk.StringVar(value="Minimal")
        self.mx_var = tk.DoubleVar(value=2.0)
        self.mt_var = tk.DoubleVar(value=2.0)
        self.mb_var = tk.DoubleVar(value=6.0)
        self.px_var = tk.DoubleVar(value=1.5)
        self.py_var = tk.DoubleVar(value=1.5)
        self.show_header_var = tk.BooleanVar(value=True)
        self.show_titles_var = tk.BooleanVar(value=True)
        self.show_pnums_var = tk.BooleanVar(value=True)

        self._build_ui()
        self._refresh_list()
        if self._active_idx is not None:
            self._load_into_form(self._active_idx)

    def _build_ui(self):
        hdr = tk.Frame(self, bg=theme.BG_APP)
        hdr.pack(fill=tk.X, padx=14, pady=(12, 6))
        tk.Label(hdr, image=theme.get_icon("sections", 20, theme.ACCENT), bg=theme.BG_APP).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Label(hdr, text="Sections & Per-Section Sizes", style="Header.TLabel").pack(side=tk.LEFT)

        body = tk.Frame(self, bg=theme.BG_APP)
        body.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 10))

        # Left list card
        left = theme.SoftCard(body, padding=8, width=230)
        left.pack(side=tk.LEFT, fill=tk.Y)
        left.pack_propagate(False)
        ttk.Label(left.body, text="Sections", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 4))

        self.listbox = tk.Listbox(
            left.body,
            bg=theme.BG_INPUT,
            fg=theme.TEXT_PRIMARY,
            selectbackground=theme.ACCENT,
            selectforeground="#FFFFFF",
            relief="flat",
            highlightthickness=1,
            highlightbackground=theme.BORDER_SOFT,
            font=theme.FONT_BODY,
        )
        self.listbox.pack(fill=tk.BOTH, expand=True, pady=(0, 6))
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

        lbtns = tk.Frame(left.body, bg=theme.BG_CARD)
        lbtns.pack(fill=tk.X)
        ttk.Button(lbtns, text="Add", image=theme.get_icon("add", 14, theme.ACCENT), compound=tk.LEFT, style="Soft.TButton", command=self._add_section).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        ttk.Button(lbtns, image=theme.get_icon("trash", 14, theme.DANGER_FG), style="Danger.TButton", command=self._delete_section).pack(side=tk.LEFT, padx=(2, 0))

        # Right form card
        right = theme.SoftCard(body, padding=12)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0))
        fb = right.body

        r0 = tk.Frame(fb, bg=theme.BG_CARD)
        r0.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(r0, text="Section Name:", style="CardTitle.TLabel").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Entry(r0, textvariable=self.name_var).pack(side=tk.LEFT, fill=tk.X, expand=True)

        r1 = tk.Frame(fb, bg=theme.BG_CARD)
        r1.pack(fill=tk.X, pady=4)
        ttk.Label(r1, text="Page Size:", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 6))
        ps = ttk.Combobox(r1, textvariable=self.page_size_var, values=list(PAGE_SIZE_PRESETS.keys()), state="readonly", width=10)
        ps.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(r1, text="W:", style="CardMuted.TLabel").pack(side=tk.LEFT)
        ttk.Spinbox(r1, from_=40, to=1000, textvariable=self.custom_w_var, width=6).pack(side=tk.LEFT, padx=(2, 6))
        ttk.Label(r1, text="H:", style="CardMuted.TLabel").pack(side=tk.LEFT)
        ttk.Spinbox(r1, from_=40, to=1000, textvariable=self.custom_h_var, width=6).pack(side=tk.LEFT, padx=(2, 6))
        ttk.Checkbutton(r1, text="Landscape", variable=self.landscape_var).pack(side=tk.LEFT, padx=(4, 0))

        r2 = tk.Frame(fb, bg=theme.BG_CARD)
        r2.pack(fill=tk.X, pady=4)
        ttk.Label(r2, text="Grid:", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Label(r2, text="Cols", style="CardMuted.TLabel").pack(side=tk.LEFT)
        ttk.Spinbox(r2, from_=1, to=10, textvariable=self.cols_var, width=4).pack(side=tk.LEFT, padx=(3, 10))
        ttk.Label(r2, text="Rows", style="CardMuted.TLabel").pack(side=tk.LEFT)
        ttk.Spinbox(r2, from_=1, to=10, textvariable=self.rows_var, width=4).pack(side=tk.LEFT, padx=(3, 14))
        ttk.Label(r2, text="Margins:", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Combobox(r2, textvariable=self.margin_mode_var, values=["Borderless", "Minimal", "Normal", "Wide", "Custom"], state="readonly", width=10).pack(side=tk.LEFT)

        r3 = tk.Frame(fb, bg=theme.BG_CARD)
        r3.pack(fill=tk.X, pady=6)
        ttk.Label(r3, text="Custom mm (X / Top / Bot / PadX / PadY):", style="CardMuted.TLabel").pack(anchor="w")
        r3b = tk.Frame(fb, bg=theme.BG_CARD)
        r3b.pack(fill=tk.X, pady=(2, 6))
        for var in (self.mx_var, self.mt_var, self.mb_var, self.px_var, self.py_var):
            ttk.Spinbox(r3b, from_=0, to=60, increment=0.5, textvariable=var, width=5).pack(side=tk.LEFT, padx=(0, 6))

        r4 = tk.Frame(fb, bg=theme.BG_CARD)
        r4.pack(fill=tk.X, pady=6)
        ttk.Checkbutton(r4, text="Show Section Header", variable=self.show_header_var).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Checkbutton(r4, text="File Titles", variable=self.show_titles_var).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Checkbutton(r4, text="Page Numbers", variable=self.show_pnums_var).pack(side=tk.LEFT)

        ttk.Label(
            fb,
            text="Assign slides to a section from the Slide Review tab using the Section dropdown.\nSlides set to 'Default' use the main Layout Settings on the left.",
            style="CardMuted.TLabel",
            justify=tk.LEFT,
        ).pack(anchor="w", pady=(10, 8))

        act = tk.Frame(fb, bg=theme.BG_CARD)
        act.pack(fill=tk.X, side=tk.BOTTOM)
        ttk.Button(act, text="Save Section", style="Accent.TButton", command=self._save_active).pack(side=tk.RIGHT)
        ttk.Button(act, text="Done", command=self.destroy).pack(side=tk.RIGHT, padx=6)

    def _refresh_list(self):
        self.listbox.delete(0, tk.END)
        for s in self.sections:
            orient = "L" if s.landscape else "P"
            self.listbox.insert(tk.END, f"{s.name}  ({s.page_size} {orient}, {s.cols}×{s.rows})")
        if self._active_idx is not None and 0 <= self._active_idx < len(self.sections):
            self.listbox.selection_set(self._active_idx)

    def _on_select(self, event=None):
        sel = self.listbox.curselection()
        if not sel:
            return
        self._active_idx = sel[0]
        self._load_into_form(self._active_idx)

    def _load_into_form(self, idx: int):
        s = self.sections[idx]
        self.name_var.set(s.name)
        self.cols_var.set(s.cols)
        self.rows_var.set(s.rows)
        self.landscape_var.set(s.landscape)
        self.page_size_var.set(s.page_size)
        self.custom_w_var.set(s.custom_w_mm)
        self.custom_h_var.set(s.custom_h_mm)
        self.margin_mode_var.set(s.margin_mode)
        self.mx_var.set(s.margin_x_mm)
        self.mt_var.set(s.margin_top_mm)
        self.mb_var.set(s.margin_bottom_mm)
        self.px_var.set(s.padding_x_mm)
        self.py_var.set(s.padding_y_mm)
        self.show_header_var.set(s.show_section_header)
        self.show_titles_var.set(s.show_file_titles)
        self.show_pnums_var.set(s.show_page_numbers)

    def _add_section(self):
        sec = SectionConfig(
            section_id=uuid.uuid4().hex[:8],
            name=f"Section {len(self.sections) + 1}",
            cols=2,
            rows=2,
            landscape=True,
            page_size="A4",
            show_section_header=True,
        )
        self.sections.append(sec)
        self._active_idx = len(self.sections) - 1
        self._refresh_list()
        self._load_into_form(self._active_idx)
        self.on_change(self.sections)

    def _delete_section(self):
        if self._active_idx is None or not (0 <= self._active_idx < len(self.sections)):
            return
        del self.sections[self._active_idx]
        self._active_idx = 0 if self.sections else None
        self._refresh_list()
        if self._active_idx is not None:
            self._load_into_form(self._active_idx)
        self.on_change(self.sections)

    def _save_active(self):
        if self._active_idx is None or not (0 <= self._active_idx < len(self.sections)):
            self._add_section()
            return
        name = self.name_var.get().strip()
        if not name:
            messagebox.showwarning("Name Required", "Please enter a section name.", parent=self)
            return
        s = self.sections[self._active_idx]
        s.name = name
        s.cols = max(1, int(self.cols_var.get()))
        s.rows = max(1, int(self.rows_var.get()))
        s.landscape = bool(self.landscape_var.get())
        s.page_size = self.page_size_var.get()
        s.custom_w_mm = max(40.0, float(self.custom_w_var.get()))
        s.custom_h_mm = max(40.0, float(self.custom_h_var.get()))
        s.margin_mode = self.margin_mode_var.get()
        s.margin_x_mm = max(0.0, float(self.mx_var.get()))
        s.margin_top_mm = max(0.0, float(self.mt_var.get()))
        s.margin_bottom_mm = max(0.0, float(self.mb_var.get()))
        s.padding_x_mm = max(0.0, float(self.px_var.get()))
        s.padding_y_mm = max(0.0, float(self.py_var.get()))
        s.show_section_header = bool(self.show_header_var.get())
        s.show_file_titles = bool(self.show_titles_var.get())
        s.show_page_numbers = bool(self.show_pnums_var.get())
        self._refresh_list()
        self.on_change(self.sections)
