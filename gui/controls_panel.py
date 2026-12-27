import os
import platform
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Callable, List, Dict, Any

from core.layout_config import MARGIN_PRESETS_MM, PAGE_SIZE_PRESETS
from core.pdf_processor import SUPPORTED_EXTENSIONS, IMAGE_EXTENSIONS, DOCUMENT_EXTENSIONS
from gui import theme


class ControlsPanel(ttk.Frame):
    """
    Modern soft-UI left controls sidebar organized into compact rounded cards:
    - Quick tools (Images→PDF, Camera, Sections)
    - Input Selection (Folder vs. Specific Files with sorting icons)
    - Output Settings (folder + required filename)
    - Page Size & Grid
    - Margins & Style (presets + custom mm sliders/spinboxes)
    """

    def __init__(
        self,
        parent,
        on_load_callback: Callable[[], None],
        on_layout_change_callback: Callable[[], None],
        on_open_img2pdf: Callable[[], None] = lambda: None,
        on_open_camera: Callable[[], None] = lambda: None,
        on_open_sections: Callable[[], None] = lambda: None,
    ):
        super().__init__(parent)
        self.on_load_callback = on_load_callback
        self.on_layout_change_callback = on_layout_change_callback
        self.on_open_img2pdf = on_open_img2pdf
        self.on_open_camera = on_open_camera
        self.on_open_sections = on_open_sections

        # Persisted input state
        self.saved_folder_path = os.path.abspath("./input")
        self.saved_files_list: List[str] = []

        # UI state vars
        self.input_mode_var = tk.StringVar(value="folder")
        self.folder_path_var = tk.StringVar(value=self.saved_folder_path)
        self.output_dir_var = tk.StringVar(value=os.path.abspath("./handouts_output"))
        self.output_name_var = tk.StringVar(value="")

        self.page_size_var = tk.StringVar(value="A4")
        self.custom_w_var = tk.DoubleVar(value=210.0)
        self.custom_h_var = tk.DoubleVar(value=297.0)
        self.cols_var = tk.IntVar(value=4)
        self.rows_var = tk.IntVar(value=3)
        self.landscape_var = tk.BooleanVar(value=True)

        self.margin_mode_var = tk.StringVar(value="Minimal")
        self.mx_var = tk.DoubleVar(value=2.0)
        self.mt_var = tk.DoubleVar(value=2.0)
        self.mb_var = tk.DoubleVar(value=6.0)
        self.px_var = tk.DoubleVar(value=1.5)
        self.py_var = tk.DoubleVar(value=1.5)
        self.show_file_titles_var = tk.BooleanVar(value=True)
        self.show_page_numbers_var = tk.BooleanVar(value=True)
        self.embed_text_var = tk.BooleanVar(value=True)

        self._build_ui()

    def _build_ui(self):
        self.configure(width=356)
        canvas = tk.Canvas(self, bg=theme.BG_APP, bd=0, highlightthickness=0, width=342)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        scroll_content = tk.Frame(canvas, bg=theme.BG_APP, padx=8, pady=6)

        scroll_content.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas_window = canvas.create_window((0, 0), window=scroll_content, anchor="nw")

        canvas.bind("<Configure>", lambda e: canvas.itemconfig(canvas_window, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def _on_mousewheel(e):
            if platform.system() == "Windows":
                canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
            elif platform.system() == "Darwin":
                canvas.yview_scroll(int(-1 * e.delta), "units")
            elif e.num == 4:
                canvas.yview_scroll(-1, "units")
            elif e.num == 5:
                canvas.yview_scroll(1, "units")

        def _bind_scroll(w):
            w.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mousewheel), add="+")
        _bind_scroll(self)
        self.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"), add="+")

        # --- App Header + Quick Tools ---
        hdr = tk.Frame(scroll_content, bg=theme.BG_APP)
        hdr.pack(fill=tk.X, pady=(0, 8))
        title_box = tk.Frame(hdr, bg=theme.BG_APP)
        title_box.pack(side=tk.LEFT)
        tk.Label(title_box, text="Compact PDF", font=(theme.FONT_FAMILY, 13, "bold"), bg=theme.BG_APP, fg=theme.TEXT_PRIMARY).pack(anchor="w")
        tk.Label(title_box, text="Handout & slide studio", font=theme.FONT_SMALL, bg=theme.BG_APP, fg=theme.TEXT_MUTED).pack(anchor="w")

        tools_bar = tk.Frame(scroll_content, bg=theme.BG_APP)
        tools_bar.pack(fill=tk.X, pady=(0, 8))
        b_i2p = ttk.Button(tools_bar, text="Img→PDF", width=0, image=theme.get_icon("image", 14, theme.ACCENT), compound=tk.LEFT, style="Tool.TButton", command=self.on_open_img2pdf, takefocus=0)
        b_i2p.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        theme.attach_tooltip(b_i2p, "Convert images directly into a PDF")

        b_cam = ttk.Button(tools_bar, text="Cam", width=0, image=theme.get_icon("camera", 14, theme.ACCENT), compound=tk.LEFT, style="Tool.TButton", command=self.on_open_camera, takefocus=0)
        b_cam.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        theme.attach_tooltip(b_cam, "Capture photo from camera into handout")

        b_sec = ttk.Button(tools_bar, text="Sections", width=0, image=theme.get_icon("sections", 14, theme.ACCENT), compound=tk.LEFT, style="Tool.TButton", command=self.on_open_sections, takefocus=0)
        b_sec.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))
        theme.attach_tooltip(b_sec, "Manage document sections & per-section page sizes")

        # --- CARD 1: INPUT SELECTION ---
        c1 = theme.SoftCard(scroll_content, padding=10)
        c1.pack(fill=tk.X, pady=(0, 8))
        b1 = c1.body

        hdr1 = tk.Frame(b1, bg=theme.BG_CARD)
        hdr1.pack(fill=tk.X, pady=(0, 4))
        tk.Label(hdr1, image=theme.get_icon("folder", 15, theme.ACCENT), bg=theme.BG_CARD).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(hdr1, text="1. Input Files", style="CardTitle.TLabel").pack(side=tk.LEFT)

        mode_row = tk.Frame(b1, bg=theme.BG_CARD)
        mode_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Radiobutton(mode_row, text="Folder", variable=self.input_mode_var, value="folder", command=self._on_mode_change).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Radiobutton(mode_row, text="Specific Files", variable=self.input_mode_var, value="files", command=self._on_mode_change).pack(side=tk.LEFT)

        self.input_container = tk.Frame(b1, bg=theme.BG_CARD)
        self.input_container.pack(fill=tk.X)

        # Folder mode
        self.folder_frame = tk.Frame(self.input_container, bg=theme.BG_CARD)
        self.folder_frame.pack(fill=tk.X)
        folder_row = tk.Frame(self.folder_frame, bg=theme.BG_CARD)
        folder_row.pack(fill=tk.X)
        self.folder_entry = ttk.Entry(folder_row, textvariable=self.folder_path_var)
        self.folder_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        fb = ttk.Button(folder_row, image=theme.get_icon("folder", 14, theme.TEXT_PRIMARY), style="Soft.TButton", command=self._browse_folder, takefocus=0)
        fb.pack(side=tk.RIGHT)
        theme.attach_tooltip(fb, "Browse input folder")

        # Specific files mode
        self.roster_frame = tk.Frame(self.input_container, bg=theme.BG_CARD)
        self.roster_count_lbl = ttk.Label(self.roster_frame, text="Selected Files (0)", style="CardMuted.TLabel")
        self.roster_count_lbl.pack(anchor="w", pady=(0, 2))

        rlist_row = tk.Frame(self.roster_frame, bg=theme.BG_CARD)
        rlist_row.pack(fill=tk.X)
        self.roster_listbox = tk.Listbox(
            rlist_row,
            selectmode=tk.EXTENDED,
            height=5,
            bg=theme.BG_INPUT,
            fg=theme.TEXT_PRIMARY,
            selectbackground=theme.ACCENT,
            selectforeground="#FFFFFF",
            relief="flat",
            highlightthickness=1,
            highlightbackground=theme.BORDER_SOFT,
            font=theme.FONT_SMALL,
        )
        rs = ttk.Scrollbar(rlist_row, orient="vertical", command=self.roster_listbox.yview)
        self.roster_listbox.configure(yscrollcommand=rs.set)
        self.roster_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        rs.pack(side=tk.RIGHT, fill=tk.Y)

        rbar = tk.Frame(self.roster_frame, bg=theme.BG_CARD)
        rbar.pack(fill=tk.X, pady=(5, 0))
        for icon_n, tip, cmd, sty in [
            ("add", "Add PDF, document, or image files", self._add_files_to_roster, "Soft.TButton"),
            ("up", "Move selected file up", lambda: self._move_roster(-1), "Soft.TButton"),
            ("down", "Move selected file down", lambda: self._move_roster(1), "Soft.TButton"),
            ("sort_az", "Sort files A → Z", lambda: self._sort_roster(False), "Soft.TButton"),
            ("sort_za", "Sort files Z → A", lambda: self._sort_roster(True), "Soft.TButton"),
            ("remove", "Remove selected file", self._remove_from_roster, "Soft.TButton"),
            ("trash", "Clear all files", self._clear_roster, "Danger.TButton"),
        ]:
            btn = ttk.Button(rbar, image=theme.get_icon(icon_n, 14, theme.DANGER_FG if sty == "Danger.TButton" else theme.TEXT_PRIMARY), style=sty, command=cmd, takefocus=0)
            btn.pack(side=tk.LEFT, padx=(0, 2))
            theme.attach_tooltip(btn, tip)

        # --- LOAD BUTTON (high prominence!) ---
        self.load_btn = ttk.Button(
            scroll_content,
            text="  Load Files & Review",
            image=theme.get_icon("preview", 16, "#FFFFFF"),
            compound=tk.LEFT,
            style="Accent.TButton",
            command=self.on_load_callback,
            takefocus=0,
        )
        self.load_btn.pack(fill=tk.X, pady=(0, 8), ipady=2)

        # --- CARD 2: OUTPUT SETTINGS ---
        c2 = theme.SoftCard(scroll_content, padding=10)
        c2.pack(fill=tk.X, pady=(0, 8))
        b2 = c2.body

        hdr2 = tk.Frame(b2, bg=theme.BG_CARD)
        hdr2.pack(fill=tk.X, pady=(0, 4))
        tk.Label(hdr2, image=theme.get_icon("export", 15, theme.ACCENT), bg=theme.BG_CARD).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(hdr2, text="2. Output Settings", style="CardTitle.TLabel").pack(side=tk.LEFT)

        out_row = tk.Frame(b2, bg=theme.BG_CARD)
        out_row.pack(fill=tk.X, pady=(2, 5))
        ttk.Entry(out_row, textvariable=self.output_dir_var).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        ob = ttk.Button(out_row, image=theme.get_icon("folder", 14, theme.TEXT_PRIMARY), style="Soft.TButton", command=self._browse_output, takefocus=0)
        ob.pack(side=tk.RIGHT)
        theme.attach_tooltip(ob, "Choose output folder")

        self.filename_entry = ttk.Entry(b2, textvariable=self.output_name_var)
        self.filename_entry.pack(fill=tk.X, pady=(0, 2))
        self.filename_hint = ttk.Label(b2, text="Required — e.g. week1_summary.pdf", style="CardMuted.TLabel")
        self.filename_hint.pack(anchor="w")
        self.output_name_var.trace_add("write", lambda *_: self._update_filename_hint())

        # --- CARD 3: PAGE SIZE & GRID ---
        c3 = theme.SoftCard(scroll_content, padding=10)
        c3.pack(fill=tk.X, pady=(0, 8))
        b3 = c3.body

        hdr3 = tk.Frame(b3, bg=theme.BG_CARD)
        hdr3.pack(fill=tk.X, pady=(0, 4))
        tk.Label(hdr3, image=theme.get_icon("size", 15, theme.ACCENT), bg=theme.BG_CARD).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(hdr3, text="3. Page Size & Grid", style="CardTitle.TLabel").pack(side=tk.LEFT)

        ps_row = tk.Frame(b3, bg=theme.BG_CARD)
        ps_row.pack(fill=tk.X, pady=(2, 4))
        ttk.Label(ps_row, text="Size:", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        ps_combo = ttk.Combobox(ps_row, textvariable=self.page_size_var, values=list(PAGE_SIZE_PRESETS.keys()), state="readonly", width=9)
        ps_combo.pack(side=tk.LEFT, padx=(0, 8))
        ps_combo.bind("<<ComboboxSelected>>", self._on_page_size_change)
        ttk.Checkbutton(ps_row, text="Landscape", variable=self.landscape_var, command=self.on_layout_change_callback).pack(side=tk.LEFT)

        self.custom_size_row = tk.Frame(b3, bg=theme.BG_CARD)
        ttk.Label(self.custom_size_row, text="W (mm):", style="CardMuted.TLabel").pack(side=tk.LEFT)
        w_sp = ttk.Spinbox(self.custom_size_row, from_=40, to=1000, textvariable=self.custom_w_var, width=6, command=self.on_layout_change_callback)
        w_sp.pack(side=tk.LEFT, padx=(2, 8))
        w_sp.bind("<KeyRelease>", lambda e: self.on_layout_change_callback())
        ttk.Label(self.custom_size_row, text="H (mm):", style="CardMuted.TLabel").pack(side=tk.LEFT)
        h_sp = ttk.Spinbox(self.custom_size_row, from_=40, to=1000, textvariable=self.custom_h_var, width=6, command=self.on_layout_change_callback)
        h_sp.pack(side=tk.LEFT, padx=(2, 0))
        h_sp.bind("<KeyRelease>", lambda e: self.on_layout_change_callback())

        grid_row = tk.Frame(b3, bg=theme.BG_CARD)
        grid_row.pack(fill=tk.X, pady=(4, 0))
        ttk.Label(grid_row, text="Cols:", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        cols_sp = ttk.Spinbox(grid_row, from_=1, to=10, textvariable=self.cols_var, width=4, command=self.on_layout_change_callback)
        cols_sp.pack(side=tk.LEFT, padx=(0, 14))
        cols_sp.bind("<KeyRelease>", lambda e: self.on_layout_change_callback())
        ttk.Label(grid_row, text="Rows:", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        rows_sp = ttk.Spinbox(grid_row, from_=1, to=10, textvariable=self.rows_var, width=4, command=self.on_layout_change_callback)
        rows_sp.pack(side=tk.LEFT)
        rows_sp.bind("<KeyRelease>", lambda e: self.on_layout_change_callback())

        # --- CARD 4: MARGINS & DISPLAY ---
        c4 = theme.SoftCard(scroll_content, padding=10)
        c4.pack(fill=tk.X, pady=(0, 8))
        b4 = c4.body

        hdr4 = tk.Frame(b4, bg=theme.BG_CARD)
        hdr4.pack(fill=tk.X, pady=(0, 4))
        tk.Label(hdr4, image=theme.get_icon("rect", 15, theme.ACCENT), bg=theme.BG_CARD).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(hdr4, text="4. Margins & Options", style="CardTitle.TLabel").pack(side=tk.LEFT)

        m_row = tk.Frame(b4, bg=theme.BG_CARD)
        m_row.pack(fill=tk.X, pady=(2, 4))
        ttk.Label(m_row, text="Preset:", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        m_combo = ttk.Combobox(m_row, textvariable=self.margin_mode_var, values=list(MARGIN_PRESETS_MM.keys()) + ["Custom"], state="readonly", width=11)
        m_combo.pack(side=tk.LEFT)
        m_combo.bind("<<ComboboxSelected>>", self._on_margin_preset_change)

        self.custom_margin_frame = tk.Frame(b4, bg=theme.BG_CARD)
        self.custom_margin_frame.pack(fill=tk.X, pady=(2, 4))
        for label, var in [("Side", self.mx_var), ("Top", self.mt_var), ("Bot", self.mb_var), ("GapX", self.px_var), ("GapY", self.py_var)]:
            cell = tk.Frame(self.custom_margin_frame, bg=theme.BG_CARD)
            cell.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
            ttk.Label(cell, text=f"{label}", style="CardMuted.TLabel").pack(anchor="w")
            sp = ttk.Spinbox(cell, from_=0, to=40, increment=0.5, textvariable=var, width=4, command=self._on_custom_margin_edit)
            sp.pack(fill=tk.X)
            sp.bind("<KeyRelease>", lambda e: self._on_custom_margin_edit())

        chk_row1 = tk.Frame(b4, bg=theme.BG_CARD)
        chk_row1.pack(fill=tk.X, pady=(2, 0))
        ttk.Checkbutton(chk_row1, text="File Titles", variable=self.show_file_titles_var, command=self.on_layout_change_callback).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Checkbutton(chk_row1, text="Page Numbers", variable=self.show_page_numbers_var, command=self.on_layout_change_callback).pack(side=tk.LEFT)

        ttk.Checkbutton(b4, text="Embed Searchable PDF Text", variable=self.embed_text_var).pack(anchor="w", pady=(3, 0))

    # --- Helpers ---

    def _update_filename_hint(self):
        if self.output_name_var.get().strip():
            self.filename_hint.configure(text="Output name looks good.", foreground=theme.SUCCESS_FG)
        else:
            self.filename_hint.configure(text="Required — e.g. week1_summary.pdf", foreground=theme.TEXT_MUTED)

    def _on_page_size_change(self, event=None):
        if self.page_size_var.get().lower() == "custom":
            self.custom_size_row.pack(fill=tk.X, pady=(2, 4), after=self.custom_size_row.master.winfo_children()[1])
        else:
            self.custom_size_row.pack_forget()
        self.on_layout_change_callback()

    def _on_margin_preset_change(self, event=None):
        preset = self.margin_mode_var.get()
        if preset in MARGIN_PRESETS_MM:
            mx, mt, mb, px, py = MARGIN_PRESETS_MM[preset]
            self.mx_var.set(mx)
            self.mt_var.set(mt)
            self.mb_var.set(mb)
            self.px_var.set(px)
            self.py_var.set(py)
        self.on_layout_change_callback()

    def _on_custom_margin_edit(self):
        if self.margin_mode_var.get() != "Custom":
            self.margin_mode_var.set("Custom")
        self.on_layout_change_callback()

    def _on_mode_change(self):
        if self.input_mode_var.get() == "folder":
            self.roster_frame.pack_forget()
            self.folder_frame.pack(fill=tk.X)
            self.folder_path_var.set(self.saved_folder_path)
        else:
            curr = self.folder_path_var.get().strip()
            if curr:
                self.saved_folder_path = curr
            self.folder_frame.pack_forget()
            self.roster_frame.pack(fill=tk.X)
            self._refresh_roster_view()

    def _browse_folder(self):
        initial = self.saved_folder_path if os.path.isdir(self.saved_folder_path) else os.path.expanduser("~")
        path = filedialog.askdirectory(title="Select Folder with Files", initialdir=initial)
        if path:
            abs_p = os.path.abspath(path)
            self.saved_folder_path = abs_p
            self.folder_path_var.set(abs_p)

    def _add_files_to_roster(self):
        initial = self.saved_folder_path if os.path.isdir(self.saved_folder_path) else os.path.expanduser("~")
        all_exts = " ".join(f"*{ext}" for ext in sorted(SUPPORTED_EXTENSIONS))
        doc_exts = " ".join(f"*{ext}" for ext in sorted(DOCUMENT_EXTENSIONS))
        img_exts = " ".join(f"*{ext}" for ext in sorted(IMAGE_EXTENSIONS))
        files = filedialog.askopenfilenames(
            title="Select PDF, Document, and Image Files",
            initialdir=initial,
            filetypes=[
                ("Supported Files", all_exts),
                ("Document Files", doc_exts),
                ("Image Files", img_exts),
                ("All Files", "*.*"),
            ],
        )
        if files:
            for f in files:
                abs_f = os.path.abspath(f)
                if abs_f not in self.saved_files_list:
                    self.saved_files_list.append(abs_f)
            self._refresh_roster_view()

    def _remove_from_roster(self):
        for idx in reversed(list(self.roster_listbox.curselection())):
            del self.saved_files_list[idx]
        self._refresh_roster_view()

    def _clear_roster(self):
        self.saved_files_list.clear()
        self._refresh_roster_view()

    def _move_roster(self, delta: int):
        selected = sorted(self.roster_listbox.curselection())
        if not selected:
            return
        if (delta < 0 and selected[0] == 0) or (delta > 0 and selected[-1] == len(self.saved_files_list) - 1):
            return
        order = selected if delta < 0 else list(reversed(selected))
        new_sel = []
        for idx in order:
            t = idx + delta
            self.saved_files_list[idx], self.saved_files_list[t] = self.saved_files_list[t], self.saved_files_list[idx]
            new_sel.append(t)
        self._refresh_roster_view()
        for idx in new_sel:
            self.roster_listbox.selection_set(idx)
        if new_sel:
            self.roster_listbox.see(new_sel[0])

    def _sort_roster(self, reverse: bool = False):
        if len(self.saved_files_list) < 2:
            return
        self.saved_files_list.sort(key=lambda p: os.path.basename(p).lower(), reverse=reverse)
        self._refresh_roster_view()

    def _refresh_roster_view(self):
        self.roster_listbox.delete(0, tk.END)
        for f in self.saved_files_list:
            self.roster_listbox.insert(tk.END, os.path.basename(f))
        self.roster_count_lbl.configure(text=f"Selected Files ({len(self.saved_files_list)})")

    def _browse_output(self):
        cur = self.output_dir_var.get().strip()
        initial = cur if os.path.isdir(cur) else os.path.expanduser("~")
        path = filedialog.askdirectory(title="Select Output Folder", initialdir=initial)
        if path:
            self.output_dir_var.set(os.path.abspath(path))

    # --- Public Getters ---

    def get_show_file_titles(self) -> bool:
        return bool(self.show_file_titles_var.get())

    def get_output_config(self):
        return self.output_dir_var.get().strip(), self.output_name_var.get().strip()

    def get_selected_pdf_paths(self) -> List[str]:
        if self.input_mode_var.get() == "folder":
            folder = self.folder_path_var.get().strip()
            self.saved_folder_path = folder
            if not os.path.isdir(folder):
                messagebox.showerror("Invalid Folder", f"The folder does not exist:\n{folder}")
                return []
            return [
                os.path.join(folder, f)
                for f in sorted(os.listdir(folder))
                if os.path.splitext(f)[1].lower() in SUPPORTED_EXTENSIONS
                and os.path.isfile(os.path.join(folder, f))
            ]
        return [
            p for p in self.saved_files_list
            if os.path.isfile(p) and os.path.splitext(p)[1].lower() in SUPPORTED_EXTENSIONS
        ]

    def get_full_layout_settings(self) -> Dict[str, Any]:
        try:
            cols = max(1, int(self.cols_var.get()))
            rows = max(1, int(self.rows_var.get()))
        except tk.TclError:
            cols, rows = 4, 3
        try:
            cw, ch = float(self.custom_w_var.get()), float(self.custom_h_var.get())
        except tk.TclError:
            cw, ch = 210.0, 297.0
        try:
            mx, mt, mb, px, py = (
                float(self.mx_var.get()),
                float(self.mt_var.get()),
                float(self.mb_var.get()),
                float(self.px_var.get()),
                float(self.py_var.get()),
            )
        except tk.TclError:
            mx, mt, mb, px, py = MARGIN_PRESETS_MM["Minimal"]

        return {
            "cols": cols,
            "rows": rows,
            "landscape": bool(self.landscape_var.get()),
            "page_size": self.page_size_var.get(),
            "custom_w_mm": cw,
            "custom_h_mm": ch,
            "margin_mode": self.margin_mode_var.get(),
            "margin_x_mm": mx,
            "margin_top_mm": mt,
            "margin_bottom_mm": mb,
            "padding_x_mm": px,
            "padding_y_mm": py,
            "show_file_titles": bool(self.show_file_titles_var.get()),
            "show_page_numbers": bool(self.show_page_numbers_var.get()),
            "embed_searchable_text": bool(self.embed_text_var.get()),
        }

    def get_layout_config(self):
        s = self.get_full_layout_settings()
        return s["cols"], s["rows"], s["landscape"], s["margin_mode"].lower()

    def focus_filename_entry(self):
        self.filename_entry.focus_set()
        self.filename_hint.configure(text="Filename is required before compiling!", foreground=theme.DANGER_FG)
