"""MarkIt interface kit: theme, display scaling, icons and the few widgets the editor is built from."""
import ctypes
import os
import tkinter as tk
from ctypes import wintypes
from functools import lru_cache
from pathlib import Path
from tkinter import font as tkfont

from PIL import Image, ImageDraw, ImageFont, ImageTk

# The look of the Productivity Tools family, kept here as MarkIt's own values: a blue-black card with
# panels a shade lighter, warm off-white words, one dim grey and one amber for the main action and
# for whatever is active. The chrome stays dark and quiet so the colored marks stand out.
SURFACE = "#101216"
BACKDROP = "#161A20"
WORKSPACE = "#1D222A"
LINE = "#343A45"
EDGE = "#343A45"
HOVER = "#1D222A"
PRESSED = "#272B34"
TEXT = "#ECE8E1"
MUTED = "#6B7280"
FAINT = "#6B7280"  # the family has the one dim grey
OFF = "#343A45"
INK = "#FFA630"
INK_HOVER = "#FAB65C"  # the amber a quarter of the way to the words' color
INK_PRESSED = "#CF882B"  # and a fifth of the way to the card's
FOCUS = "#7CC4FF"
LIVE = "#6FD9A6"  # MarkIt's green in the launcher
TIP = "#1D222A"

# Segoe Fluent Icons ships with Windows 11; Segoe MDL2 Assets carries the same code points on Windows 10.
GLYPHS = {
    "select": 0xE8B0, "pin": 0xE718, "highlight": 0xE7E6, "arrow": 0xE8AD, "text": 0xE97E, "pen": 0xEE56,
    "box": 0xE739, "ellipse": 0xEA3A, "pan": 0xE7C2, "undo": 0xE7A7, "redo": 0xE7A6, "snip": 0xF406,
    "paste": 0xE77F, "copy": 0xE8C8, "add": 0xE710, "minus": 0xE738, "delete": 0xE74D, "edit": 0xE70F,
    "rename": 0xE8AC, "check": 0xE73E, "down": 0xE70D, "folder": 0xE838, "images": 0xEE71, "image": 0xE91B,
    "fit": 0xE9A6, "keys": 0xE765, "link": 0xE71B, "file": 0xE8E5, "info": 0xE946, "warn": 0xE7BA,
    "document": 0xE8A5,
}

root = None
scale = 1.0
FACE, STRONG, LIGHT = "Bahnschrift", "Bahnschrift SemiBold", "Bahnschrift Light"
ICONS = None


def display_scale(window):
    """How much larger than 96 DPI the window's display draws. MARKIT_SCALE pins it for checks."""
    if os.environ.get("MARKIT_SCALE"):
        return float(os.environ["MARKIT_SCALE"])
    try:
        user = ctypes.windll.user32
        user.GetDpiForWindow.argtypes = [wintypes.HWND]
        return user.GetDpiForWindow(window.winfo_id()) / 96 or 1.0
    except (AttributeError, OSError):
        return 1.0


def start(window, factor=None):
    """Bind the kit to the Tk root and size everything for the display the window is on."""
    global root, scale, ICONS
    if window is not root:
        for cache in (_measure, _icon_face, icon, menu_icon, plate, swatch):
            cache.cache_clear()
    root = window
    scale = factor or display_scale(window)
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    ICONS = next((p for p in (fonts / "SegoeIcons.ttf", fonts / "segmdl2.ttf") if p.is_file()), None)


def px(n):
    return round(n * scale)


def font(size=13, bold=False):
    return (STRONG if bold else FACE, -px(size))


@lru_cache(maxsize=64)
def _measure(face, size):
    return tkfont.Font(root=root, family=face, size=size)


def text_width(value, size=13, bold=False):
    return _measure(*font(size, bold)).measure(value)


@lru_cache(maxsize=32)
def _icon_face(size):
    return ImageFont.truetype(str(ICONS), size)


