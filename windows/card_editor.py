"""Editor local. Alterações só são publicadas quando o usuário salva."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from io import BytesIO
from tkinter import ttk

from activity import IMAGES, KINDS, Card
from image_http import LIMIT, download
from PIL import Image, ImageTk
from widgets import (
    BG,
    FG,
    FIELD,
    LILAC,
    LINE,
    MINT,
    MUTED,
    Action,
    clipped,
    font,
    frame,
    label,
    picture,
    px,
    rounded,
    window,
)


class Editor:
    def __init__(self, app):
        self.app = app
        self.win = win = tk.Toplevel(app.root)
        self.closed = False
        self.busy = True
        self.responses = queue.SimpleQueue()
        self.current_tab = 0
        self.photo_id = ""
        self.remote = None
        self.request = 0
        self.custom_url = ""
        main = window(win, "Personalizar atividade", 488, 630)
        if app.root.state() == "normal":
            win.transient(app.root)
        win.protocol("WM_DELETE_WINDOW", self.cancel)
        win.bind("<Escape>", lambda _: self.cancel())
        top = frame(main)
        top.pack(fill="x")
        label(top, "PRÉVIA DA ATIVIDADE", size=12, bold=True, color=MUTED).pack(side="left")
        Action(top, "Restaurar padrão", lambda: self.fill(Card()), height=32, width=152).pack(
            side="right"
        )
        self.preview = tk.Canvas(main, width=1, height=px(116), bd=0, highlightthickness=0, bg=BG)
        self.preview.pack(fill="x", pady=px(12))
        self.preview.bind("<Configure>", lambda _: self.refresh())
        tabs = frame(main)
        tabs.pack(fill="x")
        self.tabs = []
        for i, title in enumerate(("Texto", "Foto", "Exibição")):
            b = Action(tabs, title, lambda i=i: self.tab(i), height=36)
            b.pack(side="left", fill="x", expand=True, padx=px(2))
            self.tabs.append(b)
        body = frame(main)
        body.configure(height=px(267), width=1)
        body.pack(fill="x", pady=(px(14), px(6)))
        body.pack_propagate(False)
        self.pages = [frame(body) for _ in self.tabs]
        self.name = self.entry(self.pages[0], "Nome da atividade")
        self.details = self.entry(self.pages[0], "Descrição")
        self.state = self.entry(self.pages[0], "Complemento")
        self.hint(
            self.pages[0],
            "Use uma frase que possa aparecer em todas as chamadas que você decidir mostrar.",
        )
        self.photo_ui(self.pages[1])
        self.kind = self.combo(self.pages[2], "Tipo de atividade", list(KINDS.values()))
        self.display = self.combo(
            self.pages[2], "Texto na lista de amigos", ["Nome da atividade", "Descrição"]
        )
        self.hint(
            self.pages[2],
            "O Discord pode colocar o nome e a descrição em posições diferentes de acordo com o tipo de atividade.",
        )
        self.hint(self.pages[2], "Fora de uma chamada, o contador mostra um tempo de exemplo.")
        frame(main, LINE).pack(fill="x", ipady=1)
        self.note = label(main, size=13, color=MUTED, wrap=408)
        self.note.configure(height=2)
        self.note.pack(fill="x", pady=px(7))
        actions = frame(main)
        actions.pack(fill="x")
        Action(actions, "Cancelar", self.cancel, width=112).pack(side="left", padx=(0, px(10)))
        self.save_button = Action(actions, "Salvar atividade", self.save, "primary")
        self.save_button.pack(side="left", fill="x", expand=True)
        self.images = {code: picture(code, 64) for code in IMAGES}
        self.images[""] = picture("em-call", 64)
        self.badges = {code: picture(code, 26) for code in IMAGES}
        self.tab(0)
        self.fill(app.options.card)
        win.grab_set()
        win.focus_set()
        win.after(120, self.tick)

    def entry(self, parent, caption):
        label(parent, caption, bold=True).pack(fill="x", pady=(0, px(4)))
        var = tk.StringVar(self.win)
        e = tk.Entry(
            parent,
            textvariable=var,
            fg=FG,
            bg=FIELD,
            insertbackground=FG,
            selectbackground="#584d8b",
            font=font(),
            bd=0,
            relief="flat",
            highlightthickness=1,
            highlightcolor=LILAC,
            highlightbackground=LINE,
            width=8,
        )
        e.pack(fill="x", ipady=px(8), pady=(0, px(10)))
        var.trace_add("write", lambda *_: self.refresh())
        return var

    def combo(self, parent, caption, items):
        label(parent, caption, bold=True).pack(fill="x", pady=(0, px(4)))
        combo = ttk.Combobox(parent, state="readonly", values=items, font=font(), width=12)
        combo.pack(fill="x", pady=(0, px(10)))
        combo.current(0)
        combo.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        return combo

    def hint(self, parent, text):
        label(parent, text, size=13, color=MUTED, wrap=405).pack(fill="x", pady=(0, px(7)))

    def photo_ui(self, page):
        label(page, "Foto da atividade", bold=True).pack(fill="x")
        choices = frame(page)
        choices.pack(fill="x", pady=(px(6), px(10)))
        self.photos = {}
        for code in ["", *IMAGES]:
            img = picture(code, 28) if code else None
            btn = Action(choices, "Sem", lambda code=code: self.pick(code), height=43, image=img)
            btn.pack(side="left", expand=True, fill="x", padx=px(2))
            self.photos[code] = btn
        row = frame(page)
        row.pack(fill="x")
        linkcol = frame(row)
        linkcol.pack(side="left", fill="x", expand=True)
        self.link = self.entry(linkcol, "Ou cole o link HTTPS da sua foto")
        self.fetch_button = Action(row, "Ver foto", self.fetch, width=94, height=35)
        self.fetch_button.pack(side="right", padx=(px(8), 0), pady=(px(12), 0))
        row = frame(page)
        row.pack(fill="x")
        left, right = frame(row), frame(row)
        left.pack(side="left", expand=True, fill="x", padx=(0, px(8)))
        right.pack(side="left", expand=True, fill="x")
        self.tooltip = self.entry(left, "Legenda da foto")
        self.badge = self.combo(right, "Ícone pequeno", ["Nenhum", *IMAGES.values()])
        self.hint(
            page,
            "Use um link público e direto. O Discord receberá esse endereço quando a atividade aparecer.",
        )

    def tab(self, i):
        self.pages[self.current_tab].pack_forget()
        self.current_tab = i
        self.pages[i].pack(fill="both", expand=True)
        for pos, b in enumerate(self.tabs):
            b.selected = pos == i
            b.draw()
        self.refresh()

    def pick(self, code):
        self.photo_id = code
        self.link.set("")
        self.refresh()

    def fill(self, c):
        self.busy = True
        self.name.set(c.name)
        self.details.set(c.details)
        self.state.set(c.state)
        self.kind.current(list(KINDS).index(c.kind))
        self.display.current(int(c.show_details))
        self.photo_id = c.image if c.image in IMAGES else ""
        self.link.set("" if self.photo_id else c.image)
        self.tooltip.set(c.tooltip)
        self.badge.current(["", *IMAGES].index(c.badge))
        self.busy = False
        self.refresh()

    def gather(self):
        pic = self.link.get().strip() or self.photo_id
        return Card(
            name=self.name.get().strip(),
            details=self.details.get().strip(),
            state=self.state.get().strip(),
            kind=list(KINDS)[self.kind.current()],
            show_details=self.display.current() == 1,
            image=pic,
            tooltip=self.tooltip.get().strip() if pic else "",
            badge=["", *IMAGES][self.badge.current()] if pic else "",
        )

    def refresh(self):
        if self.busy or self.closed:
            return
        card = self.gather()
        if self.link.get().strip():
            self.photo_id = ""
        for key, b in self.photos.items():
            b.selected = key == card.image
            b.draw()
        self.paint(card)
        try:
            card.form()
            self.note.configure(
                text="As mudanças só aparecem no Discord depois de salvar.", fg=MUTED
            )
            valid = True
        except ValueError as err:
            self.note.configure(text=str(err), fg="#ffa6aa")
            valid = False
        self.save_button.enabled = valid
        self.save_button.draw()
        self.fetch_button.enabled = valid and bool(self.link.get().strip())
        self.fetch_button.draw()

    def paint(self, c):
        p = self.preview
        p.delete("all")
        rounded(p, 0, 0, p.winfo_width(), px(116), px(15), "#2c2942")
        photo = self.images.get(c.image)
        if not photo and c.image == self.custom_url:
            photo = self.remote
        if photo:
            p.create_image(px(54), px(58), image=photo)
        else:
            p.create_text(px(54), px(58), text="Foto", font=font(), fill=MUTED)
        if c.badge:
            p.create_image(px(82), px(80), image=self.badges[c.badge])
        top = KINDS[c.kind] + ("  " + c.name if c.kind != 0 else "")
        title = c.name if c.kind == 0 or not c.details else c.details
        desc = "  ·  ".join(t for t in (c.details if c.kind == 0 else "", c.state) if t)
        rows = [(top, 12, MUTED, False), (title, 17, FG, True)]
        if desc:
            rows.append((desc, 14, FG, False))
        if self.app.options.timer:
            rows.append((self.time_label(), 14, MINT, True))
        y = 58 - 11 * (len(rows) - 1)
        for txt, size, color, bold in rows:
            p.create_text(
                px(107),
                px(y),
                text=clipped(txt, 290),
                font=font(size, bold),
                anchor="w",
                fill=color,
                tags=("elapsed" if color == MINT else "text"),
            )
            y += 22

    def time_label(self):
        view = self.app.engine.view
        return view.duration() if view.since else "00:12:34"

    def tick(self):
        if self.closed:
            return
        self.preview.itemconfigure("elapsed", text=self.time_label())
        while not self.responses.empty():
            req, url, img = self.responses.get_nowait()
            if req == self.request and url == self.link.get().strip():
                self.custom_url = url
                self.remote = ImageTk.PhotoImage(img) if img else None
                self.refresh()
                if not img:
                    self.note.configure(
                        text="Confira o link direto e use PNG, JPG, GIF ou WebP de até 5 MB.",
                        fg="#ffa6aa",
                    )
        self.win.after(300, self.tick)

    def fetch(self):
        url = self.link.get().strip()
        self.request += 1
        req, size, target = self.request, px(68), self.responses
        self.note.configure(text="Carregando imagem…", fg=MUTED)
        self.fetch_button.enabled = False
        self.fetch_button.draw()

        def work():
            try:
                raw = download(url)
                if len(raw) > LIMIT:
                    raise ValueError
                with Image.open(BytesIO(raw), formats=["PNG", "JPEG", "GIF", "WEBP"]) as src:
                    if src.width * src.height > 16777216:
                        raise ValueError
                    src.thumbnail((size, size))
                    img = src.convert("RGBA")
            except Exception:  # noqa: BLE001 - mostra o erro da prévia na janela
                img = None
            target.put((req, url, img))

        threading.Thread(target=work, daemon=True).start()

    def save(self):
        try:
            self.app.save(card=self.gather())
        except (OSError, ValueError) as err:
            self.note.configure(text=str(err), fg="#ffa6aa")
        else:
            self.cancel()

    def cancel(self):
        self.closed = True
        self.win.grab_release()
        self.win.destroy()
        self.app.editor = None
