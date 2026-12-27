"""
Layout, page size, margin, section, and special slide configuration models.
All physical dimensions are stored in millimeters (mm) and converted to PDF
points (72 pt/in) or raster pixels as needed.
"""
from dataclasses import dataclass, field, asdict
from typing import Dict, Tuple, Optional, Any

MM_PER_INCH = 25.4
PT_PER_MM = 72.0 / MM_PER_INCH
DEFAULT_RENDER_DPI = 150.0

# Portrait (width_mm, height_mm)
PAGE_SIZE_PRESETS: Dict[str, Tuple[float, float]] = {
    "A4": (210.0, 297.0),
    "A3": (297.0, 420.0),
    "A5": (148.0, 210.0),
    "Letter": (215.9, 279.4),
    "Legal": (215.9, 355.6),
    "Tabloid": (279.4, 431.8),
    "B5": (176.0, 250.0),
    "Custom": (210.0, 297.0),
}

# (margin_x_mm, margin_top_mm, margin_bottom_mm, padding_x_mm, padding_y_mm)
MARGIN_PRESETS_MM: Dict[str, Tuple[float, float, float, float, float]] = {
    "Borderless": (0.0, 0.0, 0.0, 0.5, 0.5),
    "Minimal": (2.0, 2.0, 6.0, 1.5, 1.5),
    "Normal": (6.0, 6.0, 10.0, 3.0, 3.0),
    "Wide": (12.0, 12.0, 14.0, 5.0, 5.0),
}

# Special slide span options: key -> (label, col_span, row_span, full_page)
SLIDE_SIZE_PRESETS: Dict[str, Tuple[str, int, int, bool]] = {
    "1x1": ("Normal (1×1)", 1, 1, False),
    "2x1": ("Wide (2 cols)", 2, 1, False),
    "1x2": ("Tall (2 rows)", 1, 2, False),
    "2x2": ("Large (2×2)", 2, 2, False),
    "full": ("Full Page", 0, 0, True),
}


def mm_to_pt(mm: float) -> float:
    return mm * PT_PER_MM


def mm_to_px(mm: float, dpi: float = DEFAULT_RENDER_DPI) -> int:
    return int(round((mm / MM_PER_INCH) * dpi))


def resolve_page_size_mm(
    preset: str = "A4",
    custom_w_mm: float = 210.0,
    custom_h_mm: float = 297.0,
    landscape: bool = True,
) -> Tuple[float, float]:
    """Returns (width_mm, height_mm) after applying orientation."""
    key = preset.strip()
    if key.lower() == "custom":
        w, h = max(40.0, float(custom_w_mm)), max(40.0, float(custom_h_mm))
        return (w, h) if (not landscape or w >= h) else (h, w)

    matched = next((k for k in PAGE_SIZE_PRESETS if k.lower() == key.lower()), "A4")
    base_w, base_h = PAGE_SIZE_PRESETS[matched]
    if landscape:
        return (max(base_w, base_h), min(base_w, base_h))
    return (min(base_w, base_h), max(base_w, base_h))


def resolve_margins_mm(
    margin_mode: str = "Minimal",
    margin_x_mm: Optional[float] = None,
    margin_top_mm: Optional[float] = None,
    margin_bottom_mm: Optional[float] = None,
    padding_x_mm: Optional[float] = None,
    padding_y_mm: Optional[float] = None,
) -> Tuple[float, float, float, float, float]:
    """Returns (margin_x_mm, margin_top_mm, margin_bottom_mm, padding_x_mm, padding_y_mm)."""
    if margin_mode.strip().lower() == "custom":
        return (
            max(0.0, float(margin_x_mm or 0.0)),
            max(0.0, float(margin_top_mm or 0.0)),
            max(0.0, float(margin_bottom_mm or 0.0)),
            max(0.0, float(padding_x_mm or 0.0)),
            max(0.0, float(padding_y_mm or 0.0)),
        )
    matched = next((k for k in MARGIN_PRESETS_MM if k.lower() == margin_mode.strip().lower()), "Minimal")
    return MARGIN_PRESETS_MM[matched]


@dataclass
class SectionConfig:
    """Layout settings for a named section/chapter inside the compiled PDF."""
    section_id: str
    name: str
    cols: int = 4
    rows: int = 3
    landscape: bool = True
    page_size: str = "A4"
    custom_w_mm: float = 210.0
    custom_h_mm: float = 297.0
    margin_mode: str = "Minimal"
    margin_x_mm: float = 2.0
    margin_top_mm: float = 2.0
    margin_bottom_mm: float = 6.0
    padding_x_mm: float = 1.5
    padding_y_mm: float = 1.5
    show_file_titles: bool = True
    show_page_numbers: bool = True
    show_section_header: bool = False

    def page_size_mm(self) -> Tuple[float, float]:
        return resolve_page_size_mm(self.page_size, self.custom_w_mm, self.custom_h_mm, self.landscape)

    def margins_mm(self) -> Tuple[float, float, float, float, float]:
        return resolve_margins_mm(
            self.margin_mode,
            self.margin_x_mm,
            self.margin_top_mm,
            self.margin_bottom_mm,
            self.padding_x_mm,
            self.padding_y_mm,
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
