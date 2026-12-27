# Compact PDF Maker

Turn PDF pages and images into a printable handout. Preview the layout as you work, give a dense slide extra space and add notes without changing the source files.

## Make a handout

1. Choose **Folder** or **Specific Files**, then select **Load Files & Review**.
2. Choose the output directory and enter a filename such as `week1_summary.pdf`. A filename is required.
3. Set the paper size, orientation, margins and grid. For six slides per sheet, start with two columns and three rows.
4. In **Slide Review & Edit**, put the slides in order. Give a wide chart a two-column span or add text, images and shapes to a slide.
5. Check **Live Preview** before exporting. A slide that spans multiple cells changes how the remaining slides fit on the page.

## Work with longer documents

- Use **Sections** to group material by topic.
- Open **PDF Text & Search** to find words in the text extracted from PDF pages. Image-only scans need a text layer for this to work.
- Enable searchable text when exporting if you want to find the original slide text in the handout.

## Run locally

Use Python with Tkinter available. From the repository root, preferably in a virtual environment, run

```sh
python -m pip install -r requirements.txt
python main.py
```

[requirements.txt](requirements.txt) pins Pillow and PyMuPDF. Use the image converter to make a PDF from existing images. For live webcam capture, install `opencv-python` in the same environment. You can still import an image without a webcam.

## Tests and packaging

```sh
python -m pip install pytest
python -m pytest -q
```

[The processor tests](tests/test_pdf_processor.py) cover mixed inputs, text extraction, slide spans, sections, annotations, image conversion, margins and preview rendering.

On Windows, run `.\build_and_test.ps1` in PowerShell to check syntax, run the tests and rebuild the portable package under `dist/`. The script also builds an executable if PyInstaller is installed.
