import tkinter as tk
from tkinter import ttk
from typing import Callable, List, Optional, Dict, Any
from PIL import ImageTk

from core.layout_config import SectionConfig, resolve_page_size_mm
from core.pdf_processor import generate_layout_preview
from gui import theme


class LayoutPreviewPanel(ttk.Frame):
    """
    Dynamic multi-page handout preview panel.
    Shows schematic grid when no slides are loaded, and actual packed pages with
    real slides, special spans, annotations, section headers, and margins once loaded.
    """

    def __init__(
        self,
        parent,
        get_settings_fn: Callable[[], Dict[str, Any]],
        get_slides_fn: Optional[Callable[[], List[Dict[str, Any]]]] = None,
        get_sections_fn: Optional[Callable[[], List[SectionConfig]]] = None,
    ):
        super().__init__(parent)
        self.get_settings_fn = get_settings_fn
        self.get_slides_fn = get_slides_fn or (lambda: [])
        self.get_sections_fn = get_sections_fn or (lambda: [])

        self._page_idx = 0
        self._total_pages = 1
        self._tk_img = None
        self._resize_timer = None

        self._build_ui()

    def _build_ui(self):
        # Top preview bar card
        bar_card = theme.SoftCard(self, padding=6)
        bar_card.pack(fill=tk.X, padx=8, pady=(8, 6))
        bar = bar_card.body

        self.prev_btn = ttk.Button(
            bar,
            image=theme.get_icon("prev_page", 15, theme.TEXT_PRIMARY),
            style="Soft.TButton",
            command=lambda: self._change_page(-1),
            takefocus=0,
        )
        self.prev_btn.pack(side=tk.LEFT, padx=(0, 4))
        theme.attach_tooltip(self.prev_btn, "Previous preview page")

        self.page_lbl = ttk.Label(bar, text="Page 1 / 1", style="CardTitle.TLabel")
        self.page_lbl.pack(side=tk.LEFT, padx=6)

        self.next_btn = ttk.Button(
            bar,
            image=theme.get_icon("next_page", 15, theme.TEXT_PRIMARY),
            style="Soft.TButton",
            command=lambda: self._change_page(1),
            takefocus=0,
        )
        self.next_btn.pack(side=tk.LEFT, padx=(4, 12))
        theme.attach_tooltip(self.next_btn, "Next preview page")

        self.meta_lbl = ttk.Label(bar, text="Schematic Grid", style="CardMuted.TLabel")
        self.meta_lbl.pack(side=tk.RIGHT, padx=4)

        # Preview canvas card
        preview_card = theme.SoftCard(self, padding=10, bg=theme.BG_FILMSTRIP)
        preview_card.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        self.container = preview_card.body
        self.preview_lbl = tk.Label(self.container, bg=theme.BG_FILMSTRIP, anchor="center")
        self.preview_lbl.pack(fill=tk.BOTH, expand=True)

        self.container.bind("<Configure>", self._on_resize)

    def _on_resize(self, event):
        if self._resize_timer:
            self.after_cancel(self._resize_timer)
        self._resize_timer = self.after(70, self.refresh_preview)

    def _change_page(self, delta: int):
        new_idx = max(0, min(self._total_pages - 1, self._page_idx + delta))
        if new_idx != self._page_idx:
            self._page_idx = new_idx
            self.refresh_preview()

    def reset_page(self):
        self._page_idx = 0
        self.refresh_preview()

    def refresh_preview(self):
        s = self.get_settings_fn()
        slides = self.get_slides_fn()
        sections = self.get_sections_fn()

        avail_w = max(240, self.container.winfo_width() - 24)
        avail_h = max(200, self.container.winfo_height() - 24)

        pil_img, total_pages = generate_layout_preview(
            cols=s["cols"],
            rows=s["rows"],
            landscape=s["landscape"],
            max_size=(avail_w, avail_h),
            margin_mode=s["margin_mode"],
            page_size=s["page_size"],
            custom_w_mm=s["custom_w_mm"],
            custom_h_mm=s["custom_h_mm"],
            margin_x_mm=s["margin_x_mm"],
            margin_top_mm=s["margin_top_mm"],
            margin_bottom_mm=s["margin_bottom_mm"],
            padding_x_mm=s["padding_x_mm"],
            padding_y_mm=s["padding_y_mm"],
            show_file_titles=s["show_file_titles"],
            show_page_numbers=s["show_page_numbers"],
            slides=slides if slides else None,
            sections=sections if sections else None,
            page_index=self._page_idx,
        )

        self._total_pages = max(1, total_pages)
        if self._page_idx >= self._total_pages:
            self._page_idx = self._total_pages - 1

        self._tk_img = ImageTk.PhotoImage(pil_img)
        self.preview_lbl.configure(image=self._tk_img)

        w_mm, h_mm = resolve_page_size_mm(s["page_size"], s["custom_w_mm"], s["custom_h_mm"], s["landscape"])
        mode_tag = "Live Preview" if slides else "Schematic"
        self.page_lbl.configure(text=f"Page {self._page_idx + 1} / {self._total_pages}")
        self.meta_lbl.configure(text=f"{mode_tag}  •  {s['page_size']} ({int(round(w_mm))}×{int(round(h_mm))} mm)  •  {s['margin_mode']}")
        self.prev_btn.configure(state=tk.NORMAL if self._page_idx > 0 else tk.DISABLED)
        self.next_btn.configure(state=tk.NORMAL if self._page_idx < self._total_pages - 1 else tk.DISABLED)