def glyph(name, size, color):
    """A square icon as a PIL image: a Segoe Fluent glyph, or one of the few shapes drawn here."""
    if name in GLYPHS:
        image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        if ICONS:
            ImageDraw.Draw(image).text((size / 2, size / 2), chr(GLYPHS[name]), font=_icon_face(size),
                                       fill=color, anchor="mm")
        return image
    n = size * 4
    big = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    if name == "live":
        draw.ellipse((n * .08, n * .08, n * .92, n * .92), fill=LIVE)
    else:  # stroke samples: weight1, weight2, weight3
        t = n * {"weight1": .07, "weight2": .14, "weight3": .23}[name]
        draw.rounded_rectangle((n * .08, n / 2 - t / 2, n * .92, n / 2 + t / 2), t / 2, fill=color)
    return big.resize((size, size), Image.Resampling.LANCZOS)


@lru_cache(maxsize=512)
def icon(name, size, color):
    return ImageTk.PhotoImage(glyph(name, size, color), master=root)


@lru_cache(maxsize=64)
def menu_icon(name, width, height):
    """An icon, or nothing, on a clear tile. The tile is what gives a native menu row its height and margin."""
    tile = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    if name:
        mark = glyph(name, px(16), TEXT)
        tile.paste(mark, (width - mark.width - px(4), (height - mark.height) // 2), mark)
    return ImageTk.PhotoImage(tile, master=root)


@lru_cache(maxsize=512)
def plate(width, height, radius, fill, outline=None, border=1, corners=(True, True, True, True)):
    """A smooth rounded rectangle to sit behind a control."""
    k = 4
    image = Image.new("RGBA", (width * k, height * k), (0, 0, 0, 0))
    ImageDraw.Draw(image).rounded_rectangle((0, 0, width * k - 1, height * k - 1), radius * k, fill=fill,
                                            outline=outline, width=border * k if outline else 0, corners=corners)
    return ImageTk.PhotoImage(image.resize((width, height), Image.Resampling.LANCZOS), master=root)


@lru_cache(maxsize=128)
def swatch(size, colors, chosen):
    """A color dot with a ring when chosen; several colors make the pie that stands for automatic."""
    n = size * 4
    image = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    box = (n * .19, n * .19, n * .81, n * .81)
    if len(colors) == 1:
        draw.ellipse(box, fill=colors[0])
    for i, color in enumerate(colors if len(colors) > 1 else ()):
        draw.pieslice(box, -90 + 360 * i / len(colors), -90 + 360 * (i + 1) / len(colors), fill=color)
    if chosen:
        draw.ellipse((n * .03, n * .03, n * .97, n * .97), outline=TEXT, width=round(n * .065))
    return ImageTk.PhotoImage(image.resize((size, size), Image.Resampling.LANCZOS), master=root)


def _dwm(window, attribute, value):
    # Windows 11 window dressing. Earlier versions reject the attribute and keep their own look.
    try:
        number = ctypes.c_int(value)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(int(window.wm_frame(), 16)), attribute,
                                                   ctypes.byref(number), ctypes.sizeof(number))
    except (AttributeError, OSError, ValueError, tk.TclError):
        pass


def caption(window, color):
    """Color the title bar so it runs into the top bar, with its title and buttons in light ink."""
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    _dwm(window, 20, 1)  # Windows' dark title bar
    _dwm(window, 35, r | g << 8 | b << 16)


def center(window, parent):
    window.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - window.winfo_width()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - window.winfo_height()) // 2
    window.geometry(f"+{x}+{y}")


