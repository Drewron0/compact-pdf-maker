"""
Soft neumorphic / modern light UI theme and Pillow-rendered anti-aliased icons.
Inspired by airy pale-blue surfaces, rounded white cards, crisp cobalt accents,
and icon-forward controls.
"""
import math
import platform
import tkinter as tk
from tkinter import ttk
from typing import Dict, Tuple, Optional, Callable
from PIL import Image, ImageDraw, ImageTk

# --- Palette ---
BG_APP = "#E8EEF5"
BG_CARD = "#FFFFFF"
BG_CARD_ALT = "#F4F7FB"
BG_INPUT = "#F8FAFC"
BG_DARK = "#1E293B"
BG_FILMSTRIP = "#DCE4F0"

BORDER_SOFT = "#D3DCE8"
BORDER_SHADOW = "#C5D0DF"
BORDER_FOCUS = "#2563EB"

ACCENT = "#2563EB"
ACCENT_HOVER = "#1D4ED8"
ACCENT_SOFT = "#EFF6FF"
ACCENT_TEXT = "#FFFFFF"

TEXT_PRIMARY = "#0F172A"
TEXT_SECONDARY = "#475569"
TEXT_MUTED = "#64748B"

SUCCESS = "#10B981"
SUCCESS_BG = "#ECFDF5"
SUCCESS_FG = "#065F46"

DANGER = "#EF4444"
DANGER_BG = "#FEF2F2"
DANGER_FG = "#991B1B"

WARNING = "#F59E0B"
WARNING_BG = "#FFFBEB"

FONT_FAMILY = "Segoe UI" if platform.system() == "Windows" else "Helvetica"
FONT_TITLE = (FONT_FAMILY, 11, "bold")
FONT_SECTION = (FONT_FAMILY, 9, "bold")
FONT_BODY = (FONT_FAMILY, 9)
FONT_BODY_BOLD = (FONT_FAMILY, 9, "bold")
FONT_SMALL = (FONT_FAMILY, 8)
FONT_SMALL_BOLD = (FONT_FAMILY, 8, "bold")

_ICON_CACHE: Dict[Tuple[str, int, str], ImageTk.PhotoImage] = {}


