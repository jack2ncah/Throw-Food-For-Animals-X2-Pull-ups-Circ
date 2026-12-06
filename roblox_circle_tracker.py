import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time

import cv2
import mss
import numpy as np
import pygetwindow as gw
from PIL import Image, ImageTk


class RobloxCircleTracker:
    def __init__(self, root):
        self.root = root
        self.root.title("Roblox Circle Tracker")
        self.root.geometry("940x700")
        self.root.minsize(760, 580)
        self.root.configure(bg="#111318")

        self.window = None
        self.region = None  # screen coordinates: left, top, width, height
        self.running = False
        self.worker = None
        self.frame_photo = None
        self.last_frame = None

        self.min_area = tk.IntVar(value=250)
        self.max_area = tk.IntVar(value=50000)
        self.min_circularity = tk.DoubleVar(value=0.76)
        self.status = tk.StringVar(value="Choose your Roblox window to begin.")

        self._build_ui()
        self.refresh_windows()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _build_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground="#20242d",
                        background="#20242d", foreground="white")
        style.configure("TButton", padding=7)

        header = tk.Frame(self.root, bg="#111318")
        header.pack(fill="x", padx=20, pady=(18, 8))
        tk.Label(header, text="ROBLOX CIRCLE TRACKER", bg="#111318",
                 fg="#f4f4f5", font=("Segoe UI", 19, "bold")).pack(anchor="w")
        tk.Label(header, text="Visual filled-circle detection • manual interaction only",
                 bg="#111318", fg="#9ca3af", font=("Segoe UI", 10)).pack(anchor="w", pady=(3, 0))

        controls = tk.Frame(self.root, bg="#1a1e26", highlightthickness=1,
                            highlightbackground="#303642")
        controls.pack(fill="x", padx=20, pady=10)

        tk.Label(controls, text="ROBLOX WINDOW", bg="#1a1e26", fg="#d1d5db",
                 font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w", padx=14, pady=(12, 4))
        self.window_combo = ttk.Combobox(controls, state="readonly", width=48)
        self.window_combo.grid(row=1, column=0, padx=14, pady=(0, 12), sticky="w")
        tk.Button(controls, text="Refresh", command=self.refresh_windows,
                  bg="#303846", fg="white", relief="flat").grid(row=1, column=1, padx=5)
        tk.Button(controls, text="Select detection area", command=self.select_window_and_region,
                  bg="#6d4aff", fg="white", activebackground="#8065ff",
                  relief="flat", padx=12).grid(row=1, column=2, padx=10)

        settings = tk.Frame(self.root, bg="#1a1e26", highlightthickness=1,
                            highlightbackground="#303642")
        settings.pack(fill="x", padx=20, pady=5)

        tk.Label(settings, text="DETECTION SETTINGS", bg="#1a1e26", fg="#d1d5db",
                 font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 4))
        self._slider(settings, "Minimum area", self.min_area, 30, 5000, 1)
        self._slider(settings, "Maximum area", self.max_area, 1000, 150000, 2)
        self._slider(settings, "Circularity", self.min_circularity, 0.50, 0.98, 3, resolution=0.01)

        actions = tk.Frame(self.root, bg="#111318")
        actions.pack(fill="x", padx=20, pady=10)
        self.start_button = tk.Button(actions, text="Start detection", command=self.start,
                                      bg="#6d4aff", fg="white", relief="flat",
                                      font=("Segoe UI", 10, "bold"), padx=18, pady=9)
        self.start_button.pack(side="left")
        self.stop_button = tk.Button(actions, text="Stop", command=self.stop,
                                     bg="#303846", fg="white", relief="flat",
                                     padx=18, pady=9, state="disabled")
        self.stop_button.pack(side="left", padx=8)
        self.region_label = tk.Label(actions, text="No region selected", bg="#111318",
                                     fg="#9ca3af", font=("Segoe UI", 9))
        self.region_label.pack(side="right")

        preview_box = tk.Frame(self.root, bg="#1a1e26", highlightthickness=1,
                               highlightbackground="#303642")
        preview_box.pack(fill="both", expand=True, padx=20, pady=(2, 10))
        tk.Label(preview_box, text="LIVE PREVIEW", bg="#1a1e26", fg="#d1d5db",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=12, pady=8)
        self.preview = tk.Label(preview_box, text="Select a Roblox window and detection area.",
                                bg="#0b0d11", fg="#8b93a1", font=("Segoe UI", 11))
        self.preview.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        tk.Label(self.root, textvariable=self.status, bg="#111318", fg="#a5b4fc",
                 anchor="w", font=("Segoe UI", 9)).pack(fill="x", padx=22, pady=(0, 12))

    def _slider(self, parent, label, variable, low, high, row, resolution=1):
        tk.Label(parent, text=label, bg="#1a1e26", fg="#cbd5e1",
                 font=("Segoe UI", 9)).grid(row=row, column=0, sticky="w", padx=14, pady=3)
        scale = tk.Scale(parent, from_=low, to=high, orient="horizontal",
                         variable=variable, resolution=resolution, length=300,
                         bg="#1a1e26", fg="white", troughcolor="#343b49",
                         highlightthickness=0, bd=0)
        scale.grid(row=row, column=1, sticky="w", padx=8, pady=1)

    def refresh_windows(self):
        titles = []
        self.window_map = []
        try:
            for win in gw.getAllWindows():
                title = (win.title or "").strip()
                if title and "roblox" in title.lower() and win.width > 100 and win.height > 100:
                    titles.append(f"{title}  ({win.width}x{win.height})")
                    self.window_map.append(win)
        except Exception as exc:
            self.status.set(f"Couldn't list windows: {exc}")
        self.window_combo["values"] = titles
        if titles:
            self.window_combo.current(0)
            self.status.set("Roblox window found. Select the detection area.")
        else:
            self.status.set("No Roblox window found. Open Roblox, then press Refresh.")

    def select_window_and_region(self):
        index = self.window_combo.current()
        if index < 0 or index >= len(self.window_map):
            messagebox.showwarning("Roblox window", "Select a Roblox window first.")
            return

        self.window = self.window_map[index]
        try:
            if self.window.isMinimized:
                self.window.restore()
            self.window.activate()
            time.sleep(0.35)
            left, top = int(self.window.left), int(self.window.top)
            width, height = int(self.window.width), int(self.window.height)
            if width < 100 or height < 100:
                raise RuntimeError("The Roblox window is too small.")
            with mss.mss() as sct:
                shot = np.array(sct.grab({"left": left, "top": top,
                                          "width": width, "height": height}))
            shot = cv2.cvtColor(shot, cv2.COLOR_BGRA2RGB)
            self._show_region_selector(shot, left, top)
        except Exception as exc:
            messagebox.showerror("Window capture error",
                                 f"Couldn't capture Roblox. Make sure it is visible and not minimized.\n\n{exc}")

    def _show_region_selector(self, rgb_image, screen_left, screen_top):
        selector = tk.Toplevel(self.root)
        selector.title("Select detection area")
        selector.attributes("-topmost", True)
        selector.resizable(False, False)

        h, w = rgb_image.shape[:2]
        pil = Image.fromarray(rgb_image)
        # Keep the selection overlay within a practical size on smaller displays.
        scale = min(1.0, 1100 / w, 720 / h)
        display_w, display_h = int(w * scale), int(h * scale)
        if scale != 1.0:
            pil = pil.resize((display_w, display_h), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(pil)

        canvas = tk.Canvas(selector, width=display_w, height=display_h,
                           cursor="crosshair", highlightthickness=0)
        canvas.pack()
        canvas.create_image(0, 0, image=photo, anchor="nw")
        canvas.image = photo

        start = {}
        rect = None

        def down(event):
            nonlocal rect
            start["x"], start["y"] = event.x, event.y
            if rect:
                canvas.delete(rect)
            rect = canvas.create_rectangle(event.x, event.y, event.x, event.y,
                                           outline="#a78bfa", width=3)

        def drag(event):
            if rect:
                canvas.coords(rect, start["x"], start["y"], event.x, event.y)

        def up(event):
            x1, y1 = start.get("x", 0), start.get("y", 0)
            x2, y2 = event.x, event.y
            x1, x2 = sorted((max(0, min(display_w, x1)), max(0, min(display_w, x2))))
            y1, y2 = sorted((max(0, min(display_h, y1)), max(0, min(display_h, y2))))
            if x2 - x1 < 12 or y2 - y1 < 12:
                self.status.set("Selection too small. Drag a larger rectangle.")
                return
            # Convert displayed coordinates back to physical screen coordinates.
            self.region = (
                screen_left + int(x1 / scale),
                screen_top + int(y1 / scale),
                int((x2 - x1) / scale),
                int((y2 - y1) / scale),
            )
            self.region_label.config(text=f"Region: {self.region[2]} x {self.region[3]}")
            self.status.set("Detection area selected. Press Start detection.")
            selector.destroy()

        canvas.bind("<ButtonPress-1>", down)
        canvas.bind("<B1-Motion>", drag)
        canvas.bind("<ButtonRelease-1>", up)
        tk.Label(selector, text="Drag a rectangle around the area to monitor. "
                               "Press Esc to cancel.",
                 bg="#20242d", fg="white", padx=8, pady=6).pack(fill="x")
        selector.bind("<Escape>", lambda _e: selector.destroy())

    @staticmethod
    def find_filled_circles(frame, min_area, max_area, min_circularity):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        found = []

        # Test both light and dark filled shapes against their local background.
        for mode in (cv2.THRESH_BINARY, cv2.THRESH_BINARY_INV):
            _, mask = cv2.threshold(gray, 0, 255, mode + cv2.THRESH_OTSU)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                           cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                area = cv2.contourArea(contour)
                if area < min_area or area > max_area:
                    continue
                perimeter = cv2.arcLength(contour, True)
                if perimeter <= 0:
                    continue
                circularity = 4 * np.pi * area / (perimeter * perimeter)
                if circularity < min_circularity:
                    continue
                x, y, w, h = cv2.boundingRect(contour)
                ratio = w / float(h) if h else 0
                if not 0.78 <= ratio <= 1.22:
                    continue
                hull_area = cv2.contourArea(cv2.convexHull(contour))
                solidity = area / hull_area if hull_area else 0
                if solidity < 0.88:
                    continue
                (cx, cy), radius = cv2.minEnclosingCircle(contour)
                found.append((int(cx), int(cy), int(radius), int(area)))

        # Remove duplicate detections caused by the two threshold passes.
        unique = []
        for candidate in found:
            x, y, r, _ = candidate
            if not any((x - ox) ** 2 + (y - oy) ** 2 < max(12, r // 2) ** 2
                       for ox, oy, _, _ in unique):
                unique.append(candidate)
        return unique

    def start(self):
        if not self.region:
            messagebox.showwarning("Detection area", "Select a detection area first.")
            return
        if self.running:
            return
        self.running = True
        self.start_button.config(state="disabled")
        self.stop_button.config(state="normal")
        self.status.set("Detection running. Keep the Roblox window visible.")
        self.worker = threading.Thread(target=self._capture_loop, daemon=True)
        self.worker.start()

    def stop(self):
        self.running = False
        self.start_button.config(state="normal")
        self.stop_button.config(state="disabled")
        self.status.set("Detection stopped.")

    def _capture_loop(self):
        left, top, width, height = self.region
        try:
            with mss.mss() as sct:
                while self.running:
                    shot = np.array(sct.grab({"left": left, "top": top,
                                              "width": width, "height": height}))
                    frame = cv2.cvtColor(shot, cv2.COLOR_BGRA2BGR)
                    circles = self.find_filled_circles(
                        frame, self.min_area.get(), self.max_area.get(),
                        self.min_circularity.get()
                    )
                    for x, y, radius, area in circles:
                        cv2.circle(frame, (x, y), radius, (180, 90, 255), 2)
                        cv2.circle(frame, (x, y), 3, (0, 255, 120), -1)
                        cv2.putText(frame, f"circle {area}px",
                                    (max(4, x - radius), max(18, y - radius - 7)),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.48,
                                    (180, 90, 255), 1, cv2.LINE_AA)
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    self.root.after(0, self._update_preview, rgb, len(circles))
                    time.sleep(0.04)
        except Exception as exc:
            self.root.after(0, self._capture_error, str(exc))

    def _update_preview(self, rgb, count):
        if not self.running:
            return
        self.last_frame = Image.fromarray(rgb)
        self._render_preview()
        self.status.set(f"Detection running • {count} filled-circle candidate(s) found")

    def _render_preview(self):
        if self.last_frame is None:
            return
        width = max(300, self.preview.winfo_width() - 12)
        height = max(200, self.preview.winfo_height() - 12)
        image = self.last_frame.copy()
        image.thumbnail((width, height), Image.Resampling.LANCZOS)
        self.frame_photo = ImageTk.PhotoImage(image)
        self.preview.configure(image=self.frame_photo, text="")

    def _capture_error(self, error):
        self.stop()
        messagebox.showerror("Capture error",
                             "Screen capture failed. Check that Roblox is visible and try again.\n\n" + error)

    def close(self):
        self.running = False
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = RobloxCircleTracker(root)
    root.mainloop()
