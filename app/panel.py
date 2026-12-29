"""Janela de controle e ícone da bandeja. Não lê a tela nem o cliente Discord."""
from __future__ import annotations
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import Gtk, Gdk, GdkPixbuf, AyatanaAppIndicator3 as Tray
import desktop

CSS = b"""
#frame, #surface { background: #17181f; color: #f7f6ff; }
#surface { font-family: 'Adwaita Sans', 'Noto Sans', sans-serif; font-size: 15px; }
#header { background: #17181f; border: none; box-shadow: none; min-height: 44px; }
#header .title, #header button { color: #f5f4ff; }
#header button { background: transparent; box-shadow: none; border: 0; }
#header button:hover { background: #343543; }
#surface label { color: #efedf9; }
#surface .card { background-image: linear-gradient(115deg, #2d2c46, #232433);
                 border: 1px solid #403e59; border-radius: 18px; }
#surface .card.active { background-image: linear-gradient(110deg, #203936, #232b32);
                         border-color: #315048; }
#surface .card.off { background: #242630; border-color: #383944; }
#surface label.big { font-size: 21px; font-weight: 700; }
#surface label.minor { font-size: 14px; color: #c1bfd4; }
#surface label.small { font-size: 13px; color: #bcbcd0; }
#surface label.elapsed { color: #85f3c4; font-weight: 600; font-size: 15px;
                         font-family: 'Adwaita Mono', monospace; }
#surface label.title { font-weight: 600; }
#surface button { background: #292a37; border: 0; box-shadow: none; text-shadow: none;
                  padding: 9px 14px; border-radius: 10px; min-height: 18px; }
#surface button:hover { background: #343648; }
#surface button.cta { background: #b9abff; font-weight: bold; padding: 12px; border-radius: 12px; }
#surface button.cta label { color: #252042; }
#surface button.cta:hover { background: #ccbeff; }
#surface button.cta:active { background: #a898fb; }
#surface button.danger label { color: #ffb6b0; }
#surface separator { background: #343542; min-height: 1px; }
#surface switch { background: #484959; border-radius: 24px; border: none;
                  box-shadow: none; min-width: 44px; min-height: 25px; }
#surface switch slider { background: #e4e1f1; min-width: 19px; min-height: 19px;
                         border-radius: 50%; margin: 3px; border: none; box-shadow: none; }
#surface switch:checked { background: #b9abff; }
#surface switch:checked slider { background: #241b46; }
#surface image { color: #bab0ff; }
#surface expander arrow { color: #b9abff; margin-right: 6px; }
#surface expander label { font-size: 14px; }
"""


def load_css(extra=b""):
    style = Gtk.CssProvider()
    style.load_from_data(CSS+extra)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def box(vertical=False, spacing=0):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                   spacing=spacing)


def pack(container, child, grow=False):
    container.pack_start(child, grow, True, 0)
    return child


def label(text="", style=None, wrap=False):
    out = Gtk.Label(label=text, xalign=0.0)
    if style:
        out.get_style_context().add_class(style)
    if wrap:
        out.set_line_wrap(True)
        out.set_max_width_chars(41)
    return out


def icon_name(view):
    if view.mode == "accepted":
        return "em-call-ativo"
    if view.mode == "paused":
        return "em-call-pausado"
    return "em-call"


def pixbuf(key, size):
    svg = desktop.icon(desktop.PALETTE[key])
    loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
    loader.set_size(size, size)
    loader.write(svg.encode())
    loader.close()
    return loader.get_pixbuf()