class Tooltip:
    """A small dark label naming a control and its shortcut once the pointer rests on it."""

    def __init__(self, widget, text, keys=""):
        self.widget, self.text, self.keys, self.job, self.tip = widget, text, keys, None, None
        widget.bind("<Enter>", self.wait, add="+")
        # A control's own <ButtonPress-1> binding would otherwise outrank the general one and leave the tip up.
        for event in ("<Leave>", "<ButtonPress>", "<ButtonPress-1>", "<Destroy>"):
            widget.bind(event, self.hide, add="+")

    def wait(self, event=None):
        self.hide()
        self.job = self.widget.after(500, self.show)

    def show(self):
        self.job = None
        w = self.widget
        tip = self.tip = tk.Toplevel(w, bg=TIP, padx=px(8), pady=px(5), highlightthickness=px(1),
                                     highlightbackground=EDGE)
        tip.withdraw()
        tip.wm_overrideredirect(True)
        tip.attributes("-topmost", True)
        tk.Label(tip, text=self.text, font=font(12), bg=TIP, fg=TEXT).pack(side="left")
        if self.keys:
            tk.Label(tip, text=self.keys, font=font(12), bg=TIP, fg=FAINT).pack(side="left", padx=(px(10), 0))
        tip.update_idletasks()
        tw, th = tip.winfo_reqwidth(), tip.winfo_reqheight()
        top = w.winfo_toplevel()
        x = w.winfo_rootx() + (w.winfo_width() - tw) // 2
        y = w.winfo_rooty() + w.winfo_height() + px(6)
        if y + th > top.winfo_rooty() + top.winfo_height():
            y = w.winfo_rooty() - th - px(6)
        x = max(top.winfo_rootx() + px(4), min(x, top.winfo_rootx() + top.winfo_width() - tw - px(4)))
        tip.geometry(f"+{x}+{y}")
        tip.deiconify()
        _dwm(tip, 33, 3)  # small rounded corners

    def hide(self, event=None):
        try:
            if self.job:
                self.widget.after_cancel(self.job)
            if self.tip:
                self.tip.destroy()
        except tk.TclError:
            pass
        self.job = self.tip = None