def apply_ttk_theme(root: tk.Tk) -> ttk.Style:
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    root.configure(bg=BG_APP)

    style.configure(".", font=FONT_BODY, background=BG_APP, foreground=TEXT_PRIMARY)
    style.configure("TFrame", background=BG_APP)
    style.configure("Card.TFrame", background=BG_CARD)
    style.configure("CardAlt.TFrame", background=BG_CARD_ALT)

    style.configure("TLabel", background=BG_APP, foreground=TEXT_PRIMARY, font=FONT_BODY)
    style.configure("Card.TLabel", background=BG_CARD, foreground=TEXT_PRIMARY, font=FONT_BODY)
    style.configure("CardMuted.TLabel", background=BG_CARD, foreground=TEXT_MUTED, font=FONT_SMALL)
    style.configure("CardTitle.TLabel", background=BG_CARD, foreground=TEXT_PRIMARY, font=FONT_SECTION)
    style.configure("Header.TLabel", background=BG_APP, foreground=TEXT_PRIMARY, font=FONT_TITLE)
    style.configure("Muted.TLabel", background=BG_APP, foreground=TEXT_MUTED, font=FONT_SMALL)
    style.configure("Status.TLabel", background=BG_CARD, foreground=TEXT_SECONDARY, font=FONT_SMALL)

    style.configure(
        "TButton",
        font=FONT_BODY,
        background=BG_CARD,
        foreground=TEXT_PRIMARY,
        bordercolor=BORDER_SOFT,
        lightcolor=BG_CARD,
        darkcolor=BORDER_SOFT,
        padding=(8, 4),
        relief="flat",
        focuscolor=ACCENT_SOFT,
    )
    style.map(
        "TButton",
        background=[("active", ACCENT_SOFT), ("pressed", "#DBEAFE"), ("disabled", BG_CARD_ALT)],
        foreground=[("disabled", TEXT_MUTED), ("active", ACCENT)],
        bordercolor=[("active", ACCENT), ("pressed", ACCENT)],
    )

    style.configure(
        "Accent.TButton",
        font=FONT_BODY_BOLD,
        background=ACCENT,
        foreground=ACCENT_TEXT,
        bordercolor=ACCENT,
        lightcolor=ACCENT,
        darkcolor=ACCENT_HOVER,
        padding=(12, 6),
        relief="flat",
    )
    style.map(
        "Accent.TButton",
        background=[("active", ACCENT_HOVER), ("pressed", "#1E40AF"), ("disabled", "#94A3B8")],
        foreground=[("disabled", "#F1F5F9")],
    )

    style.configure(
        "Success.TButton",
        font=FONT_BODY_BOLD,
        background=SUCCESS,
        foreground="#FFFFFF",
        bordercolor=SUCCESS,
        padding=(10, 5),
        relief="flat",
    )
    style.map(
        "Success.TButton",
        background=[("active", "#059669"), ("disabled", "#94A3B8")],
    )

    style.configure(
        "Soft.TButton",
        font=FONT_SMALL_BOLD,
        background=BG_CARD_ALT,
        foreground=TEXT_PRIMARY,
        bordercolor=BORDER_SOFT,
        padding=(5, 4),
        relief="flat",
    )
    style.map(
        "Soft.TButton",
        background=[("active", ACCENT_SOFT), ("pressed", "#DBEAFE")],
        foreground=[("active", ACCENT)],
    )

    style.configure(
        "Tool.TButton",
        font=FONT_SMALL_BOLD,
        background=BG_CARD,
        foreground=TEXT_PRIMARY,
        bordercolor=BORDER_SOFT,
        padding=(3, 5),
        relief="flat",
    )
    style.map(
        "Tool.TButton",
        background=[("active", ACCENT_SOFT), ("pressed", "#DBEAFE")],
        foreground=[("active", ACCENT)],
        bordercolor=[("active", ACCENT)],
    )

    style.configure(
        "Danger.TButton",
        font=FONT_SMALL_BOLD,
        background=DANGER_BG,
        foreground=DANGER_FG,
        bordercolor="#FECACA",
        padding=(6, 4),
        relief="flat",
    )
    style.map(
        "Danger.TButton",
        background=[("active", "#FEE2E2")],
    )

    style.configure(
        "TEntry",
        fieldbackground=BG_INPUT,
        foreground=TEXT_PRIMARY,
        bordercolor=BORDER_SOFT,
        lightcolor=BG_INPUT,
        darkcolor=BORDER_SOFT,
        padding=4,
    )
    style.map("TEntry", bordercolor=[("focus", ACCENT)])

    style.configure(
        "TCombobox",
        fieldbackground=BG_INPUT,
        background=BG_CARD,
        foreground=TEXT_PRIMARY,
        bordercolor=BORDER_SOFT,
        arrowcolor=TEXT_SECONDARY,
        padding=3,
    )
    style.map("TCombobox", bordercolor=[("focus", ACCENT)])

    style.configure(
        "TSpinbox",
        fieldbackground=BG_INPUT,
        background=BG_CARD,
        foreground=TEXT_PRIMARY,
        bordercolor=BORDER_SOFT,
        arrowcolor=TEXT_SECONDARY,
        padding=3,
    )

    style.configure("TCheckbutton", background=BG_CARD, foreground=TEXT_PRIMARY, font=FONT_BODY)
    style.map("TCheckbutton", background=[("active", BG_CARD)])

    style.configure("TRadiobutton", background=BG_CARD, foreground=TEXT_PRIMARY, font=FONT_BODY)
    style.map("TRadiobutton", background=[("active", BG_CARD)])

    style.configure("TNotebook", background=BG_APP, borderwidth=0, tabmargins=(2, 2, 2, 0))
    style.configure(
        "TNotebook.Tab",
        font=FONT_BODY_BOLD,
        background=BG_CARD_ALT,
        foreground=TEXT_SECONDARY,
        padding=(14, 7),
        borderwidth=0,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", BG_CARD), ("active", "#EFF6FF")],
        foreground=[("selected", ACCENT), ("active", ACCENT)],
    )

    style.configure(
        "Horizontal.TScale",
        background=BG_CARD,
        troughcolor="#DBE4F0",
        bordercolor=BORDER_SOFT,
    )
    style.configure(
        "TSeparator",
        background=BORDER_SOFT,
    )
    style.configure(
        "TPanedwindow",
        background=BG_APP,
    )
    return style


