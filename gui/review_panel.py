import platform
import tkinter as tk
from tkinter import ttk
from typing import List, Dict, Any, Callable, Set, Optional
from PIL import Image, ImageTk

from core.annotations import render_slide_with_annotations
from core.layout_config import SLIDE_SIZE_PRESETS, SectionConfig
from core.pdf_processor import search_slides_text
from gui import theme
from gui.slide_editor import SlideEditorDialog


class SlideReviewPanel(ttk.Frame):
    """
    Soft-UI Slide Review panel with:
    - Large interactive slide viewer (double-click to open Slide Editor)
    - Compact icon-driven selection, reorder, special slide size & section controls
    - Toggleable PDF Text Reader & Live Search drawer
    - Filmstrip with drag-to-select, kept/skip badges, size/edit indicators
    """

    def __init__(
        self,
        parent,
        on_compile_callback: Callable[[], None],
        on_status_msg: Callable[[str], None],
        on_slides_changed: Optional[Callable[[], None]] = None,
        get_sections_fn: Optional[Callable[[], List[SectionConfig]]] = None,
    ):
        super().__init__(parent, takefocus=True)
        self.on_compile_callback = on_compile_callback
        self.on_status_msg = on_status_msg
        self.on_slides_changed = on_slides_changed or (lambda: None)
        self.get_sections_fn = get_sections_fn or (lambda: [])

        self.raw_slides: List[Dict[str, Any]] = []
        self.current_idx: int = 0
        self.anchor_idx: int = 0
        self.selected_indices: Set[int] = set()
        self.drag_start_idx: Optional[int] = None
        self.is_dragging: bool = False

        self._thumb_img_refs: List[ImageTk.PhotoImage] = []
        self._big_tk_img: Optional[ImageTk.PhotoImage] = None
        self._resize_timer: Optional[str] = None
        self._text_drawer_open = False
        self._search_results: List[int] = []

        self.slide_size_var = tk.StringVar(value=SLIDE_SIZE_PRESETS["1x1"][0])
        self.section_assign_var = tk.StringVar(value="Default")
        self.search_var = tk.StringVar(value="")

        self._size_label_to_key = {v[0]: k for k, v in SLIDE_SIZE_PRESETS.items()}
        self._size_key_to_label = {k: v[0] for k, v in SLIDE_SIZE_PRESETS.items()}
        self._section_label_to_id: Dict[str, Optional[str]] = {"Default": None}

        self._build_ui()

    def _build_ui(self):
        # Bottom Filmstrip card
        strip_card = theme.SoftCard(self, padding=5, bg=theme.BG_FILMSTRIP)
        strip_card.pack(side=tk.BOTTOM, fill=tk.X, padx=8, pady=(0, 8))

        self.canvas = tk.Canvas(strip_card.body, height=112, bg=theme.BG_FILMSTRIP, highlightthickness=0)
        self.canvas.pack(fill=tk.X)
        self.filmstrip_scrollbar = ttk.Scrollbar(strip_card.body, orient=tk.HORIZONTAL, command=self.canvas.xview)
        self.filmstrip_scrollbar.pack(fill=tk.X, pady=(2, 0))
        self.canvas.config(xscrollcommand=self.filmstrip_scrollbar.set)

        self.filmstrip_inner = tk.Frame(self.canvas, bg=theme.BG_FILMSTRIP)
        self._filmstrip_window = self.canvas.create_window((0, 0), window=self.filmstrip_inner, anchor="nw")
        self.filmstrip_inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))

        for ev in ("<MouseWheel>", "<Shift-MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.bind(ev, self._h_scroll)

        # Toolbar card (2 compact icon-driven rows)
        tb_card = theme.SoftCard(self, padding=6)
        tb_card.pack(side=tk.BOTTOM, fill=tk.X, padx=8, pady=(0, 6))
        tb = tb_card.body

        # Row 1: Action buttons packed FIRST on right so they never clip, then slide info on left
        r1 = tk.Frame(tb, bg=theme.BG_CARD)
        r1.pack(fill=tk.X, pady=(0, 4))

        self.compile_btn = ttk.Button(
            r1,
            text="Compile",
            image=theme.get_icon("export", 15, "#FFFFFF"),
            compound=tk.LEFT,
            style="Accent.TButton",
            command=self.on_compile_callback,
            state=tk.DISABLED,
            takefocus=0,
        )
        self.compile_btn.pack(side=tk.RIGHT, padx=(4, 0))
        theme.attach_tooltip(self.compile_btn, "Compile kept slides into handout PDF")

        self.text_toggle_btn = ttk.Button(
            r1,
            text="Text",
            image=theme.get_icon("search", 14, theme.ACCENT),
            compound=tk.LEFT,
            style="Soft.TButton",
            command=self._toggle_text_drawer,
            takefocus=0,
        )
        self.text_toggle_btn.pack(side=tk.RIGHT, padx=2)
        theme.attach_tooltip(self.text_toggle_btn, "Read & search PDF text inside slides")

        self.edit_btn = ttk.Button(
            r1,
            text="Edit",
            image=theme.get_icon("edit", 14, theme.ACCENT),
            compound=tk.LEFT,
            style="Soft.TButton",
            command=self.open_slide_editor,
            state=tk.DISABLED,
            takefocus=0,
        )
        self.edit_btn.pack(side=tk.RIGHT, padx=2)
        theme.attach_tooltip(self.edit_btn, "Add text, images, highlights, or arrows to this slide (or double-click slide)")

        self.slide_info_lbl = ttk.Label(r1, text="No slides loaded", style="CardTitle.TLabel")
        self.slide_info_lbl.pack(side=tk.LEFT, padx=(2, 6), fill=tk.X, expand=True)

        # Row 2: Compact icon tools + Special Slide Size + Section dropdown
        r2 = tk.Frame(tb, bg=theme.BG_CARD)
        r2.pack(fill=tk.X)

        self.sel_count_lbl = ttk.Label(r2, text="0 sel", style="CardMuted.TLabel")
        self.sel_count_lbl.pack(side=tk.LEFT, padx=(2, 6))

        for icon_n, tip, cmd, color in [
            ("select_all", "Select all slides", self.select_all, theme.TEXT_PRIMARY),
            ("invert", "Invert selection", self.invert_selection, theme.TEXT_PRIMARY),
            ("keep", "Keep selected slides", lambda: self.set_selected_keep_state(True), theme.SUCCESS_FG),
            ("skip", "Skip selected slides", lambda: self.set_selected_keep_state(False), theme.DANGER_FG),
        ]:
            b = ttk.Button(r2, image=theme.get_icon(icon_n, 14, color), style="Soft.TButton", command=cmd, takefocus=0)
            b.pack(side=tk.LEFT, padx=1)
            theme.attach_tooltip(b, tip)

        ttk.Separator(r2, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)

        for icon_n, tip, cmd in [
            ("to_start", "Move selected slide(s) to start", lambda: self.move_to_edge(start=True)),
            ("left", "Move selected slide(s) left", lambda: self.move_selected_slides(-1)),
            ("right", "Move selected slide(s) right", lambda: self.move_selected_slides(1)),
            ("to_end", "Move selected slide(s) to end", lambda: self.move_to_edge(start=False)),
            ("sort_az", "Sort slides by filename & page", self.sort_slides_by_name),
            ("reverse", "Reverse slide order", self.reverse_slides),
        ]:
            b = ttk.Button(r2, image=theme.get_icon(icon_n, 14, theme.TEXT_PRIMARY), style="Soft.TButton", command=cmd, takefocus=0)
            b.pack(side=tk.LEFT, padx=1)
            theme.attach_tooltip(b, tip)

        ttk.Separator(r2, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)

        tk.Label(r2, image=theme.get_icon("star", 13, theme.WARNING), bg=theme.BG_CARD).pack(side=tk.LEFT, padx=(0, 2))
        self.size_combo = ttk.Combobox(
            r2,
            textvariable=self.slide_size_var,
            values=[v[0] for v in SLIDE_SIZE_PRESETS.values()],
            state="readonly",
            width=12,
        )
        self.size_combo.pack(side=tk.LEFT, padx=(0, 6))
        self.size_combo.bind("<<ComboboxSelected>>", self._on_apply_slide_size)
        theme.attach_tooltip(self.size_combo, "Special slide size multiplier in handout grid")

        tk.Label(r2, image=theme.get_icon("sections", 13, theme.ACCENT), bg=theme.BG_CARD).pack(side=tk.LEFT, padx=(0, 2))
        self.section_combo = ttk.Combobox(
            r2,
            textvariable=self.section_assign_var,
            values=["Default"],
            state="readonly",
            width=12,
        )
        self.section_combo.pack(side=tk.LEFT)
        self.section_combo.bind("<<ComboboxSelected>>", self._on_apply_section)
        theme.attach_tooltip(self.section_combo, "Assign selected slide(s) to a document section")

        # Main middle area: Viewer + optional Text Search drawer
        self.mid_frame = tk.Frame(self, bg=theme.BG_APP)
        self.mid_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=8, pady=(8, 6))

        self.viewer_card = theme.SoftCard(self.mid_frame, padding=8, bg=theme.SUCCESS_BG)
        self.viewer_card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.viewer_container = self.viewer_card.body

        self.big_img_lbl = tk.Label(self.viewer_container, bg=theme.SUCCESS_BG, anchor="center", cursor="hand2")
        self.big_img_lbl.pack(fill=tk.BOTH, expand=True)
        self.big_img_lbl.bind("<Double-Button-1>", lambda e: self.open_slide_editor())
        self.viewer_container.bind("<Configure>", self._on_viewer_resize)

        # Toggleable Text Reader & Search drawer
        self.text_drawer = theme.SoftCard(self.mid_frame, padding=8, width=280)
        self.text_drawer.pack_propagate(False)
        db = self.text_drawer.body

        dhdr = tk.Frame(db, bg=theme.BG_CARD)
        dhdr.pack(fill=tk.X, pady=(0, 4))
        tk.Label(dhdr, image=theme.get_icon("text", 14, theme.ACCENT), bg=theme.BG_CARD).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Label(dhdr, text="PDF Text & Search", style="CardTitle.TLabel").pack(side=tk.LEFT)
        ttk.Button(dhdr, image=theme.get_icon("close", 12, theme.TEXT_MUTED), style="Soft.TButton", command=self._toggle_text_drawer, takefocus=0).pack(side=tk.RIGHT)

        srow = tk.Frame(db, bg=theme.BG_CARD)
        srow.pack(fill=tk.X, pady=(0, 4))
        self.search_entry = ttk.Entry(srow, textvariable=self.search_var)
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        self.search_var.trace_add("write", lambda *_: self._run_text_search())

        self.search_listbox = tk.Listbox(
            db,
            height=4,
            bg=theme.BG_INPUT,
            fg=theme.TEXT_PRIMARY,
            selectbackground=theme.ACCENT,
            selectforeground="#FFFFFF",
            relief="flat",
            highlightthickness=1,
            highlightbackground=theme.BORDER_SOFT,
            font=theme.FONT_SMALL,
        )
        self.search_listbox.pack(fill=tk.X, pady=(0, 6))
        self.search_listbox.bind("<<ListboxSelect>>", self._on_search_hit_click)

        ttk.Label(db, text="Current Slide Text:", style="CardMuted.TLabel").pack(anchor="w", pady=(0, 2))
        self.slide_text_box = tk.Text(
            db,
            wrap=tk.WORD,
            bg=theme.BG_INPUT,
            fg=theme.TEXT_PRIMARY,
            relief="flat",
            highlightthickness=1,
            highlightbackground=theme.BORDER_SOFT,
            font=theme.FONT_SMALL,
            padx=6,
            pady=6,
        )
        self.slide_text_box.pack(fill=tk.BOTH, expand=True)

        for w in (self, self.viewer_container, self.big_img_lbl, self.canvas, self.filmstrip_inner, tb, r1, r2):
            w.bind("<Button-1>", lambda e: self.clear_input_focus(), add="+")

        self.after(100, self._setup_global_keybindings)

    # --- Text Drawer & Search ---

    def _toggle_text_drawer(self):
        self._text_drawer_open = not self._text_drawer_open
        if self._text_drawer_open:
            self.text_drawer.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))
            self._update_text_drawer()
            self._run_text_search()
        else:
            self.text_drawer.pack_forget()

    def _run_text_search(self):
        if not self._text_drawer_open:
            return
        self.search_listbox.delete(0, tk.END)
        self._search_results = []
        q = self.search_var.get().strip()
        if not q:
            return
        hits = search_slides_text(self.raw_slides, q)
        for idx, snippet in hits:
            self._search_results.append(idx)
            self.search_listbox.insert(tk.END, f"#{idx + 1}: {snippet}")

    def _on_search_hit_click(self, event=None):
        sel = self.search_listbox.curselection()
        if not sel:
            return
        target_idx = self._search_results[sel[0]]
        if 0 <= target_idx < len(self.raw_slides):
            self.current_idx = target_idx
            self.anchor_idx = target_idx
            self.selected_indices = {target_idx}
            self.update_active_slide_display()
            self._scroll_to_active()

    def _update_text_drawer(self):
        if not self._text_drawer_open or not self.raw_slides:
            return
        slide = self.raw_slides[self.current_idx]
        txt = str(slide.get("text", "") or "").strip()
        self.slide_text_box.configure(state=tk.NORMAL)
        self.slide_text_box.delete("1.0", tk.END)
        self.slide_text_box.insert("1.0", txt if txt else "(No selectable text found on this slide — image or scanned page.)")
        self.slide_text_box.configure(state=tk.DISABLED)

    # --- Sections & Special Slide Size ---

    def refresh_sections_list(self):
        sections = self.get_sections_fn()
        self._section_label_to_id = {"Default": None}
        labels = ["Default"]
        for s in sections:
            lbl = s.name
            while lbl in self._section_label_to_id:
                lbl += " "
            self._section_label_to_id[lbl] = s.section_id
            labels.append(lbl)
        self.section_combo.configure(values=labels)
        if self.raw_slides and 0 <= self.current_idx < len(self.raw_slides):
            sec_id = self.raw_slides[self.current_idx].get("section_id")
            match = next((k for k, v in self._section_label_to_id.items() if v == sec_id), "Default")
            self.section_assign_var.set(match)

    def _on_apply_slide_size(self, event=None):
        if not self.raw_slides:
            return
        key = self._size_label_to_key.get(self.slide_size_var.get(), "1x1")
        for i in (self.selected_indices or {self.current_idx}):
            self.raw_slides[i]["size_preset"] = key
        self._update_selection_visuals()
        self.on_slides_changed()
        self.on_status_msg(f"Set slide size to {SLIDE_SIZE_PRESETS[key][0]} for {len(self.selected_indices or {self.current_idx})} slide(s).")

    def _on_apply_section(self, event=None):
        if not self.raw_slides:
            return
        sec_id = self._section_label_to_id.get(self.section_assign_var.get(), None)
        for i in (self.selected_indices or {self.current_idx}):
            self.raw_slides[i]["section_id"] = sec_id
        self._update_selection_visuals()
        self.on_slides_changed()
        self.on_status_msg(f"Assigned section '{self.section_assign_var.get()}' to selected slide(s).")

    # --- Slide Editor ---

    def open_slide_editor(self):
        if not self.raw_slides or not (0 <= self.current_idx < len(self.raw_slides)):
            return
        slide = self.raw_slides[self.current_idx]

        def _after_save():
            self._render_filmstrip()
            self.update_active_slide_display()
            self.on_slides_changed()
            self.on_status_msg(f"Saved {len(slide.get('annotations', []))} annotation(s) on slide #{self.current_idx + 1}.")

        SlideEditorDialog(self.winfo_toplevel(), slide, on_save=_after_save)

    # --- Keybindings & Scroll ---

    def _setup_global_keybindings(self):
        top = self.winfo_toplevel()
        for pat in ("<Left>", "<Right>", "<Shift-Left>", "<Shift-Right>", "<Control-Shift-Left>", "<Control-Shift-Right>"):
            top.bind(pat, self._handle_arrow_key, add="+")

    def _handle_arrow_key(self, event):
        if not self.raw_slides:
            return
        focused = self.focus_get()
        if isinstance(focused, (tk.Entry, ttk.Entry, tk.Text, ttk.Combobox, tk.Listbox)):
            return
        if event.keysym not in ("Left", "Right"):
            return
        delta = -1 if event.keysym == "Left" else 1
        is_shift = bool(event.state & 0x0001)
        is_ctrl = bool(event.state & 0x0004) or bool(event.state & 0x20000)
        self.nav_slide(delta, extend_selection=is_shift, preserve_ctrl=(is_shift and is_ctrl))
        return "break"

    def clear_input_focus(self):
        self.winfo_toplevel().focus_set()

    def _h_scroll(self, event):
        if event.num == 4:
            self.canvas.xview_scroll(-1, "units")
        elif event.num == 5:
            self.canvas.xview_scroll(1, "units")
        elif hasattr(event, "delta"):
            self.canvas.xview_scroll(int(-1 * (event.delta / 120)) if platform.system() == "Windows" else int(-1 * event.delta), "units")

    def _bind_filmstrip_scroll(self, widget: tk.Widget):
        for ev in ("<MouseWheel>", "<Shift-MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(ev, self._h_scroll)
        for child in widget.winfo_children():
            self._bind_filmstrip_scroll(child)

    def _on_viewer_resize(self, event):
        if not self.raw_slides:
            return
        if self._resize_timer:
            self.after_cancel(self._resize_timer)
        self._resize_timer = self.after(60, self.update_active_slide_display)

    # --- Loading ---

    def load_slides(self, slides: List[Dict[str, Any]]):
        self.raw_slides = slides
        self.current_idx = 0
        self.anchor_idx = 0
        self.selected_indices = {0} if slides else set()
        self.refresh_sections_list()

        if slides:
            self.compile_btn.configure(state=tk.NORMAL)
            self.edit_btn.configure(state=tk.NORMAL)
            self._render_filmstrip()
            self.update_active_slide_display()
            self._scroll_to_active()
            self._update_text_drawer()
            self._run_text_search()
        else:
            self.compile_btn.configure(state=tk.DISABLED)
            self.edit_btn.configure(state=tk.DISABLED)
            self.slide_info_lbl.configure(text="No slides loaded")
            self.sel_count_lbl.configure(text="0 sel")
            self.big_img_lbl.configure(image="", bg=theme.BG_CARD_ALT)
            self._thumb_img_refs.clear()
            for w in self.filmstrip_inner.winfo_children():
                w.destroy()

    def append_slides(self, new_slides: List[Dict[str, Any]]):
        if not new_slides:
            return
        if not self.raw_slides:
            self.load_slides(new_slides)
            return
        self.raw_slides.extend(new_slides)
        self.compile_btn.configure(state=tk.NORMAL)
        self.edit_btn.configure(state=tk.NORMAL)
        self._render_filmstrip()
        self.update_active_slide_display()
        self.on_slides_changed()

    # --- Filmstrip ---

    def _render_filmstrip(self):
        for w in self.filmstrip_inner.winfo_children():
            w.destroy()
        self._thumb_img_refs.clear()

        for idx, slide in enumerate(self.raw_slides):
            card = tk.Frame(self.filmstrip_inner, bd=2, relief="solid", bg=theme.BORDER_SHADOW, cursor="hand2")
            card.pack(side=tk.LEFT, padx=3, pady=3)

            base = slide["img"]
            anns = slide.get("annotations") or []
            thumb_src = render_slide_with_annotations(base, anns) if anns else base
            thumb = thumb_src.copy()
            thumb.thumbnail((96, 66), Image.Resampling.LANCZOS)
            tk_thumb = ImageTk.PhotoImage(thumb)
            self._thumb_img_refs.append(tk_thumb)

            img_lbl = tk.Label(card, image=tk_thumb, bg="#FFFFFF", cursor="hand2")
            img_lbl.pack(padx=1, pady=(1, 0))

            status_lbl = tk.Label(card, text=str(idx + 1), font=theme.FONT_SMALL_BOLD, cursor="hand2", pady=1)
            status_lbl.pack(fill=tk.X, padx=1, pady=(0, 1))

            for w in (card, img_lbl, status_lbl):
                w.bind("<ButtonPress-1>", lambda e, i=idx: self._on_thumb_press(e, i))
                w.bind("<B1-Motion>", self._on_thumb_motion)
                w.bind("<ButtonRelease-1>", self._on_thumb_release)
                w.bind("<Double-Button-1>", lambda e, i=idx: self._open_editor_for(i))

            self._bind_filmstrip_scroll(card)
            slide["thumb_card"] = card
            slide["status_lbl"] = status_lbl

        self._update_selection_visuals()

    def _open_editor_for(self, idx: int):
        if 0 <= idx < len(self.raw_slides):
            self.current_idx = idx
            self.selected_indices = {idx}
            self.open_slide_editor()

    # --- Mouse Selection ---

    def _on_thumb_press(self, event, idx: int):
        self.clear_input_focus()
        self.drag_start_idx = idx
        self.is_dragging = False
        is_shift = bool(event.state & 0x0001)
        is_ctrl = bool(event.state & 0x0004) or bool(event.state & 0x20000)

        if is_shift:
            s, e = min(self.anchor_idx, idx), max(self.anchor_idx, idx)
            rng = set(range(s, e + 1))
            self.selected_indices = (self.selected_indices | rng) if is_ctrl else rng
            self.current_idx = idx
        elif is_ctrl:
            if idx in self.selected_indices and len(self.selected_indices) > 1:
                self.selected_indices.discard(idx)
            else:
                self.selected_indices.add(idx)
            self.anchor_idx = idx
            self.current_idx = idx
        else:
            self.selected_indices = {idx}
            self.anchor_idx = idx
            self.current_idx = idx

        self.update_active_slide_display()

    def _on_thumb_motion(self, event):
        if self.drag_start_idx is None or not self.raw_slides:
            return
        self.is_dragging = True
        hovered = self._slide_at_x(event.x_root)
        if hovered is not None and hovered != self.current_idx:
            s, e = min(self.drag_start_idx, hovered), max(self.drag_start_idx, hovered)
            self.selected_indices = set(range(s, e + 1))
            self.current_idx = hovered
            self.update_active_slide_display()
            self._scroll_to_active()

    def _on_thumb_release(self, event):
        if self.is_dragging:
            self.anchor_idx = self.current_idx
        self.drag_start_idx = None
        self.is_dragging = False

    def _slide_at_x(self, x_root: int) -> Optional[int]:
        for idx, slide in enumerate(self.raw_slides):
            card = slide.get("thumb_card")
            if card and card.winfo_exists():
                cx = card.winfo_rootx()
                if cx <= x_root <= cx + card.winfo_width():
                    return idx
        return None

    # --- Batch & Reorder Actions ---

    def select_all(self):
        if not self.raw_slides:
            return
        self.selected_indices = set(range(len(self.raw_slides)))
        self._refresh_ui()

    def clear_selection(self):
        if not self.raw_slides:
            return
        self.selected_indices = {self.current_idx}
        self._refresh_ui()

    def invert_selection(self):
        if not self.raw_slides:
            return
        inv = set(range(len(self.raw_slides))) - self.selected_indices
        self.selected_indices = inv if inv else {self.current_idx}
        self._refresh_ui()

    def set_selected_keep_state(self, keep: bool):
        if not self.raw_slides:
            return
        for i in self.selected_indices:
            self.raw_slides[i]["kept"] = keep
        self._refresh_ui()
        self.on_slides_changed()

    def toggle_keep(self):
        if not self.raw_slides:
            return
        targets = self.selected_indices or {self.current_idx}
        new_state = not all(self.raw_slides[i]["kept"] for i in targets)
        for i in targets:
            self.raw_slides[i]["kept"] = new_state
        self._refresh_ui()
        self.on_slides_changed()

    def move_selected_slides(self, delta: int):
        if len(self.raw_slides) < 2 or not self.selected_indices:
            return
        selected = sorted(self.selected_indices)
        if (delta < 0 and selected[0] == 0) or (delta > 0 and selected[-1] == len(self.raw_slides) - 1):
            return
        order = selected if delta < 0 else list(reversed(selected))
        new_sel = set()
        for idx in order:
            t = idx + delta
            self.raw_slides[idx], self.raw_slides[t] = self.raw_slides[t], self.raw_slides[idx]
            new_sel.add(t)
        self.selected_indices = new_sel
        self.current_idx = max(0, min(len(self.raw_slides) - 1, self.current_idx + delta))
        self.anchor_idx = max(0, min(len(self.raw_slides) - 1, self.anchor_idx + delta))
        self._render_filmstrip()
        self.update_active_slide_display()
        self._scroll_to_active()
        self.on_slides_changed()

    def move_to_edge(self, start: bool = True):
        if len(self.raw_slides) < 2 or not self.selected_indices:
            return
        sel = sorted(self.selected_indices)
        chosen = [self.raw_slides[i] for i in sel]
        rest = [s for i, s in enumerate(self.raw_slides) if i not in self.selected_indices]
        if start:
            self.raw_slides = chosen + rest
            self.selected_indices = set(range(len(chosen)))
            self.current_idx = 0
        else:
            self.raw_slides = rest + chosen
            offset = len(rest)
            self.selected_indices = set(range(offset, offset + len(chosen)))
            self.current_idx = len(self.raw_slides) - 1
        self.anchor_idx = self.current_idx
        self._render_filmstrip()
        self.update_active_slide_display()
        self._scroll_to_active()
        self.on_slides_changed()

    def sort_slides_by_name(self):
        if len(self.raw_slides) < 2:
            return
        self.raw_slides.sort(key=lambda s: (s["file_name"].lower(), s["slide_num"]))
        self.current_idx = 0
        self.anchor_idx = 0
        self.selected_indices = {0}
        self._render_filmstrip()
        self.update_active_slide_display()
        self._scroll_to_active()
        self.on_slides_changed()

    def reverse_slides(self):
        if len(self.raw_slides) < 2:
            return
        total = len(self.raw_slides)
        self.raw_slides.reverse()
        self.current_idx = total - 1 - self.current_idx
        self.anchor_idx = total - 1 - self.anchor_idx
        self.selected_indices = {total - 1 - i for i in self.selected_indices}
        self._render_filmstrip()
        self.update_active_slide_display()
        self._scroll_to_active()
        self.on_slides_changed()

    def nav_slide(self, delta: int, extend_selection: bool = False, preserve_ctrl: bool = False):
        if not self.raw_slides:
            return
        new_idx = self.current_idx + delta
        if 0 <= new_idx < len(self.raw_slides):
            self.current_idx = new_idx
            if extend_selection:
                s, e = min(self.anchor_idx, self.current_idx), max(self.anchor_idx, self.current_idx)
                rng = set(range(s, e + 1))
                self.selected_indices = (self.selected_indices | rng) if preserve_ctrl else rng
            else:
                self.anchor_idx = new_idx
                self.selected_indices = {new_idx}
            self._refresh_ui()
            self._scroll_to_active()

    # --- Display Refresh ---

    def _refresh_ui(self):
        self.update_active_slide_display()
        self.filmstrip_inner.update_idletasks()

    def _scroll_to_active(self):
        if not self.raw_slides:
            return
        self.canvas.xview_moveto(max(0.0, (self.current_idx / len(self.raw_slides)) - 0.08))

    def update_active_slide_display(self):
        if not self.raw_slides or not (0 <= self.current_idx < len(self.raw_slides)):
            return

        slide = self.raw_slides[self.current_idx]
        total = len(self.raw_slides)
        kept_cnt = sum(1 for s in self.raw_slides if s.get("kept", True))
        fname = slide["file_name"]
        short_name = fname if len(fname) <= 18 else fname[:15] + "…"
        self.slide_info_lbl.configure(text=f"{short_name} #{slide['slide_num']}  ({kept_cnt}/{total} kept)")
        self.sel_count_lbl.configure(text=f"{len(self.selected_indices)} sel")

        # Sync dropdowns with current slide
        sz_key = slide.get("size_preset", "1x1")
        self.slide_size_var.set(self._size_key_to_label.get(sz_key, SLIDE_SIZE_PRESETS["1x1"][0]))
        sec_id = slide.get("section_id")
        match_lbl = next((k for k, v in self._section_label_to_id.items() if v == sec_id), "Default")
        self.section_assign_var.set(match_lbl)

        avail_w = max(160, self.viewer_container.winfo_width() - 16)
        avail_h = max(140, self.viewer_container.winfo_height() - 16)
        anns = slide.get("annotations") or []
        disp = render_slide_with_annotations(slide["img"], anns) if anns else slide["img"].copy()
        disp.thumbnail((avail_w, avail_h), Image.Resampling.LANCZOS)
        self._big_tk_img = ImageTk.PhotoImage(disp)

        bg = theme.SUCCESS_BG if slide.get("kept", True) else theme.DANGER_BG
        self.viewer_card.inner.configure(bg=bg)
        self.viewer_container.configure(bg=bg)
        self.big_img_lbl.configure(image=self._big_tk_img, bg=bg)

        self._update_selection_visuals()
        self._update_text_drawer()

    def _update_selection_visuals(self):
        for idx, slide in enumerate(self.raw_slides):
            card = slide.get("thumb_card")
            lbl = slide.get("status_lbl")
            if not card or not lbl or not card.winfo_exists():
                continue

            is_kept = slide.get("kept", True)
            badge_bg = theme.SUCCESS_BG if is_kept else theme.DANGER_BG
            badge_fg = theme.SUCCESS_FG if is_kept else theme.DANGER_FG

            tags = [str(idx + 1)]
            sz = slide.get("size_preset", "1x1")
            if sz != "1x1":
                tags.append("FULL" if sz == "full" else sz)
            if slide.get("annotations"):
                tags.append("✎")
            lbl.configure(bg=badge_bg, fg=badge_fg, text=" ".join(tags))

            if idx == self.current_idx:
                card.configure(bg=theme.ACCENT, bd=3)
            elif idx in self.selected_indices:
                card.configure(bg=theme.WARNING, bd=3)
            else:
                card.configure(bg=theme.BORDER_SHADOW, bd=2)
