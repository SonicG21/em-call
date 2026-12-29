"""Componentes da janela, com dimensões adaptadas à escala da tela."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from activity import IMAGES
from PIL import Image, ImageTk
from shell_ui import ART, PHOTOS

BG = "#17181f"
FIELD = "#232430"
LINE = "#393949"
FG = "#f3f0fc"
MUTED = "#c0bfd2"
MINT = "#86f1ca"
LILAC = "#bcaeff"
BODY = "Segoe UI"
SCALE = 1.0


def px(value):
    return round(SCALE * value)


def font(size=14, bold=False, mono=False):
    return ("Consolas" if mono else BODY, -px(size), "bold" if bold else "normal")


def theme(root):
    global SCALE
    SCALE = min(2.5, max(1, root.winfo_fpixels("1i") / 96))
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(
        "TCombobox",
        padding=px(7),
        fieldbackground=FIELD,
        foreground=FG,
        bordercolor=LINE,
        lightcolor=LINE,
        darkcolor=LINE,
        arrowcolor=LILAC,
        background=FIELD,
        arrowsize=px(14),
        selectbackground=FIELD,
        selectforeground=FG,
    )
    s.map(
        "TCombobox",
        fieldbackground=[("readonly", FIELD)],
        foreground=[("readonly", FG)],
        background=[("active", "#343447")],
        bordercolor=[("focus", LILAC)],
    )
    root.option_add("*TCombobox*Listbox.font", font())
    root.option_add("*TCombobox*Listbox.background", FIELD)
    root.option_add("*TCombobox*Listbox.foreground", FG)
    root.option_add("*TCombobox*Listbox.selectBackground", "#4b4268")
    root.option_add("*TCombobox*Listbox.selectForeground", FG)


def frame(parent, bg=BG):
    return tk.Frame(parent, bg=bg, bd=0, highlightthickness=0)


def label(parent, text="", *, size=14, color=FG, bold=False, mono=False, wrap=0):
    return tk.Label(
        parent,
        text=text,
        anchor="w",
        justify="left",
        fg=color,
        bg=parent["bg"],
        font=font(size, bold, mono),
        bd=0,
        padx=0,
        pady=0,
        wraplength=px(wrap),
        highlightthickness=0,
    )


def rounded(canvas, x, y, w, h, r, color):
    canvas.create_rectangle(x + r, y, x + w - r, y + h, fill=color, outline="")
    canvas.create_rectangle(x, y + r, x + w, y + h - r, fill=color, outline="")
    for left in (x, x + w - 2 * r):
        for top in (y, y + h - 2 * r):
            canvas.create_oval(left, top, left + 2 * r, top + 2 * r, fill=color, outline="")


def picture(key, size):
    file = PHOTOS / (key + ".png") if key in IMAGES else ART / (key + ".png")
    with Image.open(file) as src:
        art = src.convert("RGBA")
        art.thumbnail((px(size), px(size)), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(art)


class Action(tk.Canvas):
    def __init__(self, parent, text, fn, kind="normal", height=40, width=1, image=None):
        super().__init__(
            parent,
            bg=parent["bg"],
            width=px(width),
            height=px(height),
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            takefocus=1,
        )
        self.fn, self.text, self.kind, self.image = fn, text, kind, image
        self.hover, self.enabled, self.selected = False, True, False
        self.bind("<Configure>", self.draw)
        self.bind("<Enter>", lambda e: self.highlight(True))
        self.bind("<Leave>", lambda e: self.highlight(False))
        self.bind(
            "<ButtonRelease-1>",
            lambda e: (
                self.invoke()
                if 0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height()
                else None
            ),
        )
        self.bind("<Return>", lambda _: self.invoke())
        self.bind("<space>", lambda _: self.invoke())
        self.bind("<FocusIn>", self.draw)
        self.bind("<FocusOut>", self.draw)

    def highlight(self, hover):
        self.hover = hover
        self.draw()

    def invoke(self):
        if self.enabled:
            self.fn()

    def draw(self, *_):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10 or h < 10:
            return
        main = self.kind == "primary"
        hot = self.hover and self.enabled
        bg = (
            ("#cec4ff" if hot else LILAC)
            if main
            else ("#443863" if self.selected else ("#393a4b" if hot else "#292a38"))
        )
        fg = "#241f41" if main else (LILAC if self.selected else FG)
        if not self.enabled:
            bg, fg = FIELD, "#848397"
        focus = self.focus_get() is self
        border = px(2) if focus or self.selected else 0
        if border:
            rounded(self, 0, 0, w, h, px(10), FG if focus else LILAC)
        rounded(self, border, border, w - 2 * border, h - 2 * border, px(10) - border, bg)
        if self.image:
            self.create_image(w // 2, h // 2, image=self.image)
        else:
            self.create_text(
                w // 2, h // 2, text=self.text, fill=fg, font=font(14, main or self.selected)
            )


class Toggle(tk.Canvas):
    def __init__(self, parent, title, value, fn):
        super().__init__(
            parent,
            width=1,
            height=px(33),
            takefocus=1,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            bg=BG,
        )
        self.title, self.value, self.change = title, value, fn
        for e in ("<Configure>", "<FocusIn>", "<FocusOut>"):
            self.bind(e, self.draw)
        for e in ("<space>", "<Return>", "<Button-1>"):
            self.bind(e, self.toggle)

    def toggle(self, _=None):
        if self.change(not self.value):
            self.value = not self.value
        self.draw()

    def draw(self, *_):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        self.create_text(
            0,
            h // 2,
            anchor="w",
            text=self.title,
            font=font(14, True),
            fill=LILAC if self.focus_get() is self else FG,
        )
        rounded(
            self,
            w - px(46),
            h // 2 - px(13),
            px(46),
            px(26),
            px(13),
            LILAC if self.value else "#505268",
        )
        cx = w - px(13 if self.value else 33)
        r = px(9.5)
        self.create_oval(
            cx - r, h // 2 - r, cx + r, h // 2 + r, fill="#292240" if self.value else FG, outline=""
        )


def window(win, title, width, height):
    win.title(title)
    win.configure(bg=BG)
    try:
        win.iconbitmap(str(ART / "em-call.ico"))
    except tk.TclError:
        win.iconphoto(False, picture("em-call", 32))
    w, h = px(width), min(px(height), win.winfo_screenheight() - px(100))
    x, y = (
        max(0, (win.winfo_screenwidth() - w) // 2),
        max(0, (win.winfo_screenheight() - h) // 2 - px(26)),
    )
    win.geometry(f"{w}x{h}+{x}+{y}")
    win.resizable(False, False)
    canvas = tk.Canvas(win, bg=BG, bd=0, highlightthickness=0)
    bar = ttk.Scrollbar(win, orient="vertical", command=canvas.yview)
    canvas.pack(side="left", expand=True, fill="both")
    canvas.configure(yscrollcommand=bar.set)
    container = frame(canvas)
    slot = canvas.create_window(0, 0, window=container, anchor="nw")

    def resize(_=None):
        canvas.itemconfigure(slot, width=canvas.winfo_width())
        canvas.configure(scrollregion=canvas.bbox("all"))
        required = container.winfo_reqheight()
        if required > h + 1:
            if not bar.winfo_manager():
                bar.pack(side="right", fill="y")
        elif bar.winfo_manager():
            bar.pack_forget()

    canvas.bind("<Configure>", resize)
    container.bind("<Configure>", resize)

    def wheel(evt):
        if bar.winfo_manager():
            canvas.yview_scroll(-int(evt.delta / 120), "units")

    win.bind("<MouseWheel>", wheel)
    body = frame(container)
    body.pack(fill="both", expand=True, padx=px(22), pady=px(18))
    return body


def clipped(value, maximum):
    import tkinter.font as tkfont

    face = tkfont.Font(font=font(17, True))
    if face.measure(value) <= px(maximum):
        return value
    while value and face.measure(value + "…") > px(maximum):
        value = value[:-1]
    return value + "…"