class Button(tk.Canvas):
    """A rounded button drawn on a canvas so it can carry an icon, a label and a menu arrow,
    with hover, pressed, chosen and disabled looks."""

    def __init__(self, parent, label="", icon=None, command=None, *, kind="ghost", tip="", keys="", height=32,
                 width=None, menu=False, bg=None, size=13, bold=True, glyph=16, corners=(True, True, True, True)):
        super().__init__(parent, width=1, height=px(height), bg=bg or parent["bg"], bd=0, highlightthickness=0,
                         takefocus=True, cursor="hand2")
        self.label, self.symbol, self.command, self.kind = label, icon, command, kind
        self.fixed, self.arrow, self.points, self.strong = width, menu, size, bold
        self.symbol_size, self.corners = px(glyph), corners
        self.hot = self.down = self.chosen = self.ring = False
        self.live = True
        for event, handler in (("<Enter>", self._enter), ("<Leave>", self._leave), ("<ButtonPress-1>", self._press),
                               ("<ButtonRelease-1>", self._release), ("<FocusIn>", self._focus),
                               ("<FocusOut>", self._focus), ("<space>", self._key), ("<Return>", self._key)):
            self.bind(event, handler)
        self.draw()
        if tip:
            Tooltip(self, tip, keys)

    def select(self, flag):
        if flag != self.chosen:
            self.chosen = flag
            self.draw()

    def enable(self, flag):
        if flag != self.live:
            self.live = flag
            self.configure(cursor="hand2" if flag else "arrow")
            self.draw()

    def relabel(self, label):
        if label != self.label:
            self.label = label
            self.draw()

    def invoke(self):
        if self.live and self.command:
            self.command()

    def _colors(self):
        outline = self.kind == "outline"
        if self.kind == "primary":
            if not self.live:
                return PRESSED, None, FAINT
            return (INK_PRESSED if self.down else INK_HOVER if self.hot else INK), None, SURFACE
        if not self.live:
            return (SURFACE if outline else None), (LINE if outline else None), OFF
        if self.chosen and self.kind == "tool":
            return PRESSED, None, INK
        fill = PRESSED if self.down or self.chosen else HOVER if self.hot else SURFACE if outline else None
        return fill, (EDGE if outline else None), (MUTED if self.kind == "quiet" else TEXT)

    def draw(self):
        gap, pad = px(7), px(11 if self.label else 8)
        words = text_width(self.label, self.points, self.strong) if self.label else 0
        content = words + (self.symbol_size if self.symbol else 0) + (gap if self.symbol and self.label else 0)
        if self.arrow:
            content += px(15)
        w, h = self.fixed or content + 2 * pad, int(self["height"])
        if int(self["width"]) != w:
            self.configure(width=w)
        fill, edge, ink = self._colors()
        self.delete("all")
        if fill or edge:
            self.create_image(0, 0, anchor="nw", image=plate(w, h, px(6), fill, edge, max(1, round(scale)), self.corners))
        if self.ring:
            self.create_image(0, 0, anchor="nw", image=plate(w, h, px(6), None, FOCUS, max(2, px(2)), self.corners))
        x = (w - content) / 2
        if self.symbol:
            self.create_image(x + self.symbol_size / 2, h / 2, image=icon(self.symbol, self.symbol_size, ink))
            x += self.symbol_size + gap
        if self.label:
            self.create_text(x, h / 2 - px(1), text=self.label, font=font(self.points, self.strong), fill=ink, anchor="w")
        if self.arrow:
            self.create_image((w + content) / 2 - px(4), h / 2 + px(1), image=icon("down", px(9), ink))

    def _enter(self, event):
        self.hot = True
        self.draw()

    def _leave(self, event):
        self.hot = self.down = False
        self.draw()

    def _press(self, event):
        if self.live:
            self.down = True
            self.draw()

    def _release(self, event):
        fire = self.down and 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()
        self.down = False
        self.draw()
        if fire:
            self.invoke()
            if self.winfo_exists():  # a menu or dialog may have swallowed the pointer leaving
                try:
                    self.hot = self.winfo_containing(*self.winfo_pointerxy()) is self
                except (KeyError, tk.TclError):
                    self.hot = False
                self.draw()

    def _focus(self, event):
        self.ring = event.type == tk.EventType.FocusIn
        self.draw()

    def _key(self, event):
        self.invoke()
        return "break"


