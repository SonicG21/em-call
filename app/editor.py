"""Editor de atividade com prévia local e aplicação explícita."""
from __future__ import annotations
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Pango
from activity import Card, IMAGES, KINDS, NAME, TITLE
import photos
from panel import box, pack, label, pixbuf

EXTRA = b"""
#edit_scroll, #edit_scroll viewport {background: #17181f; color:#efedf9; border:0;}
#surface entry { min-height: 34px; padding: 2px 11px; border: 1px solid #434454;
                 background: #20212c; color: #f2f2fe; box-shadow: none; border-radius: 10px; }
#surface entry:focus { border-color: #b8adff; }
#surface entry selection { background: #7160bd; color: #ffffff; }
#surface entry placeholder {color:#9b9cb0;}
#surface button.compact { padding: 6px 12px; }
#surface button.outline { background: #302b45; box-shadow: inset 0 0 0 1px #5c527c; }
#surface button.outline label { color: #d9ceff; font-weight:600; }
#surface button.outline:hover { background: #433762; }
#surface button.mini { padding: 3px 6px; min-height: 36px; min-width: 36px; border-radius: 11px;}
#surface button.mini:checked { background: #46385e; box-shadow: inset 0 0 0 2px #c2afff; }
#surface label.eyebrow { color:#b3adc9; font-size: 12px; font-weight: 700; letter-spacing: 1.2px; }
#surface label.previewname { color: #fbfaff; font-size: 18px; font-weight: 700; }
#surface label.error { color: #ffb3ac; font-size: 13px; }
#surface .preview { background-image: linear-gradient(120deg, #2c2942, #222334);
                  border-radius: 16px; border: 1px solid #45405c; }
#surface .preview label.description { font-size: 14px; color: #d2d0e5; }
#surface button.tab { background: #22232f; padding: 8px 10px; }
#surface button.tab:checked { background: #3c345b; }
#surface button.tab:checked label { color: #dfd9ff; font-weight: 700; }
#surface button.linkish {background: transparent; padding-left: 1px; padding-right: 1px;}
#surface button.linkish:hover label {color: #eeeaff;}
#surface button.linkish label { color: #b9b3d1; font-size: 14px; }
#surface button:disabled label { color:#888799; }
#surface combobox button { background:#272936; padding: 9px 12px; }
#surface combobox cellview, #surface combobox arrow { color: #f0edff; }
#surface .more { background: #232530; border-radius: 10px; padding: 12px; }
"""


def line(text, style):
    w = label(text, style)
    w.set_ellipsize(Pango.EllipsizeMode.END)
    w.set_max_width_chars(28)
    return w


def button(text, callback, style=""):
    b = Gtk.Button(label=text)
    if style:
        b.get_style_context().add_class(style)
    b.connect("clicked", lambda *_: callback())
    return b