class Panel:
    def __init__(self, owner):
        self.owner = owner
        self.last_icon = None
        self.root = root = box(True, 16)
        root.set_name("surface")
        root.set_margin_start(24)
        root.set_margin_end(24)
        root.set_margin_top(10)
        root.set_margin_bottom(21)
        self.card = card = pack(root, box(False, 16))
        card.get_style_context().add_class("card")
        card.set_size_request(-1, 106)
        card.set_border_width(0)
        self.icon = pack(card, Gtk.Image())
        self.icon.set_margin_start(19)
        info = pack(card, box(True, 4), True)
        info.set_valign(Gtk.Align.CENTER)
        info.set_margin_end(17)
        self.heading = pack(info, label("", "big"))
        self.subtitle = pack(info, label("", "minor"))
        self.subtitle.set_max_width_chars(34)
        self.subtitle.set_line_wrap(True)

        self.edit = pack(root, Gtk.Button(label="Personalizar atividade"))
        self.edit.get_style_context().add_class("cta")
        self.edit.connect("clicked", lambda *_: owner.customize())
        tools_row = pack(root, box(False, 9))
        tools_row.set_homogeneous(True)
        self.current = pack(tools_row, Gtk.Button(label="Ocultar esta call"), True)
        self.current.set_no_show_all(True)
        self.current.connect("clicked", lambda *_: owner.toggle_current())
        self.current.get_style_context().add_class("outline")
        self.toggle = pack(tools_row, Gtk.Button(), True)
        self.toggle.connect("clicked", lambda *_: owner.toggle())

        rows = pack(root, box(True, 17))
        rows.set_margin_top(5)
        rows.set_margin_bottom(4)
        self.clock = self.option(rows, "Mostrar duração", owner.options.timer, "timer")
        self.automatic = self.option(rows, "Mostrar novas calls automaticamente", owner.options.automatic, "automatic")
        self.automatic.set_tooltip_text("Desative para escolher quais chamadas aparecem no perfil.")
        self.start = self.option(rows, "Iniciar com o sistema", desktop.autostart(), "startup")
        pack(root, Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        privacy = pack(root, box(False, 10))
        lock = pack(privacy, Gtk.Image.new_from_icon_name("changes-prevent-symbolic", Gtk.IconSize.BUTTON))
        lock.set_valign(Gtk.Align.START)
        lock.set_margin_top(2)
        pack(privacy, label("Sem botão de entrada. O app não identifica o servidor nem as pessoas da call.",
                            "minor", True), True)

        tools = pack(root, box(False, 10))
        self.help = pack(tools, Gtk.Expander(label="Como funciona"), True)
        self.help.set_valign(Gtk.Align.CENTER)
        quit_button = Gtk.Button(label="Sair")
        tools.pack_end(quit_button, False, True, 0)
        quit_button.set_tooltip_text("Retirar o aviso e fechar o aplicativo")
        quit_button.connect("clicked", lambda *_: owner.quit())

        self.help_box = pack(root, box(True, 11))
        self.help_box.set_no_show_all(True)
        for txt in [
            "O tempo começa quando o app detecta o áudio de voz. O teste de microfone também pode ativar o aviso.",
            "Para escolher quais calls aparecem, desative a exibição automática e use “Mostrar esta call”.",
            "Fechar a janela mantém o app na bandeja. A pausa dura até você retomar o aviso.",
        ]:
            pack(self.help_box, label(txt, "small", True))
        remove = pack(self.help_box, Gtk.Button(label="Desinstalar Em call"))
        remove.get_style_context().add_class("danger")
        remove.connect("clicked", lambda *_: owner.uninstall())
        for child in self.help_box.get_children():
            child.show_all()
        self.help.connect("notify::expanded", self.expand)
        self.render(owner.engine.view)

    def expand(self, widget, _):
        self.help_box.set_visible(widget.get_expanded())

    def option(self, parent, text, active, prop):
        line = pack(parent, box(False, 20))
        title = pack(line, label(text, "title"), True)
        slider = pack(line, Gtk.Switch())
        slider.set_valign(Gtk.Align.CENTER)
        slider.set_active(active)
        slider.get_accessible().set_name(text)
        title.set_mnemonic_widget(slider)
        slider.connect("notify::active", lambda obj, _: self.owner.option_changed(prop, obj))
        return slider

    def render(self, view):
        name = icon_name(view)
        style = self.card.get_style_context()
        if self.last_icon != name:
            self.last_icon = name
            self.icon.set_from_pixbuf(pixbuf(name, 58))
            style.remove_class("active")
            style.remove_class("off")
            if view.mode == "accepted":
                style.add_class("active")
            elif view.mode == "paused":
                style.add_class("off")
        self.heading.set_text(view.title)
        self.current.set_label("Mostrar esta call" if view.mode == "hidden" else "Ocultar esta call")
        self.current.set_visible(bool(view.since))
        self.toggle.set_label("Pausar aviso" if self.owner.options.enabled else "Retomar aviso")
        elapsed = view.mode == "accepted" and self.owner.options.timer
        substyle = self.subtitle.get_style_context()
        substyle.remove_class("elapsed" if not elapsed else "minor")
        substyle.add_class("elapsed" if elapsed else "minor")
        subtitle = {
            "paused": "O aviso está desligado.",
            "hidden": "Você decide se quer mostrar esta call.",
            "loading": "Verificando o sistema de som…",
            "unavailable": "Tentando conectar ao som do sistema.",
            "idle": "O aviso aparece ao entrar em call." if self.owner.options.automatic else "Você escolhe quando mostrar a call.",
            "checking": "Verificando o uso de voz…",
            "ambiguous": "Aguardando um único Discord ativo.",
            "sending": "Aguardando o Discord…",
            "accepted": view.duration() if elapsed else "Aviso aceito pelo Discord",
            "retry": "O Discord ainda não aceitou o aviso.",
        }[view.mode]
        self.subtitle.set_text(subtitle)


class Indicator:
    def __init__(self, owner):
        self.owner = owner
        self.tray = Tray.Indicator.new_with_path(
            "em-call", "em-call", Tray.IndicatorCategory.APPLICATION_STATUS, str(desktop.ICONS))
        self.tray.set_title(desktop.TITLE)
        self.menu = menu = Gtk.Menu()
        self.status = Gtk.MenuItem(label="Em call")
        self.status.set_sensitive(False)
        menu.append(self.status)
        menu.append(Gtk.SeparatorMenuItem())
        for txt, callback in [("Abrir Em call", owner.show_panel), ("Personalizar atividade", owner.customize),
                              ("Ocultar esta call", owner.toggle_current), ("Pausar aviso", owner.toggle),
                              ("Sair", owner.quit)]:
            item = Gtk.MenuItem(label=txt)
            if txt == "Pausar aviso":
                self.toggle = item
            if txt == "Ocultar esta call":
                self.current = item
            item.connect("activate", lambda _, fn=callback: fn())
            menu.append(item)
        menu.show_all()
        self.tray.set_menu(menu)
        self.tray.set_status(Tray.IndicatorStatus.ACTIVE)
        self.render(owner.engine.view)

    def render(self, view):
        self.tray.set_icon_full(icon_name(view), "Em call · " + view.title)
        self.status.set_label(view.title)
        self.current.set_label("Mostrar esta call" if view.mode == "hidden" else "Ocultar esta call")
        self.current.set_visible(bool(view.since))
        self.toggle.set_label("Pausar aviso" if self.owner.options.enabled else "Retomar aviso")

    def stop(self):
        self.tray.set_status(Tray.IndicatorStatus.PASSIVE)