class Swatch(tk.Canvas):
    """A round color choice that wears a ring while it is the active one."""

    def __init__(self, parent, colors, command, tip=""):
        super().__init__(parent, width=px(26), height=px(26), bg=parent["bg"], bd=0, highlightthickness=0,
                         cursor="hand2")
        self.colors, self.chosen, self.hot = tuple(colors), False, False
        self.bind("<Enter>", lambda e: self.warm(True))
        self.bind("<Leave>", lambda e: self.warm(False))
        self.bind("<ButtonRelease-1>", lambda e: command())
        self.draw()
        if tip:
            Tooltip(self, tip)

    def select(self, flag):
        if flag != self.chosen:
            self.chosen = flag
            self.draw()

    def warm(self, flag):
        self.hot = flag
        self.draw()

    def draw(self):
        size = int(self["width"])
        self.delete("all")
        if self.hot and not self.chosen:
            self.create_image(0, 0, anchor="nw", image=plate(size, size, size // 2, HOVER))
        self.create_image(0, 0, anchor="nw", image=swatch(size, self.colors, self.chosen))


class ScrollPanel(tk.Frame):
    """A vertically scrolling column with a slim bar that shows only when there is more to see."""

    def __init__(self, parent, bg):
        super().__init__(parent, bg=bg)
        self.span, self.offset = (0.0, 1.0), 0
        self.bar = tk.Canvas(self, bg=bg, bd=0, highlightthickness=0, width=px(10))
        self.canvas = tk.Canvas(self, bg=bg, bd=0, highlightthickness=0, width=10, height=20)
        self.canvas.pack(side="left", expand=True, fill="both")
        self.canvas.configure(yscrollcommand=self.set_scroll)
        self.body = tk.Frame(self.canvas, bg=bg)
        self.window = self.canvas.create_window(0, 0, anchor="nw", window=self.body)
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.window, width=e.width))
        self.bar.bind("<Configure>", lambda e: self.set_scroll(*self.span))
        self.bar.bind("<ButtonPress-1>", self.grab_bar)
        self.bar.bind("<B1-Motion>", self.drag_bar)

    def set_scroll(self, first, last):
        first, last = self.span = float(first), float(last)
        if last - first >= .999:
            self.bar.pack_forget()
            return
        if not self.bar.winfo_manager():
            self.bar.pack(side="right", fill="y")
        w, h, inset = self.bar.winfo_width(), self.bar.winfo_height(), px(4)
        self.bar.delete("all")
        self.bar.create_line(w / 2, first * h + inset, w / 2, max(first * h + inset + 1, last * h - inset),
                             width=px(4), capstyle="round", fill=EDGE)

    def grab_bar(self, event):
        first, last = self.span
        h = self.bar.winfo_height()
        self.offset = event.y - first * h if first * h <= event.y <= last * h else (last - first) * h / 2
        self.drag_bar(event)

    def drag_bar(self, event):
        self.canvas.yview_moveto((event.y - self.offset) / max(1, self.bar.winfo_height()))

    def reveal(self, widget):
        self.update_idletasks()
        y = widget.winfo_y()
        visible = self.canvas.canvasy(0)
        bottom = y + widget.winfo_height() - self.canvas.winfo_height()
        if y < visible or bottom > visible:
            self.canvas.yview_moveto(max(0, y if y < visible else bottom) / max(1, self.body.winfo_height()))


class Toast(tk.Label):
    """A short confirmation over the bottom of its host that leaves on its own."""

    def __init__(self, host):
        super().__init__(host, bg=TIP, fg=TEXT, font=font(13), padx=px(14), pady=px(9), compound="left", bd=0,
                         highlightthickness=px(1), highlightbackground=EDGE)
        self.job, self.message = None, ""

    def show(self, message, symbol="check", ms=3400):
        self.message = message
        self.configure(text="  " + message, image=icon(symbol, px(16), TEXT))
        self.place(relx=.5, rely=1, y=-px(22), anchor="s")
        self.lift()
        if self.job:
            self.after_cancel(self.job)
        self.job = self.after(ms, self.hide)

    def hide(self):
        if self.winfo_exists():  # the interface may have been rebuilt for another display while this was showing
            if self.job:
                self.after_cancel(self.job)
            self.place_forget()
        self.job = None


def label(parent, words):
    """A small heading as the family writes them: spaced capitals in the dim grey."""
    return tk.Label(parent, text=" ".join(words.upper()), font=(LIGHT, -px(10)), bg=parent["bg"], fg=FAINT, bd=0)


def placeholder(entry, hint):
    """Show a faint hint in an empty text box until it holds the caret or some words.
    Returns the function that re-checks it after the text is set from code."""
    tip = tk.Label(entry, text=hint, font=entry["font"], bg=entry["bg"], fg=FAINT, cursor="xterm", bd=0, padx=0, pady=0)

    def update(event=None):
        if entry.get("1.0", "end-1c") or entry.focus_get() is entry:
            tip.place_forget()
        else:
            tip.place(x=0, y=0)  # a text box places children inside its own padding
    entry.bind("<FocusIn>", lambda e: tip.place_forget(), add="+")
    entry.bind("<FocusOut>", update, add="+")
    tip.bind("<Button-1>", lambda e: entry.focus_set())
    return update


