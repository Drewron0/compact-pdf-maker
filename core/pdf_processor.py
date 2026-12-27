import io
import math
import os
from typing import List, Dict, Any, Tuple, Optional
import pymupdf
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageSequence

from core.annotations import render_slide_with_annotations
from core.layout_config import (
    DEFAULT_RENDER_DPI,
    MARGIN_PRESETS_MM,
    SLIDE_SIZE_PRESETS,
    SectionConfig,
    mm_to_pt,
    mm_to_px,
    resolve_margins_mm,
    resolve_page_size_mm,
)

_EXTRACT_DPI = 120
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp", ".gif"}
DOCUMENT_EXTENSIONS = {".pdf", ".xps", ".svg"}
SUPPORTED_EXTENSIONS = DOCUMENT_EXTENSIONS | IMAGE_EXTENSIONS

# Kept for backwards compatibility with earlier code/tests
MARGIN_PRESETS: Dict[str, Tuple[int, int, int, int, int]] = {
    "borderless": (4, 4, 28, 4, 4),
    "minimal": (8, 8, 32, 6, 6),
    "normal": (24, 28, 48, 12, 12),
    "wide": (48, 48, 64, 20, 20),
}


def get_layout_spacing(margin_mode: str = "minimal") -> Tuple[int, int, int, int, int]:
    """Returns (margin_x, margin_top, margin_bottom, padding_x, padding_y) in px for legacy callers."""
    return MARGIN_PRESETS.get(margin_mode.strip().lower(), MARGIN_PRESETS["minimal"])


