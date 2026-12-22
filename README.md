# Compact PDF Maker

A desktop tool that arranges PDF pages and images into printable handouts. Choose a grid, review the slides and export a single PDF.

## Make a handout

1. Select a folder or add individual files.
2. Pick an output directory and filename.
3. Set rows and columns. For six slides per sheet, try two columns and three rows.
4. Choose landscape orientation or file titles if needed, then load and review the slides before exporting.

## Run locally

Use Python with Tkinter available. From the project folder, preferably in a virtual environment, run

```sh
python -m pip install -r requirements.txt
python main.py
```

The interface uses Tkinter. [requirements.txt](requirements.txt) pins Pillow and PyMuPDF for processing images and PDF pages.