class Editor:
    def __init__(self, owner):
        self.owner = owner
        self.setting = True
        self.alive = True
        self.remote_url = ""
        self.remote = None
        self.photo_code = ""
        self.request = 0
        self.root = root = box(True, 13)
        root.set_name("surface")
        root.set_margin_start(22)
        root.set_margin_end(22)
        root.set_margin_top(14)
        root.set_margin_bottom(18)
        top = pack(root, box(False, 6))
        pack(top, label("PRÉVIA DA ATIVIDADE", "eyebrow"), True)
        pack(top, button("Restaurar padrão", lambda: self.fill(Card()), "linkish"))
        card = pack(root, box(False, 16))
        card.set_size_request(420, 127)
        card.get_style_context().add_class("preview")
        photo = pack(card, Gtk.Overlay())
        photo.set_margin_start(17)
        photo.set_valign(Gtk.Align.CENTER)
        self.photo = Gtk.Image()
        self.photo.set_size_request(76, 76)
        photo.add(self.photo)
        self.emblem = Gtk.Image()
        self.emblem.set_halign(Gtk.Align.END)
        self.emblem.set_valign(Gtk.Align.END)
        photo.add_overlay(self.emblem)
        lines = pack(card, box(True, 2), True)
        lines.set_valign(Gtk.Align.CENTER)
        lines.set_margin_end(14)
        self.top_line = pack(lines, line("", "small"))
        self.main_line = pack(lines, line("", "previewname"))
        self.more_line = pack(lines, line("", "description"))
        self.clock = pack(lines, line("", "elapsed"))
        self.more_line.set_no_show_all(True)
        self.clock.set_no_show_all(True)
        self.clock.set_visible(owner.options.timer)
        tabs = pack(root, box(False, 5))
        tabs.set_homogeneous(True)
        self.pages = pack(root, Gtk.Stack())
        self.pages.set_homogeneous(True)
        self.tabs = []
        self.sections = []
        for i, title in enumerate(("Texto", "Foto", "Exibição")):
            page = box(True, 11)
            page.set_margin_top(3)
            self.pages.add_named(page,str(i))
            self.sections.append(page)
            btn = pack(tabs, Gtk.ToggleButton(label=title),True)
            btn.get_style_context().add_class("tab")
            btn.connect("clicked", lambda _, n=i: self.tab(n))
            self.tabs.append(btn)
        self.text_ui(self.sections[0])
        self.image_ui(self.sections[1])
        self.style_ui(self.sections[2])
        pack(root, Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
        self.feedback = pack(root, label("", "small", True))
        actions = pack(root, box(False, 10))
        pack(actions, button("Cancelar", self.cancel))
        self.save_button = pack(actions, button("Salvar atividade", self.save, "cta"), True)
        self.switching = False
        self.tab(0)
        self.fill(owner.options.card)
        self.tick()

    def tab(self, n):
        if self.switching:
            return
        self.switching = True
        self.pages.set_visible_child_name(str(n))
        for i,item in enumerate(self.tabs):
            item.set_active(i == n)
        self.switching = False
        if not self.setting:
            self.refresh()

    def entry(self, row, title, hint="", limit=128):
        group = pack(row, box(True, 5))
        pack(group, label(title, "title"))
        item = pack(group, Gtk.Entry())
        item.set_placeholder_text(hint)
        item.set_max_length(limit)
        item.get_accessible().set_name(title)
        item.connect("changed", self.refresh)
        return item

    def combo(self, row, title, items):
        group = pack(row, box(True, 5))
        pack(group, label(title, "title"))
        control = pack(group, Gtk.ComboBoxText())
        for k,v in items.items():
            control.append(str(k),v)
        control.set_active(0)
        control.get_accessible().set_name(title)
        control.connect("changed",self.refresh)
        return control

    def text_ui(self, area):
        self.name = self.entry(area,"Nome da atividade", NAME)
        self.details = self.entry(area, "Descrição", "Opcional")
        self.state = self.entry(area, "Complemento", "Ex. Volto daqui a pouco")
        pack(area, label("O mesmo texto aparece em todas as chamadas que você decidir mostrar.",
                         "small", True))

    def image_ui(self, area):
        pack(area, label("Foto da atividade","title"))
        choices = pack(area, box(False, 6))
        choices.set_homogeneous(True)
        self.images = {}
        for code, caption in {"":"Padrão do Discord", **IMAGES}.items():
            b = pack(choices, Gtk.ToggleButton(), True)
            self.images[code] = b
            b.get_style_context().add_class("mini")
            b.set_tooltip_text(caption)
            b.get_accessible().set_name(caption)
            icon = (Gtk.Image.new_from_pixbuf(photos.builtin(code,30)) if code else
                    Gtk.Image.new_from_icon_name("edit-clear-symbolic", Gtk.IconSize.BUTTON))
            b.set_image(icon)
            b.set_always_show_image(True)
            b.connect("clicked", lambda _, c=code: self.pick(c))
        hint = pack(area, box(True, 5))
        pack(hint, label("Ou use uma foto sua","title"))
        line_box = pack(hint, box(False, 6))
        self.link = pack(line_box,Gtk.Entry(),True)
        self.link.set_placeholder_text("https://site.com/foto.png")
        self.link.set_max_length(2048)
        self.link.get_accessible().set_name("Link HTTPS da imagem")
        self.link.connect("changed", self.link_changed)
        self.preview_button = pack(line_box, button("Ver foto", self.fetch, "compact"))
        self.preview_button.set_tooltip_text("Carrega a imagem do endereço informado neste computador")
        pair = pack(area, box(False, 10))
        pair.set_homogeneous(True)
        self.tooltip = self.entry(pair,"Legenda da foto","Opcional")
        self.badge = self.combo(pair,"Ícone pequeno",{"none":"Nenhum", **IMAGES})
        pack(area, label("Use um link público e direto. O Discord receberá esse endereço quando a atividade aparecer.", "small", True))

    def style_ui(self, area):
        self.kind = self.combo(area,"Tipo de atividade", KINDS)
        self.status = self.combo(area,"Texto na lista de amigos",
                                 {"name":"Nome da atividade", "details":"Descrição"})
        pack(area, label("O Discord pode mudar a ordem das linhas de acordo com o tipo de atividade e o dispositivo.", "small", True))
        pack(area, label("A prévia usa um tempo de exemplo quando você está fora de call.", "small",True))

    def fill(self, card):
        self.setting = True
        self.name.set_text(card.name)
        self.details.set_text(card.details)
        self.state.set_text(card.state)
        self.kind.set_active_id(str(card.kind))
        self.status.set_active_id("details" if card.show_details else "name")
        self.photo_code = card.image if card.image in IMAGES else ""
        self.link.set_text("" if self.photo_code else card.image)
        self.tooltip.set_text(card.tooltip)
        self.badge.set_active_id(card.badge or "none")
        self.setting = False
        self.refresh()

    def pick(self, code):
        if not self.setting:
            self.setting = True
            self.photo_code = code
            self.link.set_text("")
            self.setting = False
            self.refresh()

    def link_changed(self, _):
        if not self.setting:
            self.photo_code = ""
            self.refresh()

    def gather(self):
        chosen = self.link.get_text().strip() or self.photo_code
        badge = self.badge.get_active_id()
        return Card(self.name.get_text().strip(), self.details.get_text().strip(),
                    self.state.get_text().strip(), int(self.kind.get_active_id() or 2),
                    self.status.get_active_id()=="details",chosen,
                    self.tooltip.get_text().strip() if chosen else "",
                    badge if badge in IMAGES and chosen else "")

    def show_feedback(self, text, error=False):
        self.feedback.set_text(text)
        css = self.feedback.get_style_context()
        css.remove_class("error" if not error else "small")
        css.add_class("error" if error else "small")

    def refresh(self, *_):
        if self.setting:
            return
        self.setting = True
        card = self.gather()
        self.tooltip.set_sensitive(bool(card.image))
        self.badge.set_sensitive(bool(card.image))
        for code, b in self.images.items():
            b.set_active(card.image==code)
        if card.image in IMAGES:
            self.photo.set_from_pixbuf(photos.builtin(card.image,68))
        elif not card.image:
            self.photo.set_from_pixbuf(pixbuf("em-call",64))
            self.photo.set_tooltip_text("Ilustração local. Sem foto personalizada, vale o ícone padrão do Discord.")
        elif card.image == self.remote_url and self.remote:
            self.photo.set_from_pixbuf(self.remote)
        else:
            self.photo.set_from_icon_name("image-x-generic-symbolic",Gtk.IconSize.DIALOG)
        if card.image:
            self.photo.set_tooltip_text(card.tooltip or None)
        if card.badge:
            self.emblem.set_from_pixbuf(photos.builtin(card.badge,27))
        else:
            self.emblem.clear()
        first = card.name if card.kind == 0 or not card.details else card.details
        if card.kind == 0:
            top, sub = KINDS[card.kind], "  ·  ".join(v for v in (card.details,card.state) if v)
        else:
            top, sub = KINDS[card.kind]+"  "+card.name, card.state
        self.top_line.set_text(top)
        self.main_line.set_text(first or "Nome da atividade")
        self.more_line.set_text(sub)
        self.more_line.set_visible(bool(sub))
        self.setting = False
        try:
            card.form()
            valid = True
            if self.tabs[2].get_active() and card.show_details and not card.details:
                self.show_feedback("Com a descrição vazia, a lista mostra o nome da atividade.")
            else:
                self.show_feedback("As mudanças só aparecem no Discord depois de salvar.")
        except ValueError as err:
            valid = False
            self.show_feedback(str(err),True)
        self.save_button.set_sensitive(valid)
        self.preview_button.set_sensitive(valid and bool(self.link.get_text().strip()))

    def fetch(self):
        url = self.link.get_text().strip()
        self.request += 1
        my_request = self.request
        self.preview_button.set_sensitive(False)
        self.show_feedback("Carregando a foto…")
        def deliver(key, image):
            if not self.alive or self.request != my_request or self.link.get_text().strip()!=key:
                return False
            self.remote_url, self.remote = key, image
            self.refresh()
            if not image:
                self.show_feedback("Prévia indisponível. Confira o link direto e use PNG, JPG, GIF ou WebP de até 5 MB.",True)
            return False
        photos.read_on_demand(url, deliver)

    def tick(self):
        v = self.owner.engine.view
        self.clock.set_text(v.duration() if v.since else "00:12:34")
        self.clock.set_visible(self.owner.options.timer)

    def cancel(self):
        self.alive = False
        self.owner.close_editor()

    def save(self):
        card = self.gather()
        try:
            card.form()
            self.owner.apply_card(card)
        except (OSError, ValueError) as err:
            self.show_feedback(str(err),True)
            return
        self.cancel()