class SoftCard(tk.Frame):
    """Elevated rounded-feel card container with subtle soft border."""

    def __init__(self, parent, padding: int = 10, bg: str = BG_CARD, border: str = BORDER_SOFT, **kwargs):
        super().__init__(parent, bg=border, bd=0, highlightthickness=0, **kwargs)
        self.inner = tk.Frame(self, bg=bg, bd=0, highlightthickness=0)
        self.inner.pack(fill=tk.BOTH, expand=True, padx=(1, 2), pady=(1, 2))
        self.body = tk.Frame(self.inner, bg=bg, bd=0, highlightthickness=0)
        self.body.pack(fill=tk.BOTH, expand=True, padx=padding, pady=padding)


class Tooltip:
    """Lightweight hover tooltip for icon buttons."""

    def __init__(self, widget: tk.Widget, text: str):
        self.widget = widget
        self.text = text
        self.tip: Optional[tk.Toplevel] = None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _show(self, event=None):
        if self.tip or not self.text:
            return
        x = self.widget.winfo_rootx() + self.widget.winfo_width() // 2
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        lbl = tk.Label(
            self.tip,
            text=self.text,
            bg=BG_DARK,
            fg="#FFFFFF",
            font=FONT_SMALL,
            padx=7,
            pady=3,
            relief="flat",
        )
        lbl.pack()

    def _hide(self, event=None):
        if self.tip:
            try:
                self.tip.destroy()
            except tk.TclError:
                pass
            self.tip = None


def attach_tooltip(widget: tk.Widget, text: str) -> Tooltip:
    return Tooltip(widget, text)


