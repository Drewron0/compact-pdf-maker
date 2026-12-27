import os
import sys
import pymupdf
from PIL import Image

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.pdf_processor import (
    compile_handout_pdf,
    generate_layout_preview,
    get_layout_spacing,
    load_slides_from_files,
)


def test_load_mixed_formats(tmp_path):
    pdf_path = tmp_path / "slides.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.new_page()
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


def test_compile_titles_and_margin_modes(tmp_path):
    slides = [
        {
            "img": Image.new("RGB", (1600, 1130), (210, 230, 250)),
            "file_name": "deck_a.pdf",
            "file_path": str(tmp_path / "a" / "deck_a.pdf"),
            "slide_num": 1,
            "kept": True,
        },
        {
            "img": Image.new("RGB", (1600, 1130), (210, 250, 220)),
            "file_name": "deck_a.pdf",
            "file_path": str(tmp_path / "b" / "deck_a.pdf"),
            "slide_num": 1,
            "kept": True,
        },
    ]

    for mode in ("borderless", "minimal", "normal"):
        for show_titles in (True, False):
            out_pdf = tmp_path / f"out_{mode}_{show_titles}.pdf"
            pages = compile_handout_pdf(
                slides,
                str(out_pdf),
                cols=2,
                rows=1,
                landscape=True,
                show_file_titles=show_titles,
                margin_mode=mode,
            )
            assert pages == 1
            assert out_pdf.is_file()


def test_borderless_has_minimal_margins():
    mx, mt, mb, px, py = get_layout_spacing("borderless")
    assert mx <= 4 and mt <= 4 and px <= 4 and py <= 4
    preview = generate_layout_preview(3, 2, landscape=True, margin_mode="borderless")
    assert preview.size[0] > 0 and preview.size[1] > 0
