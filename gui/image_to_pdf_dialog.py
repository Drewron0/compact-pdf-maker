"""
Dedicated Images-to-PDF converter dialog.
Supports adding/reordering/sorting images, page size presets & custom mm,
orientation, margins, fit mode, and required output filename.
"""
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Callable, List, Optional

from core.layout_config import PAGE_SIZE_PRESETS
from core.pdf_processor import IMAGE_EXTENSIONS, convert_images_to_pdf
from gui import theme


class ImageToPdfDialog(tk.Toplevel):
    def __init__(self, parent, on_add_to_handout: Optional[Callable[[List[str]], None]] = None):
        super().__init__(parent)
        self.title("Convert Images to PDF")
        self.geometry("680x560")
        self.minsize(580, 480)
        self.configure(bg=theme.BG_APP)
        self.transient(parent)
        self.grab_set()

        self.on_add_to_handout = on_add_to_handout
        self.image_paths: List[str] = []

        self.output_dir_var = tk.StringVar(value=os.path.abspath("./handouts_output"))
        self.output_name_var = tk.StringVar(value="")
        self.page_size_var = tk.StringVar(value="A4")
        self.custom_w_var = tk.DoubleVar(value=210.0)
        self.custom_h_var = tk.DoubleVar(value=297.0)
        self.landscape_var = tk.BooleanVar(value=False)
        self.margin_mode_var = tk.StringVar(value="Minimal")
        self.fit_mode_var = tk.StringVar(value="contain")

        self._build_ui()

    def _build_ui(self):
        # Header
        hdr = tk.Frame(self, bg=theme.BG_APP)
        hdr.pack(fill=tk.X, padx=14, pady=(12, 6))
        tk.Label(hdr, image=theme.get_icon("image", 20, theme.ACCENT), bg=theme.BG_APP).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Label(hdr, text="Images to PDF Converter", style="Header.TLabel").pack(side=tk.LEFT)

        # Image list card
        list_card = theme.SoftCard(self, padding=10)
        list_card.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 8))
        b = list_card.body

        self.count_lbl = ttk.Label(b, text="Selected Images (0)", style="CardTitle.TLabel")
        self.count_lbl.pack(anchor="w", pady=(0, 4))

        list_row = tk.Frame(b, bg=theme.BG_CARD)
        list_row.pack(fill=tk.BOTH, expand=True)
        self.listbox = tk.Listbox(
            list_row,
            selectmode=tk.EXTENDED,
            bg=theme.BG_INPUT,
            fg=theme.TEXT_PRIMARY,
            selectbackground=theme.ACCENT,
            selectforeground="#FFFFFF",
            relief="flat",
            highlightthickness=1,
            highlightbackground=theme.BORDER_SOFT,
            font=theme.FONT_BODY,
        )
        sb = ttk.Scrollbar(list_row, orient=tk.VERTICAL, command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        btns = tk.Frame(b, bg=theme.BG_CARD)
        btns.pack(fill=tk.X, pady=(6, 0))
        ttk.Button(btns, text="Add Images", image=theme.get_icon("add", 14, theme.ACCENT), compound=tk.LEFT, style="Soft.TButton", command=self._add_images).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(btns, image=theme.get_icon("up", 14, theme.TEXT_PRIMARY), style="Soft.TButton", command=lambda: self._move(-1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btns, image=theme.get_icon("down", 14, theme.TEXT_PRIMARY), style="Soft.TButton", command=lambda: self._move(1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btns, image=theme.get_icon("sort_az", 14, theme.TEXT_PRIMARY), style="Soft.TButton", command=lambda: self._sort(False)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btns, image=theme.get_icon("sort_za", 14, theme.TEXT_PRIMARY), style="Soft.TButton", command=lambda: self._sort(True)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btns, image=theme.get_icon("trash", 14, theme.DANGER_FG), style="Danger.TButton", command=self._remove).pack(side=tk.RIGHT, padx=(4, 0))

        # Settings card
        cfg_card = theme.SoftCard(self, padding=10)
        cfg_card.pack(fill=tk.X, padx=14, pady=(0, 8))
        cb = cfg_card.body

        r1 = tk.Frame(cb, bg=theme.BG_CARD)
        r1.pack(fill=tk.X, pady=2)
        ttk.Label(r1, text="Page Size:", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        ps_combo = ttk.Combobox(r1, textvariable=self.page_size_var, values=list(PAGE_SIZE_PRESETS.keys()), state="readonly", width=10)
        ps_combo.pack(side=tk.LEFT, padx=(0, 8))
        ps_combo.bind("<<ComboboxSelected>>", lambda e: self._toggle_custom())

        ttk.Label(r1, text="W(mm):", style="CardMuted.TLabel").pack(side=tk.LEFT)
        self.w_spin = ttk.Spinbox(r1, from_=40, to=1000, textvariable=self.custom_w_var, width=6, state=tk.DISABLED)
        self.w_spin.pack(side=tk.LEFT, padx=(2, 6))
        ttk.Label(r1, text="H(mm):", style="CardMuted.TLabel").pack(side=tk.LEFT)
        self.h_spin = ttk.Spinbox(r1, from_=40, to=1000, textvariable=self.custom_h_var, width=6, state=tk.DISABLED)
        self.h_spin.pack(side=tk.LEFT, padx=(2, 8))
        ttk.Checkbutton(r1, text="Landscape", variable=self.landscape_var).pack(side=tk.LEFT)

        r2 = tk.Frame(cb, bg=theme.BG_CARD)
        r2.pack(fill=tk.X, pady=(6, 2))
        ttk.Label(r2, text="Margins:", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Combobox(r2, textvariable=self.margin_mode_var, values=["Borderless", "Minimal", "Normal", "Wide"], state="readonly", width=11).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Label(r2, text="Fit:", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Combobox(r2, textvariable=self.fit_mode_var, values=["contain", "cover", "stretch"], state="readonly", width=10).pack(side=tk.LEFT)

        r3 = tk.Frame(cb, bg=theme.BG_CARD)
        r3.pack(fill=tk.X, pady=(8, 2))
        ttk.Label(r3, text="Output Folder:", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Entry(r3, textvariable=self.output_dir_var).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        ttk.Button(r3, image=theme.get_icon("folder", 14, theme.TEXT_PRIMARY), style="Soft.TButton", command=self._browse_dir).pack(side=tk.LEFT)

        r4 = tk.Frame(cb, bg=theme.BG_CARD)
        r4.pack(fill=tk.X, pady=(6, 0))
        ttk.Label(r4, text="Filename (required):", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Entry(r4, textvariable=self.output_name_var).pack(side=tk.LEFT, fill=tk.X, expand=True)

        # Action bar
        act = tk.Frame(self, bg=theme.BG_APP)
        act.pack(fill=tk.X, padx=14, pady=(0, 12))
        if self.on_add_to_handout:
            ttk.Button(act, text="Add to Handout", style="Soft.TButton", command=self._send_to_handout).pack(side=tk.LEFT)
        ttk.Button(act, text="Export PDF", image=theme.get_icon("export", 15, "#FFFFFF"), compound=tk.LEFT, style="Accent.TButton", command=self._export).pack(side=tk.RIGHT)
        ttk.Button(act, text="Close", command=self.destroy).pack(side=tk.RIGHT, padx=6)

    def _toggle_custom(self):
        state = tk.NORMAL if self.page_size_var.get().lower() == "custom" else tk.DISABLED
        self.w_spin.configure(state=state)
        self.h_spin.configure(state=state)

    def _add_images(self):
        exts = " ".join(f"*{e}" for e in sorted(IMAGE_EXTENSIONS))
        files = filedialog.askopenfilenames(
            parent=self,
            title="Select Images",
            filetypes=[("Image Files", exts), ("All Files", "*.*")],
        )
        for f in files:
            abs_f = os.path.abspath(f)
            if abs_f not in self.image_paths:
                self.image_paths.append(abs_f)
        self._refresh()

    def _remove(self):
        for idx in reversed(self.listbox.curselection()):
            del self.image_paths[idx]
        self._refresh()

    def _move(self, delta: int):
        sel = sorted(self.listbox.curselection())
        if not sel:
            return
        if (delta < 0 and sel[0] == 0) or (delta > 0 and sel[-1] == len(self.image_paths) - 1):
            return
        order = sel if delta < 0 else list(reversed(sel))
        new_sel = []
        for idx in order:
            t = idx + delta
            self.image_paths[idx], self.image_paths[t] = self.image_paths[t], self.image_paths[idx]
            new_sel.append(t)
        self._refresh()
        for idx in new_sel:
            self.listbox.selection_set(idx)

    def _sort(self, reverse: bool):
        self.image_paths.sort(key=lambda p: os.path.basename(p).lower(), reverse=reverse)
        self._refresh()

    def _refresh(self):
        self.listbox.delete(0, tk.END)
        for p in self.image_paths:
            self.listbox.insert(tk.END, os.path.basename(p))
        self.count_lbl.configure(text=f"Selected Images ({len(self.image_paths)})")

    def _browse_dir(self):
        cur = self.output_dir_var.get().strip()
        initial = cur if os.path.isdir(cur) else os.path.expanduser("~")
        path = filedialog.askdirectory(parent=self, title="Select Output Folder", initialdir=initial)
        if path:
            self.output_dir_var.set(os.path.abspath(path))

    def _send_to_handout(self):
        if not self.image_paths:
            messagebox.showwarning("No Images", "Add at least one image first.", parent=self)
            return
        self.on_add_to_handout(list(self.image_paths))
        self.destroy()

    def _export(self):
        if not self.image_paths:
            messagebox.showwarning("No Images", "Please add at least one image.", parent=self)
            return
        out_dir = self.output_dir_var.get().strip()
        out_name = self.output_name_var.get().strip()
        if not out_dir:
            messagebox.showwarning("Missing Folder", "Please select an output folder.", parent=self)
            return
        if not out_name:
            messagebox.showwarning("Filename Required", "Please enter an output filename (e.g. scans.pdf).", parent=self)
            return
        if os.path.splitext(out_name)[1].lower() != ".pdf":
            out_name += ".pdf"

        out_path = os.path.join(out_dir, out_name)
        try:
            pages = convert_images_to_pdf(
                self.image_paths,
                out_path,
                page_size=self.page_size_var.get(),
                custom_w_mm=self.custom_w_var.get(),
                custom_h_mm=self.custom_h_var.get(),
                landscape=self.landscape_var.get(),
                margin_mode=self.margin_mode_var.get(),
                fit_mode=self.fit_mode_var.get(),
            )
            messagebox.showinfo("Exported", f"Created PDF with {pages} page(s):\n{out_path}", parent=self)
        except Exception as e:
            messagebox.showerror("Export Error", f"Could not convert images:\n{e}", parent=self)