def _draw_icon_pil(name: str, size: int, color: str) -> Image.Image:
    """Draws crisp anti-aliased icons at 4x supersampling."""
    s = size * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = max(4, int(s * 0.085))
    pad = int(s * 0.14)
    mid = s // 2

    if name == "folder":
        d.polygon(
            [(pad, pad + int(s * 0.08)), (pad + int(s * 0.30), pad + int(s * 0.08)),
             (pad + int(s * 0.40), pad + int(s * 0.20)), (s - pad, pad + int(s * 0.20)),
             (s - pad, s - pad), (pad, s - pad)],
            outline=color, width=w,
        )
    elif name == "files":
        d.rounded_rectangle([pad + int(s * 0.08), pad, s - pad, s - pad - int(s * 0.08)], radius=int(s * 0.08), outline=color, width=w)
        d.line([(pad + int(s * 0.20), mid - int(s * 0.06)), (s - pad - int(s * 0.12), mid - int(s * 0.06))], fill=color, width=w)
        d.line([(pad + int(s * 0.20), mid + int(s * 0.12)), (s - pad - int(s * 0.22), mid + int(s * 0.12))], fill=color, width=w)
    elif name == "add":
        d.line([(mid, pad), (mid, s - pad)], fill=color, width=w)
        d.line([(pad, mid), (s - pad, mid)], fill=color, width=w)
    elif name in ("remove", "minus"):
        d.line([(pad, mid), (s - pad, mid)], fill=color, width=w)
    elif name == "trash":
        d.line([(pad, pad + int(s * 0.14)), (s - pad, pad + int(s * 0.14))], fill=color, width=w)
        d.rounded_rectangle([pad + int(s * 0.10), pad + int(s * 0.14), s - pad - int(s * 0.10), s - pad], radius=int(s * 0.06), outline=color, width=w)
        d.line([(mid - int(s * 0.12), pad + int(s * 0.04)), (mid + int(s * 0.12), pad + int(s * 0.04))], fill=color, width=w)
        d.line([(mid - int(s * 0.08), mid), (mid - int(s * 0.08), s - pad - int(s * 0.14))], fill=color, width=max(3, w - 1))
        d.line([(mid + int(s * 0.08), mid), (mid + int(s * 0.08), s - pad - int(s * 0.14))], fill=color, width=max(3, w - 1))
    elif name == "up":
        d.line([(mid, s - pad), (mid, pad + int(s * 0.06))], fill=color, width=w)
        d.line([(pad + int(s * 0.08), mid - int(s * 0.04)), (mid, pad), (s - pad - int(s * 0.08), mid - int(s * 0.04))], fill=color, width=w, joint="curve")
    elif name == "down":
        d.line([(mid, pad), (mid, s - pad - int(s * 0.06))], fill=color, width=w)
        d.line([(pad + int(s * 0.08), mid + int(s * 0.04)), (mid, s - pad), (s - pad - int(s * 0.08), mid + int(s * 0.04))], fill=color, width=w, joint="curve")
    elif name == "left":
        d.line([(s - pad, mid), (pad + int(s * 0.06), mid)], fill=color, width=w)
        d.line([(mid - int(s * 0.04), pad + int(s * 0.08)), (pad, mid), (mid - int(s * 0.04), s - pad - int(s * 0.08))], fill=color, width=w, joint="curve")
    elif name == "right":
        d.line([(pad, mid), (s - pad - int(s * 0.06), mid)], fill=color, width=w)
        d.line([(mid + int(s * 0.04), pad + int(s * 0.08)), (s - pad, mid), (mid + int(s * 0.04), s - pad - int(s * 0.08))], fill=color, width=w, joint="curve")
    elif name == "prev_page":
        d.line([(mid + int(s * 0.12), pad + int(s * 0.06)), (mid - int(s * 0.16), mid), (mid + int(s * 0.12), s - pad - int(s * 0.06))], fill=color, width=w, joint="curve")
    elif name == "next_page":
        d.line([(mid - int(s * 0.12), pad + int(s * 0.06)), (mid + int(s * 0.16), mid), (mid - int(s * 0.12), s - pad - int(s * 0.06))], fill=color, width=w, joint="curve")
    elif name == "sort_az":
        d.line([(pad + int(s * 0.06), pad + int(s * 0.12)), (s - pad - int(s * 0.06), pad + int(s * 0.12))], fill=color, width=w)
        d.line([(pad + int(s * 0.06), mid), (mid + int(s * 0.12), mid)], fill=color, width=w)
        d.line([(pad + int(s * 0.06), s - pad - int(s * 0.12)), (mid - int(s * 0.02), s - pad - int(s * 0.12))], fill=color, width=w)
        d.line([(s - pad - int(s * 0.08), mid - int(s * 0.08)), (s - pad - int(s * 0.08), s - pad)], fill=color, width=w)
        d.line([(s - pad - int(s * 0.22), s - pad - int(s * 0.14)), (s - pad - int(s * 0.08), s - pad), (s - pad + int(s * 0.04), s - pad - int(s * 0.14))], fill=color, width=w)
    elif name == "sort_za":
        d.line([(pad + int(s * 0.06), pad + int(s * 0.12)), (mid - int(s * 0.02), pad + int(s * 0.12))], fill=color, width=w)
        d.line([(pad + int(s * 0.06), mid), (mid + int(s * 0.12), mid)], fill=color, width=w)
        d.line([(pad + int(s * 0.06), s - pad - int(s * 0.12)), (s - pad - int(s * 0.06), s - pad - int(s * 0.12))], fill=color, width=w)
        d.line([(s - pad - int(s * 0.08), pad), (s - pad - int(s * 0.08), mid + int(s * 0.08))], fill=color, width=w)
        d.line([(s - pad - int(s * 0.22), pad + int(s * 0.14)), (s - pad - int(s * 0.08), pad), (s - pad + int(s * 0.04), pad + int(s * 0.14))], fill=color, width=w)
    elif name == "reverse":
        d.line([(pad, mid - int(s * 0.14)), (s - pad - int(s * 0.06), mid - int(s * 0.14))], fill=color, width=w)
        d.line([(s - pad - int(s * 0.20), mid - int(s * 0.28)), (s - pad, mid - int(s * 0.14)), (s - pad - int(s * 0.20), mid)], fill=color, width=w)
        d.line([(s - pad, mid + int(s * 0.14)), (pad + int(s * 0.06), mid + int(s * 0.14))], fill=color, width=w)
        d.line([(pad + int(s * 0.20), mid), (pad, mid + int(s * 0.14)), (pad + int(s * 0.20), mid + int(s * 0.28))], fill=color, width=w)
    elif name in ("keep", "check"):
        d.line([(pad, mid + int(s * 0.04)), (mid - int(s * 0.06), s - pad - int(s * 0.08)), (s - pad, pad + int(s * 0.10))], fill=color, width=w + 2, joint="curve")
    elif name in ("skip", "close"):
        d.line([(pad + int(s * 0.06), pad + int(s * 0.06)), (s - pad - int(s * 0.06), s - pad - int(s * 0.06))], fill=color, width=w + 1)
        d.line([(s - pad - int(s * 0.06), pad + int(s * 0.06)), (pad + int(s * 0.06), s - pad - int(s * 0.06))], fill=color, width=w + 1)
    elif name == "select_all":
        d.rounded_rectangle([pad, pad, s - pad, s - pad], radius=int(s * 0.10), outline=color, width=w)
        d.line([(pad + int(s * 0.16), mid), (mid - int(s * 0.04), s - pad - int(s * 0.18)), (s - pad - int(s * 0.14), pad + int(s * 0.20))], fill=color, width=w)
    elif name == "invert":
        d.ellipse([pad, pad, s - pad, s - pad], outline=color, width=w)
        d.pieslice([pad, pad, s - pad, s - pad], start=90, end=270, fill=color)
    elif name == "edit":
        d.line([(pad + int(s * 0.06), s - pad - int(s * 0.06)), (s - pad - int(s * 0.14), pad + int(s * 0.14))], fill=color, width=w + 2)
        d.polygon([(pad, s - pad), (pad + int(s * 0.20), s - pad - int(s * 0.06)), (pad + int(s * 0.06), s - pad - int(s * 0.20))], fill=color)
        d.line([(s - pad - int(s * 0.22), pad + int(s * 0.06)), (s - pad - int(s * 0.06), pad + int(s * 0.22))], fill=color, width=w)
    elif name == "text":
        d.line([(pad + int(s * 0.06), pad + int(s * 0.10)), (s - pad - int(s * 0.06), pad + int(s * 0.10))], fill=color, width=w + 1)
        d.line([(mid, pad + int(s * 0.10)), (mid, s - pad)], fill=color, width=w + 1)
        d.line([(mid - int(s * 0.14), s - pad), (mid + int(s * 0.14), s - pad)], fill=color, width=w)
    elif name == "image":
        d.rounded_rectangle([pad, pad + int(s * 0.06), s - pad, s - pad - int(s * 0.06)], radius=int(s * 0.08), outline=color, width=w)
        d.ellipse([pad + int(s * 0.14), pad + int(s * 0.20), pad + int(s * 0.30), pad + int(s * 0.36)], fill=color)
        d.line([(pad + int(s * 0.08), s - pad - int(s * 0.16)), (mid - int(s * 0.04), mid), (mid + int(s * 0.10), mid + int(s * 0.14)), (s - pad - int(s * 0.16), mid - int(s * 0.02)), (s - pad - int(s * 0.04), s - pad - int(s * 0.16))], fill=color, width=max(3, w - 1))
    elif name == "camera":
        d.rounded_rectangle([pad, pad + int(s * 0.18), s - pad, s - pad - int(s * 0.04)], radius=int(s * 0.10), outline=color, width=w)
        d.line([(pad + int(s * 0.22), pad + int(s * 0.18)), (pad + int(s * 0.30), pad + int(s * 0.06)), (s - pad - int(s * 0.30), pad + int(s * 0.06)), (s - pad - int(s * 0.22), pad + int(s * 0.18))], fill=color, width=w)
        r = int(s * 0.16)
        d.ellipse([mid - r, mid + int(s * 0.06) - r, mid + r, mid + int(s * 0.06) + r], outline=color, width=w)
    elif name == "search":
        r = int(s * 0.26)
        cx, cy = mid - int(s * 0.08), mid - int(s * 0.08)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=w)
        d.line([(cx + int(r * 0.72), cy + int(r * 0.72)), (s - pad, s - pad)], fill=color, width=w + 1)
    elif name == "rect":
        d.rounded_rectangle([pad, pad + int(s * 0.10), s - pad, s - pad - int(s * 0.10)], radius=int(s * 0.08), outline=color, width=w)
    elif name == "highlight":
        d.rounded_rectangle([pad, mid - int(s * 0.18), s - pad, mid + int(s * 0.18)], radius=int(s * 0.08), fill=color)
    elif name == "arrow":
        d.line([(pad, s - pad), (s - pad, pad)], fill=color, width=w + 1)
        d.line([(s - pad - int(s * 0.30), pad + int(s * 0.02)), (s - pad, pad), (s - pad - int(s * 0.02), pad + int(s * 0.30))], fill=color, width=w + 1)
    elif name == "undo":
        d.arc([pad + int(s * 0.08), pad + int(s * 0.14), s - pad, s - pad], start=210, end=70, fill=color, width=w)
        d.line([(pad, pad + int(s * 0.22)), (pad + int(s * 0.12), pad + int(s * 0.42)), (pad + int(s * 0.32), pad + int(s * 0.30))], fill=color, width=w)
    elif name in ("export", "pdf"):
        d.rounded_rectangle([pad + int(s * 0.06), pad, s - pad - int(s * 0.06), s - pad], radius=int(s * 0.08), outline=color, width=w)
        d.line([(mid, pad + int(s * 0.18)), (mid, s - pad - int(s * 0.20))], fill=color, width=w)
        d.line([(mid - int(s * 0.16), s - pad - int(s * 0.34)), (mid, s - pad - int(s * 0.16)), (mid + int(s * 0.16), s - pad - int(s * 0.34))], fill=color, width=w)
    elif name == "sections":
        d.rounded_rectangle([pad, pad, s - pad, pad + int(s * 0.22)], radius=int(s * 0.05), outline=color, width=w)
        d.rounded_rectangle([pad, mid - int(s * 0.11), s - pad, mid + int(s * 0.11)], radius=int(s * 0.05), outline=color, width=w)
        d.rounded_rectangle([pad, s - pad - int(s * 0.22), s - pad, s - pad], radius=int(s * 0.05), outline=color, width=w)
    elif name == "size":
        d.rounded_rectangle([pad, pad, s - pad, s - pad], radius=int(s * 0.08), outline=color, width=w)
        d.line([(pad + int(s * 0.14), s - pad - int(s * 0.14)), (s - pad - int(s * 0.14), pad + int(s * 0.14))], fill=color, width=max(3, w - 1))
        d.line([(s - pad - int(s * 0.32), pad + int(s * 0.14)), (s - pad - int(s * 0.14), pad + int(s * 0.14)), (s - pad - int(s * 0.14), pad + int(s * 0.32))], fill=color, width=max(3, w - 1))
    elif name == "star":
        pts = []
        for i in range(10):
            angle = math.radians(-90 + i * 36)
            r = s * 0.38 if i % 2 == 0 else s * 0.16
            pts.append((mid + r * math.cos(angle), mid + r * math.sin(angle)))
        d.polygon(pts, outline=color, width=w)
    elif name == "preview":
        d.ellipse([pad, mid - int(s * 0.24), s - pad, mid + int(s * 0.24)], outline=color, width=w)
        r = int(s * 0.11)
        d.ellipse([mid - r, mid - r, mid + r, mid + r], fill=color)
    elif name == "to_start":
        d.line([(pad + int(s * 0.06), pad + int(s * 0.10)), (pad + int(s * 0.06), s - pad - int(s * 0.10))], fill=color, width=w)
        d.line([(s - pad - int(s * 0.10), pad + int(s * 0.12)), (mid - int(s * 0.06), mid), (s - pad - int(s * 0.10), s - pad - int(s * 0.12))], fill=color, width=w)
    elif name == "to_end":
        d.line([(s - pad - int(s * 0.06), pad + int(s * 0.10)), (s - pad - int(s * 0.06), s - pad - int(s * 0.10))], fill=color, width=w)
        d.line([(pad + int(s * 0.10), pad + int(s * 0.12)), (mid + int(s * 0.06), mid), (pad + int(s * 0.10), s - pad - int(s * 0.12))], fill=color, width=w)
    else:
        d.ellipse([pad, pad, s - pad, s - pad], outline=color, width=w)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def get_icon(name: str, size: int = 16, color: str = TEXT_PRIMARY) -> ImageTk.PhotoImage:
    key = (name, size, color)
    if key not in _ICON_CACHE:
        pil_img = _draw_icon_pil(name, size, color)
        _ICON_CACHE[key] = ImageTk.PhotoImage(pil_img)
    return _ICON_CACHE[key]