def _load_font(size_px: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf")
    for name in candidates:
        try:
            return ImageFont.truetype(name, max(8, int(size_px)))
        except OSError:
            continue
    return ImageFont.load_default()


def _text_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> int:
    try:
        bbox = draw.textbbox((0, 0), text, font=font)
        return bbox[2] - bbox[0]
    except AttributeError:
        return draw.textsize(text, font=font)[0]


def load_slides_from_files(pdf_paths: List[str]) -> List[Dict[str, Any]]:
    """
    Extracts pages/images and PDF text from the provided document and image file paths.
    Returns a list of slide dicts ready for review, editing, layout packing, and compilation.
    """
    raw_slides: List[Dict[str, Any]] = []
    for file_path in pdf_paths:
        abs_path = os.path.abspath(file_path)
        if not os.path.isfile(abs_path):
            continue
        file_name = os.path.basename(abs_path)
        ext = os.path.splitext(file_name)[1].lower()

        if ext in IMAGE_EXTENSIONS:
            with Image.open(abs_path) as opened_img:
                for frame_idx, frame in enumerate(ImageSequence.Iterator(opened_img)):
                    img = ImageOps.exif_transpose(frame).convert("RGB")
                    raw_slides.append({
                        "img": img,
                        "file_name": file_name,
                        "file_path": abs_path,
                        "slide_num": frame_idx + 1,
                        "kept": True,
                        "text": "",
                        "annotations": [],
                        "size_preset": "1x1",
                        "section_id": None,
                    })
            continue

        doc = pymupdf.open(abs_path)
        try:
            for slide_idx in range(len(doc)):
                page = doc.load_page(slide_idx)
                pix = page.get_pixmap(dpi=_EXTRACT_DPI)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                try:
                    extracted_text = page.get_text("text").strip()
                except Exception:
                    extracted_text = ""
                raw_slides.append({
                    "img": img,
                    "file_name": file_name,
                    "file_path": abs_path,
                    "slide_num": slide_idx + 1,
                    "kept": True,
                    "text": extracted_text,
                    "annotations": [],
                    "size_preset": "1x1",
                    "section_id": None,
                })
        finally:
            doc.close()
    return raw_slides


def search_slides_text(slides: List[Dict[str, Any]], query: str) -> List[Tuple[int, str]]:
    """
    Searches extracted text and filenames across slides (case-insensitive).
    Returns list of (slide_index, snippet).
    """
    q = (query or "").strip().lower()
    if not q:
        return []
    matches: List[Tuple[int, str]] = []
    for idx, slide in enumerate(slides):
        text = str(slide.get("text", "") or "")
        fname = str(slide.get("file_name", "") or "")
        pos = text.lower().find(q)
        if pos != -1:
            start = max(0, pos - 28)
            end = min(len(text), pos + len(q) + 42)
            snippet = text[start:end].replace("\n", " ").strip()
            if start > 0:
                snippet = "…" + snippet
            if end < len(text):
                snippet = snippet + "…"
            matches.append((idx, snippet))
        elif q in fname.lower():
            matches.append((idx, f"[Filename] {fname}"))
    return matches


def _make_default_section(
    cols: int = 4,
    rows: int = 3,
    landscape: bool = True,
    page_size: str = "A4",
    custom_w_mm: float = 210.0,
    custom_h_mm: float = 297.0,
    margin_mode: str = "Minimal",
    margin_x_mm: Optional[float] = None,
    margin_top_mm: Optional[float] = None,
    margin_bottom_mm: Optional[float] = None,
    padding_x_mm: Optional[float] = None,
    padding_y_mm: Optional[float] = None,
    show_file_titles: bool = True,
    show_page_numbers: bool = True,
) -> SectionConfig:
    mx, mt, mb, px, py = resolve_margins_mm(
        margin_mode, margin_x_mm, margin_top_mm, margin_bottom_mm, padding_x_mm, padding_y_mm
    )
    return SectionConfig(
        section_id="__default__",
        name="Main",
        cols=max(1, int(cols)),
        rows=max(1, int(rows)),
        landscape=bool(landscape),
        page_size=page_size,
        custom_w_mm=custom_w_mm,
        custom_h_mm=custom_h_mm,
        margin_mode=margin_mode,
        margin_x_mm=mx,
        margin_top_mm=mt,
        margin_bottom_mm=mb,
        padding_x_mm=px,
        padding_y_mm=py,
        show_file_titles=bool(show_file_titles),
        show_page_numbers=bool(show_page_numbers),
        show_section_header=False,
    )


def _find_free_slot(grid: List[List[bool]], cw: int, rh: int) -> Optional[Tuple[int, int]]:
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    for r in range(rows - rh + 1):
        for c in range(cols - cw + 1):
            if all(not grid[rr][cc] for rr in range(r, r + rh) for cc in range(c, c + cw)):
                return (r, c)
    return None


def _occupy_slot(grid: List[List[bool]], r: int, c: int, cw: int, rh: int) -> None:
    for rr in range(r, r + rh):
        for cc in range(c, c + cw):
            grid[rr][cc] = True


def pack_slides_into_pages(
    slides: List[Dict[str, Any]],
    default_section: SectionConfig,
    sections: Optional[List[SectionConfig]] = None,
) -> List[Dict[str, Any]]:
    """
    Packs kept slides into pages using a 2D occupancy grid.
    Supports special slide spans ('1x1', '2x1', '1x2', '2x2', 'full')
    and per-section page sizes, orientations, grids, and margins.
    """
    section_map: Dict[str, SectionConfig] = {s.section_id: s for s in (sections or [])}
    kept_slides = [s for s in slides if s.get("kept", True)]
    if not kept_slides:
        return []

    # Group contiguous slides belonging to the same effective section
    groups: List[Tuple[SectionConfig, List[Dict[str, Any]]]] = []
    for slide in kept_slides:
        sec_id = slide.get("section_id")
        sec = section_map.get(sec_id, default_section) if sec_id else default_section
        if groups and groups[-1][0].section_id == sec.section_id:
            groups[-1][1].append(slide)
        else:
            groups.append((sec, [slide]))

    pages: List[Dict[str, Any]] = []
    seen_files: set = set()
    page_num = 1

    for sec, sec_slides in groups:
        cols = max(1, sec.cols)
        rows = max(1, sec.rows)
        grid = [[False] * cols for _ in range(rows)]
        current_placements: List[Dict[str, Any]] = []
        is_first_page_of_section = True

        def flush_page():
            nonlocal page_num, grid, current_placements, is_first_page_of_section
            if current_placements:
                pages.append({
                    "section": sec,
                    "placements": current_placements,
                    "page_num": page_num,
                    "is_section_start": is_first_page_of_section,
                })
                page_num += 1
                is_first_page_of_section = False
                current_placements = []
                grid = [[False] * cols for _ in range(rows)]

        for slide in sec_slides:
            fname = slide.get("file_name", "slide")
            file_key = slide.get("file_path", fname)
            if sec.show_file_titles and file_key not in seen_files:
                title = os.path.splitext(fname)[0]
            else:
                title = ""
            seen_files.add(file_key)

            size_key = slide.get("size_preset", "1x1")
            _, cw, rh, is_full = SLIDE_SIZE_PRESETS.get(size_key, SLIDE_SIZE_PRESETS["1x1"])

            if is_full:
                flush_page()
                pages.append({
                    "section": sec,
                    "placements": [{
                        "slide": slide,
                        "col": 0,
                        "row": 0,
                        "col_span": cols,
                        "row_span": rows,
                        "title": title,
                        "is_full": True,
                    }],
                    "page_num": page_num,
                    "is_section_start": is_first_page_of_section,
                })
                page_num += 1
                is_first_page_of_section = False
                continue

            cw = max(1, min(cw, cols))
            rh = max(1, min(rh, rows))

            slot = _find_free_slot(grid, cw, rh)
            if slot is None:
                flush_page()
                slot = _find_free_slot(grid, cw, rh) or (0, 0)

            r, c = slot
            _occupy_slot(grid, r, c, cw, rh)
            current_placements.append({
                "slide": slide,
                "col": c,
                "row": r,
                "col_span": cw,
                "row_span": rh,
                "title": title,
                "is_full": False,
            })

        flush_page()

    return pages


def _compute_page_geometry_px(sec: SectionConfig, dpi: float, is_section_start: bool) -> Dict[str, Any]:
    w_mm, h_mm = sec.page_size_mm()
    mx_mm, mt_mm, mb_mm, px_mm, py_mm = sec.margins_mm()

    page_w = max(100, mm_to_px(w_mm, dpi))
    page_h = max(100, mm_to_px(h_mm, dpi))
    margin_x = mm_to_px(mx_mm, dpi)
    margin_top = mm_to_px(mt_mm, dpi)
    margin_bottom = mm_to_px(mb_mm, dpi)
    pad_x = mm_to_px(px_mm, dpi)
    pad_y = mm_to_px(py_mm, dpi)

    # Reserve compact space for page number only when enabled and bottom margin is tight
    page_num_h = 0
    if sec.show_page_numbers:
        min_pn_h = max(14, mm_to_px(4.2, dpi))
        if margin_bottom < min_pn_h:
            page_num_h = min_pn_h
        else:
            page_num_h = margin_bottom

    header_h = 0
    if sec.show_section_header and is_section_start and sec.name.strip():
        header_h = max(18, mm_to_px(7.0, dpi))

    cols = max(1, sec.cols)
    rows = max(1, sec.rows)
    eff_top = margin_top + header_h
    eff_bottom = page_num_h if sec.show_page_numbers else margin_bottom
    usable_w = max(1, page_w - 2 * margin_x - (cols - 1) * pad_x)
    usable_h = max(1, page_h - eff_top - eff_bottom - (rows - 1) * pad_y)
    cell_w = max(1, usable_w // cols)
    cell_h = max(1, usable_h // rows)

    return {
        "w_mm": w_mm,
        "h_mm": h_mm,
        "page_w": page_w,
        "page_h": page_h,
        "margin_x": margin_x,
        "margin_top": margin_top,
        "eff_top": eff_top,
        "eff_bottom": eff_bottom,
        "header_h": header_h,
        "pad_x": pad_x,
        "pad_y": pad_y,
        "cols": cols,
        "rows": rows,
        "cell_w": cell_w,
        "cell_h": cell_h,
    }


def render_packed_page(
    page_desc: Dict[str, Any],
    dpi: float = DEFAULT_RENDER_DPI,
    draw_debug_guides: bool = False,
) -> Tuple[Image.Image, List[Tuple[str, Tuple[int, int, int, int]]]]:
    """
    Renders a single packed page dict to an RGB PIL Image.
    Returns (canvas_image, text_regions) where text_regions is a list of
    (extracted_text, (x0, y0, x1, y1)) in pixel coordinates for searchable PDF export.
    """
    sec: SectionConfig = page_desc["section"]
    is_section_start = bool(page_desc.get("is_section_start", False))
    geom = _compute_page_geometry_px(sec, dpi, is_section_start)

    page_w, page_h = geom["page_w"], geom["page_h"]
    canvas = Image.new("RGB", (page_w, page_h), "white")
    draw = ImageDraw.Draw(canvas)

    scale = dpi / 150.0
    title_font = _load_font(max(10, int(round(26 * scale))), bold=True)
    header_font = _load_font(max(12, int(round(32 * scale))), bold=True)
    page_font = _load_font(max(9, int(round(20 * scale))))
    title_h = max(16, int(round(34 * scale)))

    # Optional section header bar
    if geom["header_h"] > 0:
        hx = geom["margin_x"]
        hy = geom["margin_top"]
        hw = page_w - 2 * geom["margin_x"]
        hh = geom["header_h"] - max(2, int(4 * scale))
        draw.rounded_rectangle([hx, hy, hx + hw, hy + hh], radius=max(3, int(6 * scale)), fill="#EFF6FF")
        draw.rectangle([hx, hy, hx + max(3, int(5 * scale)), hy + hh], fill="#2563EB")
        draw.text((hx + max(8, int(14 * scale)), hy + max(2, int(hh * 0.16))), sec.name.strip(), fill="#1E3A8A", font=header_font)

    text_regions: List[Tuple[str, Tuple[int, int, int, int]]] = []

    for item in page_desc["placements"]:
        slide = item["slide"]
        c, r = item["col"], item["row"]
        cw, rh = item["col_span"], item["row_span"]

        x = geom["margin_x"] + c * (geom["cell_w"] + geom["pad_x"])
        y = geom["eff_top"] + r * (geom["cell_h"] + geom["pad_y"])
        slot_w = cw * geom["cell_w"] + (cw - 1) * geom["pad_x"]
        slot_h = rh * geom["cell_h"] + (rh - 1) * geom["pad_y"]

        if draw_debug_guides:
            draw.rectangle([x, y, x + slot_w, y + slot_h], outline="#93C5FD", width=max(1, int(2 * scale)))

        title = item.get("title", "")
        if title:
            tw = _text_width(draw, title, title_font)
            draw.text((x + max(0, (slot_w - tw) // 2), y + max(0, int(2 * scale))), title, fill="#1E3A8A", font=title_font)
            img_area_y = y + title_h
            img_avail_h = max(1, slot_h - title_h)
        else:
            img_area_y = y
            img_avail_h = slot_h

        base_img = slide["img"]
        annotations = slide.get("annotations") or []
        rendered_slide = render_slide_with_annotations(base_img, annotations) if annotations else base_img

        display_img = rendered_slide.copy()
        display_img.thumbnail((slot_w, img_avail_h), Image.Resampling.LANCZOS)
        x_offset = x + (slot_w - display_img.width) // 2
        y_offset = img_area_y + (img_avail_h - display_img.height) // 2

        canvas.paste(display_img, (x_offset, y_offset))

        slide_text = str(slide.get("text", "") or "").strip()
        if slide_text:
            text_regions.append((slide_text, (x_offset, y_offset, x_offset + display_img.width, y_offset + display_img.height)))

    if sec.show_page_numbers:
        page_text = f"- {page_desc['page_num']} -"
        pw = _text_width(draw, page_text, page_font)
        py = page_h - max(geom["eff_bottom"], int(22 * scale)) + max(2, int((geom["eff_bottom"] - 22 * scale) / 2))
        py = min(page_h - max(12, int(22 * scale)), max(geom["eff_top"], py))
        draw.text(((page_w - pw) // 2, py), page_text, fill="#334155", font=page_font)

    return canvas, text_regions


def generate_layout_preview(
    cols: int,
    rows: int,
    landscape: bool,
    max_size: Tuple[int, int] = (600, 600),
    margin_mode: str = "Minimal",
    page_size: str = "A4",
    custom_w_mm: float = 210.0,
    custom_h_mm: float = 297.0,
    margin_x_mm: Optional[float] = None,
    margin_top_mm: Optional[float] = None,
    margin_bottom_mm: Optional[float] = None,
    padding_x_mm: Optional[float] = None,
    padding_y_mm: Optional[float] = None,
    show_file_titles: bool = True,
    show_page_numbers: bool = True,
    slides: Optional[List[Dict[str, Any]]] = None,
    sections: Optional[List[SectionConfig]] = None,
    page_index: int = 0,
) -> Tuple[Image.Image, int]:
    """
    Generates a live preview image. When slides are supplied, renders the real packed
    page with actual slides, spans, annotations, margins, and section headers.
    Returns (preview_image, total_pages) — callers using legacy 1-arg signature still
    work cleanly via generate_layout_preview_image().
    """
    sec = _make_default_section(
        cols=cols,
        rows=rows,
        landscape=landscape,
        page_size=page_size,
        custom_w_mm=custom_w_mm,
        custom_h_mm=custom_h_mm,
        margin_mode=margin_mode,
        margin_x_mm=margin_x_mm,
        margin_top_mm=margin_top_mm,
        margin_bottom_mm=margin_bottom_mm,
        padding_x_mm=padding_x_mm,
        padding_y_mm=padding_y_mm,
        show_file_titles=show_file_titles,
        show_page_numbers=show_page_numbers,
    )

    if slides:
        pages = pack_slides_into_pages(slides, sec, sections)
        if pages:
            idx = max(0, min(page_index, len(pages) - 1))
            w_mm, h_mm = pages[idx]["section"].page_size_mm()
            preview_dpi = min(96.0, max(36.0, (max(max_size) * 25.4) / max(w_mm, h_mm)))
            canvas, _ = render_packed_page(pages[idx], dpi=preview_dpi, draw_debug_guides=True)
            canvas.thumbnail(max_size, Image.Resampling.LANCZOS)
            return canvas, len(pages)

    # Schematic diagram when no slides are loaded yet
    w_mm, h_mm = sec.page_size_mm()
    preview_dpi = 96.0
    geom = _compute_page_geometry_px(sec, preview_dpi, is_section_start=False)
    page_w, page_h = geom["page_w"], geom["page_h"]

    canvas = Image.new("RGB", (page_w, page_h), "white")
    draw = ImageDraw.Draw(canvas)
    font = _load_font(max(12, int(page_w * 0.022)), bold=True)
    sub_font = _load_font(max(10, int(page_w * 0.017)))
    draw.rectangle([0, 0, page_w - 1, page_h - 1], outline="#94A3B8", width=2)

    for r in range(geom["rows"]):
        for c in range(geom["cols"]):
            x = geom["margin_x"] + c * (geom["cell_w"] + geom["pad_x"])
            y = geom["eff_top"] + r * (geom["cell_h"] + geom["pad_y"])
            x2 = x + geom["cell_w"]
            y2 = y + geom["cell_h"]
            draw.rounded_rectangle([x, y, x2, y2], radius=6, outline="#2563EB", width=2, fill="#F8FAFC")

            slide_y = y + (22 if (show_file_titles and r == 0 and c == 0) else 4)
            if show_file_titles and r == 0 and c == 0:
                draw.text((x + 6, y + 3), "File Title", fill="#1D4ED8", font=sub_font)
            draw.rounded_rectangle(
                [x + 4, slide_y, x2 - 4, max(slide_y + 4, y2 - 4)],
                radius=4,
                outline="#CBD5E1",
                width=1,
                fill="#E2E8F0",
            )
            label = f"{r + 1},{c + 1}"
            tw = _text_width(draw, label, font)
            draw.text((x + (geom["cell_w"] - tw) // 2, (slide_y + y2) // 2 - 8), label, fill="#334155", font=font)

    if show_page_numbers:
        lbl = f"- 1 -   ({int(round(w_mm))}×{int(round(h_mm))} mm)"
        tw = _text_width(draw, lbl, sub_font)
        draw.text(((page_w - tw) // 2, max(0, page_h - max(18, geom["eff_bottom"]))), lbl, fill="#475569", font=sub_font)

    canvas.thumbnail(max_size, Image.Resampling.LANCZOS)
    return canvas, 1


def compile_handout_pdf(
    slides: List[Dict[str, Any]],
    output_path: str,
    cols: int = 4,
    rows: int = 3,
    landscape: bool = True,
    show_file_titles: bool = True,
    margin_mode: str = "Minimal",
    page_size: str = "A4",
    custom_w_mm: float = 210.0,
    custom_h_mm: float = 297.0,
    margin_x_mm: Optional[float] = None,
    margin_top_mm: Optional[float] = None,
    margin_bottom_mm: Optional[float] = None,
    padding_x_mm: Optional[float] = None,
    padding_y_mm: Optional[float] = None,
    show_page_numbers: bool = True,
    sections: Optional[List[SectionConfig]] = None,
    embed_searchable_text: bool = True,
    dpi: float = DEFAULT_RENDER_DPI,
) -> int:
    """
    Compiles kept slides into a printable PDF via PyMuPDF with exact physical page
    sizes, optional per-section layouts, special slide spans, annotations, and an
    invisible searchable text layer for PDF slides.
    Returns total pages generated (0 if nothing to compile).
    """
    default_section = _make_default_section(
        cols=cols,
        rows=rows,
        landscape=landscape,
        page_size=page_size,
        custom_w_mm=custom_w_mm,
        custom_h_mm=custom_h_mm,
        margin_mode=margin_mode,
        margin_x_mm=margin_x_mm,
        margin_top_mm=margin_top_mm,
        margin_bottom_mm=margin_bottom_mm,
        padding_x_mm=padding_x_mm,
        padding_y_mm=padding_y_mm,
        show_file_titles=show_file_titles,
        show_page_numbers=show_page_numbers,
    )

    pages = pack_slides_into_pages(slides, default_section, sections)
    if not pages:
        return 0

    out_dir = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(out_dir, exist_ok=True)

    doc = pymupdf.open()
    try:
        for page_desc in pages:
            sec: SectionConfig = page_desc["section"]
            w_mm, h_mm = sec.page_size_mm()
            page_w_pt = mm_to_pt(w_mm)
            page_h_pt = mm_to_pt(h_mm)

            canvas, text_regions = render_packed_page(page_desc, dpi=dpi, draw_debug_guides=False)
            buf = io.BytesIO()
            canvas.save(buf, format="JPEG", quality=85, optimize=True)
            img_bytes = buf.getvalue()

            pdf_page = doc.new_page(width=page_w_pt, height=page_h_pt)
            page_rect = pymupdf.Rect(0, 0, page_w_pt, page_h_pt)
            pdf_page.insert_image(page_rect, stream=img_bytes)

            if embed_searchable_text and text_regions:
                sx = page_w_pt / canvas.width
                sy = page_h_pt / canvas.height
                for text_val, (x0, y0, x1, y1) in text_regions:
                    try:
                        rect = pymupdf.Rect(x0 * sx, y0 * sy, x1 * sx, y1 * sy)
                        pdf_page.insert_textbox(
                            rect,
                            text_val,
                            fontsize=6,
                            render_mode=3,  # invisible searchable text
                        )
                    except Exception:
                        pass

        doc.save(output_path, garbage=3, deflate=True)
    finally:
        doc.close()

    return len(pages)


def convert_images_to_pdf(
    image_paths: List[str],
    output_path: str,
    page_size: str = "A4",
    custom_w_mm: float = 210.0,
    custom_h_mm: float = 297.0,
    landscape: bool = False,
    margin_mode: str = "Minimal",
    margin_x_mm: Optional[float] = None,
    margin_top_mm: Optional[float] = None,
    margin_bottom_mm: Optional[float] = None,
    fit_mode: str = "contain",
    dpi: float = DEFAULT_RENDER_DPI,
) -> int:
    """
    Converts one or more images directly into a multi-page PDF with exact page size,
    margins, orientation, and fit mode ('contain', 'cover', 'stretch').
    Returns number of pages written.
    """
    valid_paths = [os.path.abspath(p) for p in image_paths if os.path.isfile(p)]
    if not valid_paths:
        return 0

    w_mm, h_mm = resolve_page_size_mm(page_size, custom_w_mm, custom_h_mm, landscape)
    mx_mm, mt_mm, mb_mm, _, _ = resolve_margins_mm(margin_mode, margin_x_mm, margin_top_mm, margin_bottom_mm, 0.0, 0.0)
    page_w = max(100, mm_to_px(w_mm, dpi))
    page_h = max(100, mm_to_px(h_mm, dpi))
    mx = mm_to_px(mx_mm, dpi)
    mt = mm_to_px(mt_mm, dpi)
    mb = mm_to_px(mb_mm, dpi)
    slot_w = max(1, page_w - 2 * mx)
    slot_h = max(1, page_h - mt - mb)

    out_dir = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(out_dir, exist_ok=True)

    doc = pymupdf.open()
    count = 0
    try:
        for path in valid_paths:
            with Image.open(path) as opened:
                for frame in ImageSequence.Iterator(opened):
                    img = ImageOps.exif_transpose(frame).convert("RGB")
                    canvas = Image.new("RGB", (page_w, page_h), "white")

                    if fit_mode == "stretch":
                        fitted = img.resize((slot_w, slot_h), Image.Resampling.LANCZOS)
                    elif fit_mode == "cover":
                        fitted = ImageOps.fit(img, (slot_w, slot_h), method=Image.Resampling.LANCZOS)
                    else:
                        fitted = img.copy()
                        fitted.thumbnail((slot_w, slot_h), Image.Resampling.LANCZOS)

                    ox = mx + (slot_w - fitted.width) // 2
                    oy = mt + (slot_h - fitted.height) // 2
                    canvas.paste(fitted, (ox, oy))

                    buf = io.BytesIO()
                    canvas.save(buf, format="JPEG", quality=88, optimize=True)
                    pdf_page = doc.new_page(width=mm_to_pt(w_mm), height=mm_to_pt(h_mm))
                    pdf_page.insert_image(pymupdf.Rect(0, 0, mm_to_pt(w_mm), mm_to_pt(h_mm)), stream=buf.getvalue())
                    count += 1

        if count > 0:
            doc.save(output_path, garbage=3, deflate=True)
    finally:
        doc.close()

    return count
