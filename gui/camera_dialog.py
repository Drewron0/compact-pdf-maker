"""
In-app Camera Capture dialog.
Uses OpenCV (cv2) for live webcam preview & instant snapshot capture when installed.
When OpenCV is unavailable, offers one-click launch of Windows Camera plus instant
photo import straight into the compact PDF slide deck.
"""
import importlib.util
import os
import platform
import subprocess
import tempfile
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Callable, List, Optional
from PIL import Image, ImageOps, ImageTk

from gui import theme


def has_opencv() -> bool:
    return importlib.util.find_spec("cv2") is not None


class CameraCaptureDialog(tk.Toplevel):
    def __init__(self, parent, on_capture_paths: Callable[[List[str]], None]):
        super().__init__(parent)
        self.title("Camera Capture to Handout")
        self.geometry("760x600")
        self.minsize(640, 480)
        self.configure(bg=theme.BG_APP)
        self.transient(parent)
        self.grab_set()

        self.on_capture_paths = on_capture_paths
        self.captured_paths: List[str] = []
        self._cap = None
        self._running = False
        self._live_tk: Optional[ImageTk.PhotoImage] = None
        self._last_frame_pil: Optional[Image.Image] = None
        self._capture_dir = os.path.join(tempfile.gettempdir(), "compact_pdf_captures")
        os.makedirs(self._capture_dir, exist_ok=True)

        self.device_var = tk.IntVar(value=0)
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._close)

        if has_opencv():
            self.after(150, self._start_camera)

    def _build_ui(self):
        hdr = tk.Frame(self, bg=theme.BG_APP)
        hdr.pack(fill=tk.X, padx=14, pady=(12, 6))
        tk.Label(hdr, image=theme.get_icon("camera", 20, theme.ACCENT), bg=theme.BG_APP).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Label(hdr, text="Camera Capture", style="Header.TLabel").pack(side=tk.LEFT)
        self.status_lbl = ttk.Label(hdr, text="", style="Muted.TLabel")
        self.status_lbl.pack(side=tk.RIGHT)

        view_card = theme.SoftCard(self, padding=8)
        view_card.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 8))
        vb = view_card.body

        if has_opencv():
            self.preview_lbl = tk.Label(vb, bg="#0F172A", text="Starting camera...", fg="#E2E8F0", font=theme.FONT_BODY)
            self.preview_lbl.pack(fill=tk.BOTH, expand=True)
        else:
            fallback = tk.Frame(vb, bg=theme.BG_CARD)
            fallback.pack(expand=True, pady=24)
            tk.Label(fallback, image=theme.get_icon("camera", 48, theme.ACCENT), bg=theme.BG_CARD).pack(pady=(0, 10))
            ttk.Label(fallback, text="Live webcam preview needs opencv-python (optional).", style="CardTitle.TLabel").pack(pady=(0, 4))
            ttk.Label(
                fallback,
                text="You can launch your system Camera app and import the photo right into your handout,\nor install opencv-python for live capture inside this window.",
                style="CardMuted.TLabel",
                justify=tk.CENTER,
            ).pack(pady=(0, 14))
            fbtns = tk.Frame(fallback, bg=theme.BG_CARD)
            fbtns.pack()
            if platform.system() == "Windows":
                ttk.Button(
                    fbtns,
                    text="Open Windows Camera",
                    image=theme.get_icon("camera", 15, "#FFFFFF"),
                    compound=tk.LEFT,
                    style="Accent.TButton",
                    command=self._open_windows_camera,
                ).pack(side=tk.LEFT, padx=4)
            ttk.Button(
                fbtns,
                text="Import Photo(s)",
                image=theme.get_icon("image", 15, theme.ACCENT),
                compound=tk.LEFT,
                style="Soft.TButton",
                command=self._import_photos,
            ).pack(side=tk.LEFT, padx=4)
            self.preview_lbl = None

        # Controls card
        ctrl_card = theme.SoftCard(self, padding=8)
        ctrl_card.pack(fill=tk.X, padx=14, pady=(0, 12))
        cb = ctrl_card.body

        self.count_lbl = ttk.Label(cb, text="Captured: 0 photo(s)", style="Card.TLabel")
        self.count_lbl.pack(side=tk.LEFT, padx=(4, 10))

        if has_opencv():
            ttk.Label(cb, text="Cam:", style="CardMuted.TLabel").pack(side=tk.LEFT)
            ttk.Spinbox(cb, from_=0, to=5, textvariable=self.device_var, width=3, command=self._restart_camera).pack(side=tk.LEFT, padx=(2, 8))
            ttk.Button(
                cb,
                text="Snap Photo",
                image=theme.get_icon("camera", 15, "#FFFFFF"),
                compound=tk.LEFT,
                style="Accent.TButton",
                command=self._snap,
            ).pack(side=tk.LEFT, padx=4)
            ttk.Button(
                cb,
                text="Import File",
                style="Soft.TButton",
                command=self._import_photos,
            ).pack(side=tk.LEFT, padx=4)

        ttk.Button(
            cb,
            text="Add to Handout",
            image=theme.get_icon("check", 14, "#FFFFFF"),
            compound=tk.LEFT,
            style="Success.TButton",
            command=self._commit_captures,
        ).pack(side=tk.RIGHT, padx=(4, 0))
        ttk.Button(cb, text="Cancel", command=self._close).pack(side=tk.RIGHT)

    def _open_windows_camera(self):
        try:
            subprocess.Popen(["cmd", "/c", "start", "microsoft.windows.camera:"], shell=False)
            self.status_lbl.configure(text="Windows Camera opened — take a photo, then click Import Photo(s).")
        except Exception as e:
            messagebox.showerror("Camera Error", f"Could not open Windows Camera:\n{e}", parent=self)

    def _import_photos(self):
        files = filedialog.askopenfilenames(
            parent=self,
            title="Select Camera Photos",
            filetypes=[("Image Files", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All Files", "*.*")],
        )
        for f in files:
            abs_f = os.path.abspath(f)
            if os.path.isfile(abs_f):
                self.captured_paths.append(abs_f)
        self._update_count()

    def _start_camera(self):
        try:
            import cv2
            self._cap = cv2.VideoCapture(self.device_var.get())
            if not self._cap.isOpened():
                self.status_lbl.configure(text="No webcam detected — use Import File.")
                if self.preview_lbl:
                    self.preview_lbl.configure(text="No webcam found at this index.\nTry another Cam index or click Import File.")
                return
            self._running = True
            self.status_lbl.configure(text="Live preview active")
            self._poll_frame()
        except Exception as e:
            self.status_lbl.configure(text=f"Camera error: {e}")

    def _restart_camera(self):
        self._stop_camera()
        self.after(120, self._start_camera)

    def _stop_camera(self):
        self._running = False
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None

    def _poll_frame(self):
        if not self._running or self._cap is None or not self.winfo_exists():
            return
        try:
            import cv2
            ok, frame = self._cap.read()
            if ok and frame is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                pil = Image.fromarray(rgb)
                self._last_frame_pil = pil
                disp = pil.copy()
                pw = max(200, self.preview_lbl.winfo_width() - 8)
                ph = max(150, self.preview_lbl.winfo_height() - 8)
                disp.thumbnail((pw, ph), Image.Resampling.BILINEAR)
                self._live_tk = ImageTk.PhotoImage(disp)
                self.preview_lbl.configure(image=self._live_tk, text="")
        except Exception:
            pass
        self.after(33, self._poll_frame)

    def _snap(self):
        if self._last_frame_pil is None:
            messagebox.showwarning("No Frame", "No camera frame available yet.", parent=self)
            return
        ts = int(time.time() * 1000)
        out = os.path.join(self._capture_dir, f"capture_{ts}.jpg")
        ImageOps.exif_transpose(self._last_frame_pil).convert("RGB").save(out, quality=92)
        self.captured_paths.append(out)
        self._update_count()
        self.status_lbl.configure(text=f"Saved capture #{len(self.captured_paths)}")

    def _update_count(self):
        self.count_lbl.configure(text=f"Captured: {len(self.captured_paths)} photo(s)")

    def _commit_captures(self):
        if not self.captured_paths:
            messagebox.showwarning("No Photos", "Capture or import at least one photo first.", parent=self)
            return
        self._stop_camera()
        self.on_capture_paths(list(self.captured_paths))
        self.destroy()

    def _close(self):
        self._stop_camera()
        self.destroy()
