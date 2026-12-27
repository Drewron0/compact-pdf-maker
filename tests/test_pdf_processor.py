import os
import sys
import pymupdf
from PIL import Image

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.annotations import render_slide_with_annotations
from core.layout_config import SectionConfig, mm_to_pt, resolve_page_size_mm, resolve_margins_mm
from core.pdf_processor import (
    compile_handout_pdf,
    convert_images_to_pdf,
    generate_layout_preview,
    get_layout_spacing,
    load_slides_from_files,
    pack_slides_into_pages,
    search_slides_text,
)


def test_load_mixed_formats_and_text(tmp_path):
    pdf_path = tmp_path / "slides.pdf"
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((72, 72), "Binary Number Systems Overview")
    p2 = doc.new_page()
    p2.insert_text((72, 72), "ALU and Registers")
    doc.save(str(pdf_path))
    doc.close()

    png_path = tmp_path / "alpha.png"
    Image.new("RGBA", (400, 300), (255, 0, 0, 128)).save(str(png_path))

    webp_path = tmp_path / "photo.webp"
    Image.new("RGB", (400, 300), (0, 180, 0)).save(str(webp_path))

    gif_path = tmp_path / "anim.gif"
    f1 = Image.new("RGB", (200, 150), (10, 20, 30))
    f2 = Image.new("RGB", (200, 150), (40, 50, 60))
    f1.save(str(gif_path), save_all=True, append_images=[f2])

    slides = load_slides_from_files([str(pdf_path), str(png_path), str(webp_path), str(gif_path)])
    assert len(slides) == 6
    assert all(s["img"].mode == "RGB" for s in slides)
    assert "Binary Number Systems" in slides[0]["text"]

    hits = search_slides_text(slides, "alu")
    assert len(hits) == 1 and hits[0][0] == 1


def test_special_slide_spans_and_sections(tmp_path):
    slides = [
        {"img": Image.new("RGB", (800, 600), (210, 230, 250)), "file_name": "a.pdf", "file_path": "a.pdf", "slide_num": 1, "kept": True, "size_preset": "2x1", "section_id": None, "text": "Wide slide"},
        {"img": Image.new("RGB", (800, 600), (220, 250, 220)), "file_name": "a.pdf", "file_path": "a.pdf", "slide_num": 2, "kept": True, "size_preset": "full", "section_id": None, "text": "Full page slide"},
        {"img": Image.new("RGB", (800, 600), (255, 235, 210)), "file_name": "b.pdf", "file_path": "b.pdf", "slide_num": 1, "kept": True, "size_preset": "1x1", "section_id": "sec1", "text": "Section A3"},
    ]
    sec = SectionConfig(section_id="sec1", name="Diagrams", cols=1, rows=1, landscape=False, page_size="A3", show_section_header=True)
    out_pdf = tmp_path / "sections_out.pdf"
    pages = compile_handout_pdf(slides, str(out_pdf), cols=2, rows=2, landscape=True, sections=[sec], page_size="A4", embed_searchable_text=True)
    assert pages == 3

    doc = pymupdf.open(str(out_pdf))
    assert abs(doc[0].rect.width - mm_to_pt(297.0)) < 2.0  # A4 landscape
    assert abs(doc[2].rect.width - mm_to_pt(297.0)) < 2.0  # A3 portrait
    assert abs(doc[2].rect.height - mm_to_pt(420.0)) < 2.0
    assert "Wide slide" in doc[0].get_text()
    doc.close()


def test_annotations_and_image_to_pdf(tmp_path):
    sticker = tmp_path / "sticker.png"
    Image.new("RGBA", (60, 60), (255, 100, 0, 220)).save(str(sticker))
    base = Image.new("RGB", (800, 600), (255, 255, 255))
    anns = [
        {"type": "text", "text": "Important!", "x": 0.1, "y": 0.1, "color": "#2563EB", "font_size": 28, "bg_fill": True},
        {"type": "highlight", "x": 0.1, "y": 0.3, "x2": 0.6, "y2": 0.4, "color": "#FACC15", "alpha": 100},
        {"type": "rect", "x": 0.2, "y": 0.5, "x2": 0.5, "y2": 0.8, "color": "#EF4444"},
        {"type": "arrow", "x": 0.5, "y": 0.5, "x2": 0.8, "y2": 0.2, "color": "#10B981"},
        {"type": "image", "path": str(sticker), "x": 0.7, "y": 0.7, "x2": 0.9, "y2": 0.9},
    ]
    out_img = render_slide_with_annotations(base, anns)
    assert out_img.size == base.size
    assert out_img.tobytes() != base.tobytes()

    out_pdf = tmp_path / "images_only.pdf"
    count = convert_images_to_pdf([str(sticker)], str(out_pdf), page_size="Custom", custom_w_mm=150, custom_h_mm=100, landscape=True, margin_mode="Borderless")
    assert count == 1 and out_pdf.is_file()
    doc = pymupdf.open(str(out_pdf))
    assert abs(doc[0].rect.width - mm_to_pt(150.0)) < 2.0
    assert abs(doc[0].rect.height - mm_to_pt(100.0)) < 2.0
    doc.close()


def test_margins_and_preview():
    mx, mt, mb, px, py = get_layout_spacing("borderless")
    assert mx <= 4 and mt <= 4 and px <= 4 and py <= 4
    w_mm, h_mm = resolve_page_size_mm("Custom", 180, 240, landscape=True)
    assert (w_mm, h_mm) == (240.0, 180.0)
    assert resolve_margins_mm("Custom", 1, 2, 3, 4, 5) == (1.0, 2.0, 3.0, 4.0, 5.0)
    preview, total_pages = generate_layout_preview(3, 2, landscape=True, margin_mode="Borderless", page_size="Letter")
    assert total_pages == 1 and preview.size[0] > 0