def popup(anchor, items, point=None):
    """Show a native menu under a control, or at a screen point. Items are (label, command) with an optional
    dict of keys=, icon=, checked= and enabled=; None draws a separator."""
    menu = tk.Menu(anchor, tearoff=False, font=font(13), bg=SURFACE, fg=TEXT, activebackground=HOVER,
                   activeforeground=TEXT, bd=0, activeborderwidth=0)
    for item in items:
        if item is None:
            menu.add_separator()
            continue
        label, command, options = (*item, {})[:3]
        symbol = options.get("icon") or ("check" if options.get("checked") else None)
        extra = {"label": " " + label, "command": command, "compound": "left",
                 "image": menu_icon(symbol, px(30), px(28))}
        if options.get("keys"):
            extra["accelerator"] = options["keys"]
        if options.get("enabled") is False:
            extra["state"] = "disabled"
        menu.add_command(**extra)
    x, y = point or (anchor.winfo_rootx(), anchor.winfo_rooty() + anchor.winfo_height() + px(2))
    try:
        menu.tk_popup(x, y)
    finally:
        menu.grab_release()
    return menu


def _dialog(parent, title):
    win = tk.Toplevel(parent, bg=SURFACE)
    win.withdraw()
    win.title(title)
    win.transient(parent)
    win.resizable(False, False)
    body = tk.Frame(win, bg=SURFACE, padx=px(22), pady=px(18))
    body.pack(fill="both", expand=True)
    win.bind("<Escape>", lambda e: win.destroy())
    return win, body


def ask(parent, title, prompt, initial="", action="Save"):
    """A one-line question in the app's own style. Returns the trimmed answer, or None when cancelled."""
    win, body = _dialog(parent, title)
    tk.Label(body, text=prompt, font=font(13, True), bg=SURFACE, fg=TEXT, anchor="w").pack(fill="x")
    field = tk.Frame(body, bg=SURFACE, highlightthickness=px(1), highlightbackground=INK, padx=px(8), pady=px(6))
    field.pack(fill="x", pady=(px(8), px(16)))
    entry = tk.Entry(field, width=48, font=font(13), bg=SURFACE, fg=TEXT, insertbackground=INK, relief="flat",
                     bd=0, highlightthickness=0, selectbackground=EDGE, selectforeground=TEXT)
    entry.insert(0, initial)
    entry.select_range(0, "end")
    entry.pack(fill="x")
    result = []

    def apply(event=None):
        if entry.get().strip():
            result.append(entry.get().strip())
            win.destroy()
        return "break"
    Button(body, action, command=apply, kind="primary").pack(side="right")
    Button(body, "Cancel", command=win.destroy, kind="outline").pack(side="right", padx=px(8))
    win.bind("<Return>", apply)
    win.deiconify()
    center(win, parent)
    caption(win, SURFACE)
    win.grab_set()
    entry.focus_set()
    parent.wait_window(win)
    return result[0] if result else None


def sheet(parent, title, groups):
    """A reference card of titled groups of (action, keys) rows, two groups to a row."""
    win, body = _dialog(parent, title)
    for i, (heading, rows) in enumerate(groups):
        cell = tk.Frame(body, bg=SURFACE)
        cell.grid(row=i // 2, column=i % 2, sticky="nw", padx=(0, px(40) if i % 2 == 0 else 0), pady=(0, px(18)))
        cell.columnconfigure(0, minsize=px(210))
        label(cell, heading).grid(row=0, column=0, sticky="w", pady=(0, px(6)))
        for r, (action, keys) in enumerate(rows, 1):
            tk.Label(cell, text=action, font=font(13), bg=SURFACE, fg=TEXT).grid(row=r, column=0, sticky="w", pady=px(3))
            tk.Label(cell, text=keys, font=font(12, True), bg=HOVER, fg=MUTED, padx=px(6), pady=px(1)).grid(
                row=r, column=1, sticky="e", padx=(px(24), 0), pady=px(3))
    win.bind("<Return>", lambda e: win.destroy())
    win.deiconify()
    center(win, parent)
    caption(win, SURFACE)
    win.grab_set()
    win.focus_set()
    return win
