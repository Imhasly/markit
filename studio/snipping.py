"""Rectangular desktop selection in Windows physical screen coordinates."""
import ctypes
from ctypes import wintypes
import tkinter as tk


def enable_monitor_dpi():
    # Set awareness before Tk creates its first HWND. Windows otherwise scales
    # a system-aware window as a bitmap when it crosses to a different display.
    user = ctypes.windll.user32
    try:
        user.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        if user.SetThreadDpiAwarenessContext(-4):  # PER_MONITOR_AWARE_V2
            return
    except AttributeError:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        user.SetProcessDPIAware()


def display_rectangles():
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
                                       ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
    rectangles = []

    @callback_type
    def collect(monitor, dc, coordinates, data):
        rect = coordinates.contents
        rectangles.append((rect.left, rect.top, rect.right, rect.bottom))
        return True

    if not ctypes.windll.user32.EnumDisplayMonitors(None, None, collect, 0) or not rectangles:
        raise OSError("Windows could not read the display layout.")
    return rectangles


def choose_region(root, displays, completed):
    windows = []
    panels = []
    start = None

    def finish(box=None):
        for window in windows:
            window.destroy()
        completed(box)

    def press(event):
        nonlocal start
        start = event.x_root, event.y_root
        event.widget.grab_set()
        event.widget.focus_set()

    def bounds(event):
        x0, x1 = sorted((start[0], event.x_root))
        y0, y1 = sorted((start[1], event.y_root))
        return (x0, y0, x1, y1)

    def drag(event):
        if start is None:
            return
        x0, y0, x1, y1 = bounds(event)
        for canvas, left, top in panels:
            canvas.delete("selection")
            coords = (x0-left, y0-top, x1-left, y1-top)
            canvas.create_rectangle(*coords, outline="black", width=5, tags="selection")
            canvas.create_rectangle(*coords, outline="white", width=2, tags="selection")
            canvas.create_text(coords[2], coords[3]+8, anchor="ne", fill="white", font=("Bahnschrift SemiBold", -15),
                               text=f"{x1-x0} × {y1-y0} px", tags="selection")

    def release(event):
        if start is None:
            return
        box = bounds(event)
        if box[2]-box[0] >= 3 and box[3]-box[1] >= 3:
            finish(box)

    try:
        for left, top, right, bottom in displays:
            window = tk.Toplevel(root)
            windows.append(window)
            window.withdraw()
            window.overrideredirect(True)
            window.attributes("-topmost", True, "-alpha", .32)
            # An explicit '+' anchors a negative origin to the virtual desktop.
            window.geometry(f"{right-left}x{bottom-top}+{left}+{top}")
            canvas = tk.Canvas(window, bg="#101216", cursor="crosshair", bd=0, highlightthickness=0)
            canvas.pack(fill="both", expand=True)
            canvas.create_text(20, 20, anchor="nw", fill="white", font=("Bahnschrift SemiBold", -16),
                               text="Drag to snip   ·   Esc to cancel")
            panels.append((canvas, left, top))
            canvas.bind("<ButtonPress-1>", press)
            canvas.bind("<B1-Motion>", drag)
            canvas.bind("<ButtonRelease-1>", release)
            window.bind("<Escape>", lambda event: finish())
            window.protocol("WM_DELETE_WINDOW", finish)
            window.deiconify()
        windows[0].focus_force()
        return windows
    except Exception:
        for window in windows:
            window.destroy()
        raise
