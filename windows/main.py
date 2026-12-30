"""Em call para Windows 10 e 11 (x64). Rode o arquivo pronto ou este módulo."""

from __future__ import annotations

import queue
import sys
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import messagebox

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from card_editor import Editor
from desktop import Options
from engine import Engine
from rpc import Publisher
from shell_ui import USER, Tray, activate_existing, change_startup, startup_path
from widgets import (
    BG,
    FG,
    LINE,
    MINT,
    MUTED,
    Action,
    Toggle,
    font,
    frame,
    label,
    picture,
    px,
    rounded,
    theme,
    window,
)
from win_audio import WindowsWatch, discord_pipe


class App:
    def __init__(self, root, background=False, diagnostic=False):
        self.root = root
        self.done = False
        self.editor = None
        self.events = queue.SimpleQueue()
        self.options = Options(enabled=False) if diagnostic else Options.read()
        self.engine = Engine(self.options, Publisher(transport=discord_pipe), WindowsWatch)
        self.last = None
        self.last_second = None
        self.tray = None
        root.withdraw()
        theme(root)
        body = window(root, "Em call", 466, 535)
        title = frame(body)
        title.pack(fill="x", pady=(0, px(14)))
        label(title, "Em call", size=21, bold=True).pack(side="left")
        label(title, "DISCORD   /   VOZ", size=11, bold=True, color=MUTED).pack(side="right")
        self.art = {
            key: picture(key, 61) for key in ("em-call", "em-call-ativo", "em-call-pausado")
        }
        self.card = tk.Canvas(body, width=1, height=px(105), highlightthickness=0, bg=BG)
        self.card.pack(fill="x")
        self.card.bind("<Configure>", lambda _: self.draw_card())
        Action(body, "Personalizar atividade", self.edit, "primary", height=43).pack(
            fill="x", pady=(px(16), px(10))
        )
        actions = frame(body)
        actions.pack(fill="x")
        self.one = Action(actions, "Ocultar esta call", self.share)
        self.pause = Action(actions, "Pausar aviso", self.toggle)
        self.pause.pack(side="right", expand=True, fill="x")
        prefs = frame(body)
        prefs.pack(fill="x", pady=px(13))
        try:
            startup = startup_path().is_file()
        except OSError:
            startup = False
        self.switches = {}
        for key, caption, value in [
            ("timer", "Mostrar duração", self.options.timer),
            ("automatic", "Mostrar novas calls automaticamente", self.options.automatic),
            ("startup", "Iniciar com o Windows", startup),
        ]:
            sw = Toggle(prefs, caption, value, lambda val, k=key: self.option(k, val))
            sw.pack(fill="x", pady=px(4))
            self.switches[key] = sw
        frame(body, LINE).pack(fill="x", ipady=1)
        label(
            body,
            "Sem botão de entrada. O app não identifica o servidor nem as pessoas da call.",
            wrap=402,
            size=14,
            color=MUTED,
        ).pack(fill="x", pady=px(13))
        bottom = frame(body)
        bottom.pack(fill="x")
        Action(bottom, "Como funciona", self.help, width=143, height=35).pack(side="left")
        Action(bottom, "Sair", self.quit, width=75, height=35).pack(side="right")
        root.protocol("WM_DELETE_WINDOW", self.hide)
        if not diagnostic:
            try:
                self.tray = Tray(self.events)
            except OSError:
                self.tray = None
        if not background or not self.tray or not self.tray.present:
            root.deiconify()
        self.tick()

    def draw_card(self):
        v = self.engine.view
        ok = v.mode == "accepted"
        icon = (
            "em-call-ativo"
            if ok
            else ("em-call-pausado" if v.mode in ("paused", "hidden") else "em-call")
        )
        p = self.card
        p.delete("all")
        rounded(p, 0, 0, p.winfo_width(), px(105), px(16), "#213834" if ok else "#2a293f")
        p.create_image(px(49), px(52), image=self.art[icon])
        p.create_text(px(96), px(36), anchor="w", text=v.title, fill=FG, font=font(20, True))
        subtitle = {
            "idle": "O aviso aparece ao entrar em call."
            if self.options.automatic
            else "Você escolhe quando mostrar a call.",
            "accepted": v.duration() if self.options.timer else "Aviso aceito pelo Discord",
            "loading": "Verificando o áudio do Windows…",
            "unavailable": "Confira o microfone nas configurações de som.",
            "paused": "O aviso está desligado.",
            "hidden": "O aviso desta chamada está desligado.",
            "checking": "Verificando o uso do microfone…",
            "ambiguous": "Aguardando um único cliente de voz.",
            "sending": "Aguardando o Discord…",
            "retry": "O Discord ainda não aceitou o aviso.",
        }[v.mode]
        p.create_text(
            px(96),
            px(68),
            anchor="w",
            text=subtitle,
            width=px(306),
            fill=MINT if ok else MUTED,
            font=font(14, ok, ok and self.options.timer),
        )

    def refresh(self, force=False):
        v = self.engine.step()
        state = (v, self.options.timer, self.options.automatic, self.options.enabled)
        sec = v.duration() if v.since and self.options.timer else ""
        if self.last != state or force:
            self.pause.text = "Pausar aviso" if self.options.enabled else "Retomar aviso"
            self.pause.draw()
            self.one.text = "Mostrar esta call" if v.mode == "hidden" else "Ocultar esta call"
            if v.since and not self.one.winfo_manager():
                self.one.pack(side="left", expand=True, fill="x", padx=(0, px(8)))
            elif not v.since:
                self.one.pack_forget()
            self.one.draw()
            if self.tray:
                menu = [(1, "Abrir Em call"), (2, "Personalizar atividade"), (0, "")]
                if v.since:
                    menu.append((3, self.one.text))
                menu.extend([(4, self.pause.text), (0, ""), (5, "Sair")])
                self.tray.menu = menu
                key = (
                    "em-call-ativo"
                    if v.mode == "accepted"
                    else ("em-call-pausado" if v.mode in ("paused", "hidden") else "em-call")
                )
                self.tray.update("Em call · " + v.title, key)
                if not self.tray.present:
                    self.show()
        if self.last != state or self.last_second != sec or force:
            self.last, self.last_second = state, sec
            self.draw_card()

    def tick(self):
        actions = {1: self.show, 2: self.edit, 3: self.share, 4: self.toggle, 5: self.quit}
        while not self.events.empty():
            event = self.events.get_nowait()
            if event in actions:
                actions[event]()
            if self.done:
                return
        self.refresh()
        self.root.after(350, self.tick)

    def show(self):
        win = self.editor.win if self.editor else self.root
        win.deiconify()
        win.lift()
        win.focus_force()

    def edit(self):
        if self.editor:
            self.show()
        else:
            self.editor = Editor(self)

    def hide(self):
        if self.tray and self.tray.present:
            self.root.withdraw()
        else:
            self.quit()

    def save(self, **values):
        opt = replace(self.options, **values)
        opt.save()
        self.engine.options = self.options = opt
        if "automatic" in values:
            self.engine.share_current(opt.automatic)
        self.refresh(True)

    def option(self, key, val):
        try:
            if key == "startup":
                change_startup(val)
            else:
                self.save(**{key: val})
            return True
        except (OSError, ValueError) as err:
            messagebox.showerror(
                "Em call", "Não consegui salvar a opção.\n" + str(err), parent=self.root
            )
            return False

    def share(self):
        self.engine.share_current(not self.engine.sharing)
        self.refresh(True)

    def toggle(self):
        self.option("enabled", not self.options.enabled)

    def help(self):
        messagebox.showinfo(
            "Como funciona",
            "O Em call observa o uso do microfone pelo Discord sem gravar som. O teste de microfone também pode ativar o aviso.\n\n"
            "Desative a exibição automática para escolher quais chamadas mostrar. Mantenha a atividade visível nas configurações do Discord.\n\n"
            "Fechar a janela mantém o app na bandeja. Para removê-lo, desative a inicialização, clique em Sair e apague o executável.\n\n"
            "Versão 2.1.1 • Windows x64",
            parent=self.root,
        )

    def quit(self):
        if self.done:
            return
        self.done = True
        self.engine.close()
        if self.tray:
            self.tray.close()
        self.root.destroy()


def main():
    USER.SetProcessDPIAware()
    diagnostic = "--diagnostico" in sys.argv
    if not diagnostic and activate_existing():
        return 0
    root = tk.Tk()
    app = App(root, "--background" in sys.argv, diagnostic)
    if diagnostic:
        # Teste offline da interface e dos arquivos incorporados.
        root.update()
        app.edit()
        root.update()
        for i in (1, 2, 0):
            app.editor.tab(i)
            root.update()
        app.editor.gather().form()
        app.editor.cancel()
        app.quit()
        return 0
    if "--personalizar" in sys.argv:
        app.edit()
    try:
        root.mainloop()
    finally:
        if not app.done:
            app.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
