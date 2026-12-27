import os
import platform
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox
from typing import List

from core.layout_config import SectionConfig
from core.pdf_processor import load_slides_from_files, compile_handout_pdf
from gui import theme
from gui.camera_dialog import CameraCaptureDialog
from gui.controls_panel import ControlsPanel
from gui.image_to_pdf_dialog import ImageToPdfDialog
from gui.preview_panel import LayoutPreviewPanel
from gui.review_panel import SlideReviewPanel
from gui.sections_dialog import SectionsDialog


class HandoutGeneratorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Compact PDF Studio")
        self.root.geometry("1280x820")
        self.root.minsize(960, 620)

        self.sections: List[SectionConfig] = []

        # Apply airy soft-UI theme
        self.style = theme.apply_ttk_theme(self.root)
        self.status_var = tk.StringVar(value="Ready — select files/folder, load slides, customize layout, and compile.")

        self._build_layout()
        self._setup_keybindings()

    def _build_layout(self):
        # Bottom status bar
        status_wrap = tk.Frame(self.root, bg=theme.BG_CARD, highlightbackground=theme.BORDER_SOFT, highlightthickness=1)
        status_wrap.pack(side=tk.BOTTOM, fill=tk.X)
        self.status_bar = ttk.Label(status_wrap, textvariable=self.status_var, style="Status.TLabel", anchor="w", padding=(10, 4))
        self.status_bar.pack(fill=tk.X)

        # Main split layout
        self.main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.main_paned.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # Left sidebar: Controls
        self.controls_panel = ControlsPanel(
            self.main_paned,
            on_load_callback=self.on_load_pdfs,
            on_layout_change_callback=self.on_layout_changed,
            on_open_img2pdf=self.open_image_to_pdf,
            on_open_camera=self.open_camera,
            on_open_sections=self.open_sections,
        )
        self.main_paned.add(self.controls_panel, weight=0)

        # Right area: Dynamic Preview & Slide Review tabs
        self.right_container = tk.Frame(self.main_paned, bg=theme.BG_APP)
        self.main_paned.add(self.right_container, weight=1)

        self.notebook = ttk.Notebook(self.right_container)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.review_panel = SlideReviewPanel(
            self.notebook,
            on_compile_callback=self.on_compile_pdf,
            on_status_msg=self.status_var.set,
            on_slides_changed=self.on_layout_changed,
            get_sections_fn=lambda: self.sections,
        )

        self.preview_panel = LayoutPreviewPanel(
            self.notebook,
            get_settings_fn=self.controls_panel.get_full_layout_settings,
            get_slides_fn=lambda: self.review_panel.raw_slides,
            get_sections_fn=lambda: self.sections,
        )

        self.notebook.add(self.preview_panel, text="  1. Live Preview  ")
        self.notebook.add(self.review_panel, text="  2. Slide Review & Edit  ")
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        self.root.after(120, self.preview_panel.refresh_preview)

    def _on_tab_changed(self, event):
        sel = self.notebook.select()
        if sel == str(self.review_panel):
            self.root.focus_set()
        elif sel == str(self.preview_panel):
            self.preview_panel.refresh_preview()

    def _setup_keybindings(self):
        try:
            self.root.unbind_class("TNotebook", "<Key-Left>")
            self.root.unbind_class("TNotebook", "<Key-Right>")
        except Exception:
            pass
        self.root.bind("<Left>", self._on_key_left)
        self.root.bind("<Right>", self._on_key_right)
        self.root.bind("<space>", self._on_key_space)

    def _is_text_input_focused(self) -> bool:
        focused = self.root.focus_get()
        if focused is None:
            return False
        return focused.winfo_class() in (
            "Entry", "TEntry", "Spinbox", "TSpinbox", "Text", "Listbox", "TCombobox",
            "Button", "TButton",
        )

    def _on_key_left(self, event):
        if self._is_text_input_focused() or not self.review_panel.raw_slides:
            return None
        if self.notebook.select() == str(self.review_panel):
            self.review_panel.nav_slide(-1)
            return "break"

    def _on_key_right(self, event):
        if self._is_text_input_focused() or not self.review_panel.raw_slides:
            return None
        if self.notebook.select() == str(self.review_panel):
            self.review_panel.nav_slide(1)
            return "break"

    def _on_key_space(self, event):
        if self._is_text_input_focused() or not self.review_panel.raw_slides:
            return None
        if self.notebook.select() == str(self.review_panel):
            self.review_panel.toggle_keep()
            return "break"

    def on_layout_changed(self):
        self.preview_panel.refresh_preview()

    # --- Tool Dialogs ---

    def open_image_to_pdf(self):
        ImageToPdfDialog(self.root, on_add_to_handout=self._append_file_paths)

    def open_camera(self):
        CameraCaptureDialog(self.root, on_capture_paths=self._append_file_paths)

    def open_sections(self):
        def _on_sec_change(secs):
            self.sections = secs
            self.review_panel.refresh_sections_list()
            self.preview_panel.refresh_preview()
            self.status_var.set(f"Updated sections ({len(self.sections)} active).")

        SectionsDialog(self.root, self.sections, on_change=_on_sec_change)

    def _append_file_paths(self, paths: List[str]):
        if not paths:
            return
        try:
            new_slides = load_slides_from_files(paths)
            if new_slides:
                self.review_panel.append_slides(new_slides)
                self.notebook.select(self.review_panel)
                self.preview_panel.refresh_preview()
                self.status_var.set(f"Added {len(new_slides)} slide(s) from {len(paths)} file(s).")
        except Exception as e:
            messagebox.showerror("Import Error", f"Could not add files:\n{e}")

    # --- Load & Compile ---

    def on_load_pdfs(self):
        pdf_paths = self.controls_panel.get_selected_pdf_paths()
        if not pdf_paths:
            messagebox.showwarning("No Supported Files Found", "No supported PDF, document, or image files were found from your selection.")
            return

        self.controls_panel.load_btn.configure(state=tk.DISABLED)
        self.status_var.set(f"Loading slides and text from {len(pdf_paths)} file(s)...")
        self.root.update_idletasks()

        try:
            slides = load_slides_from_files(pdf_paths)
            if not slides:
                messagebox.showwarning("Empty", "No pages could be extracted from the selected files.")
                self.status_var.set("Ready")
                return

            self.review_panel.load_slides(slides)
            self.preview_panel.reset_page()
            self.notebook.select(self.review_panel)
            self.root.focus_set()
            self.status_var.set(f"Loaded {len(slides)} slide(s) from {len(pdf_paths)} file(s). Ready to review & edit.")
        except Exception as e:
            messagebox.showerror("Error Loading Files", f"An error occurred while loading slides:\n{e}")
            self.status_var.set("Error loading files.")
        finally:
            self.controls_panel.load_btn.configure(state=tk.NORMAL)

    def on_compile_pdf(self):
        output_dir, output_filename = self.controls_panel.get_output_config()
        if not output_dir:
            messagebox.showerror("Missing Output Folder", "Please select a valid output directory before compiling.")
            return
        if not output_filename:
            self.controls_panel.focus_filename_entry()
            messagebox.showwarning("Filename Required", "Please enter an output filename before compiling (e.g. week1_summary.pdf).")
            return
        if os.path.splitext(output_filename)[1].lower() != ".pdf":
            output_filename += ".pdf"

        output_path = os.path.join(output_dir, output_filename)
        s = self.controls_panel.get_full_layout_settings()

        self.review_panel.compile_btn.configure(state=tk.DISABLED)
        self.status_var.set("Compiling PDF with exact page sizes & searchable text...")
        self.root.update_idletasks()

        try:
            pages = compile_handout_pdf(
                self.review_panel.raw_slides,
                output_path,
                cols=s["cols"],
                rows=s["rows"],
                landscape=s["landscape"],
                show_file_titles=s["show_file_titles"],
                margin_mode=s["margin_mode"],
                page_size=s["page_size"],
                custom_w_mm=s["custom_w_mm"],
                custom_h_mm=s["custom_h_mm"],
                margin_x_mm=s["margin_x_mm"],
                margin_top_mm=s["margin_top_mm"],
                margin_bottom_mm=s["margin_bottom_mm"],
                padding_x_mm=s["padding_x_mm"],
                padding_y_mm=s["padding_y_mm"],
                show_page_numbers=s["show_page_numbers"],
                sections=self.sections if self.sections else None,
                embed_searchable_text=s["embed_searchable_text"],
            )

            if pages == 0:
                messagebox.showinfo("Cancelled", "No slides were kept for handout generation.")
                self.status_var.set("Compilation cancelled: 0 slides kept.")
                return

            self.status_var.set(f"Compiled {pages} page(s) → {output_path}")
            messagebox.showinfo("Success", f"PDF compiled successfully!\nPages: {pages}\nSaved to:\n{output_path}")

            abs_dir = os.path.abspath(output_dir)
            try:
                if platform.system() == "Windows":
                    os.startfile(abs_dir)
                elif platform.system() == "Darwin":
                    subprocess.call(["open", abs_dir])
                else:
                    subprocess.call(["xdg-open", abs_dir])
            except Exception as e:
                print(f"Could not open directory: {e}")

        except Exception as e:
            messagebox.showerror("Compilation Error", f"Failed to compile PDF:\n{e}")
            self.status_var.set("Compilation error.")
        finally:
            self.review_panel.compile_btn.configure(state=tk.NORMAL)
