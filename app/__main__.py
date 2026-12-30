#!/usr/bin/python3
"""Em call • presença de voz para o Discord de desktop no Linux."""
from __future__ import annotations

import json
import signal
import sys
import time
import desktop

if __name__ == "__main__" and sys.argv[1:] in (["--install"], ["--install", "--autostart"]):
    desktop.install()
    if "--autostart" in sys.argv:
        desktop.configure_startup(True)
    print("Em call instalado no menu de aplicativos.")
    sys.exit(0)

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk","3.0")
from gi.repository import Gtk, Gio, GLib, GLibUnix, Gdk
from engine import Engine
from panel import Panel, Indicator, load_css, pixbuf
from editor import Editor, EXTRA


class Application(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=desktop.APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.engine = self.tray = self.panel = self.window = None
        self.last_draw = -1
        self.ignore_toggle = False
        self.editor = self.edit_window = None

    def start_monitor(self):
        if self.engine:
            return
        self.hold()
        self.options = desktop.Options.read()
        self.engine = Engine(self.options)
        load_css(EXTRA)
        self.tray = Indicator(self)
        self.update()
        GLib.timeout_add(400, self.update)
        for sig in (signal.SIGTERM, signal.SIGINT):
            GLibUnix.signal_add(GLib.PRIORITY_HIGH, sig, lambda *_: self.quit())

    def do_command_line(self, command):
        args = command.get_arguments()[1:]
        if args == ["--status"]:
            if self.engine:
                state = self.engine.view
                summary = dict(versao="2.1.1", editor_aberto=bool(self.edit_window and self.edit_window.get_visible()),
                               estado=state.title, modo=state.mode, timer=self.options.timer,
                               ativado=self.options.enabled, inicio_automatico=desktop.autostart(),
                               confirmado=state.verified, duracao=state.duration() if state.since else None,
                               erro=state.error)
            else:
                summary = {"modo":"fechado"}
            command.print_literal(json.dumps(summary, ensure_ascii=False) + "\n")
            return 0
        if args in (["--quit"], ["--uninstall"]):
            if self.engine:
                self.engine.close()
            if args == ["--uninstall"]:
                desktop.remove()
            self.quit()
            return 0
        if args not in ([], ["--background"], ["--personalizar"], ["--pause"], ["--resume"]):
            command.printerr_literal("Use --install [--autostart], --background, --personalizar, --status, "
                                     "--pause, --resume, --quit ou --uninstall.\n")
            return 2
        if not self.engine and not desktop.BUNDLE.exists():
            desktop.install()
        if args == ["--pause"] and not self.engine:
            prefs = desktop.Options.read()
            prefs.enabled = False
            prefs.save()
            return 0
        self.start_monitor()
        if args == []:
            self.show_panel()
        elif args == ["--personalizar"]:
            self.customize()
        elif args == ["--pause"] and self.options.enabled:
            self.toggle()
        elif args == ["--resume"] and not self.options.enabled:
            self.toggle()
        return 0

    def do_activate(self):
        self.start_monitor()
        self.show_panel()

    def show_panel(self):
        if self.edit_window:
            self.edit_window.present()
            return
        if not self.window:
            self.window = win = Gtk.ApplicationWindow(application=self)
            win.set_title(desktop.TITLE)
            win.set_name("frame")
            win.set_icon(pixbuf("em-call", 64))
            win.set_resizable(False)
            win.set_default_size(466, -1)
            bar = Gtk.HeaderBar(title=desktop.TITLE, show_close_button=True)
            bar.set_name("header")
            bar.set_decoration_layout(":close")
            win.set_titlebar(bar)
            self.panel = Panel(self)
            win.add(self.panel.root)
            win.connect("delete-event", lambda w, _: w.hide_on_delete())
            win.show_all()
        self.panel.render(self.engine.view)
        self.window.present()

    def customize(self):
        if self.edit_window:
            self.edit_window.present()
            return
        win = self.edit_window = Gtk.ApplicationWindow(application=self)
        win.set_title("Personalizar atividade")
        win.set_name("frame")
        win.set_icon(pixbuf("em-call", 64))
        win.set_default_size(486, -1)
        win.set_resizable(False)
        if self.window and self.window.get_visible():
            win.set_transient_for(self.window)
            win.set_modal(True)
        bar = Gtk.HeaderBar(title="Personalizar atividade", show_close_button=True)
        bar.set_name("header")
        bar.set_decoration_layout(":close")
        win.set_titlebar(bar)
        self.editor = Editor(self)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_propagate_natural_height(True)
        display = Gdk.Display.get_default()
        mon = display.get_primary_monitor() or display.get_monitor(0)
        height = min(650, max(330, mon.get_workarea().height - 132)) if mon else 640
        scroller.set_min_content_height(height)
        scroller.set_max_content_height(height)
        scroller.set_name("edit_scroll")
        scroller.add(self.editor.root)
        win.add(scroller)
        win.connect("delete-event", lambda *_: self.close_editor())
        win.show_all()
        win.present()

    def close_editor(self):
        if self.editor:
            self.editor.alive = False
            win = self.edit_window
            self.editor = self.edit_window = None
            win.destroy()
        return True

    def apply_card(self, card):
        from dataclasses import replace
        replace(self.options, card=card).save()
        self.options.card = card
        self.update()
        if self.panel:
            self.panel.render(self.engine.view)

    def toggle_current(self):
        self.engine.share_current(not self.engine.sharing)
        self.update()

    def update(self):
        before = self.engine.view
        after = self.engine.step()
        if before != after:
            self.tray.render(after)
        if self.editor:
            self.editor.tick()
        if self.window and self.window.get_visible():
            second = int(time.time())
            if before != after or second != self.last_draw:
                self.panel.render(after)
                self.last_draw = second
        return True

    def error(self, reason):
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True,
                 message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE,
                 text="Não consegui salvar essa alteração")
        dialog.format_secondary_text(str(reason))
        dialog.run()
        dialog.destroy()

    def toggle(self):
        self.options.enabled = not self.options.enabled
        self.update()
        try:
            self.options.save()
        except OSError as exc:
            self.error(exc)

    def option_changed(self, prop, widget):
        if self.ignore_toggle:
            return
        value = widget.get_active()
        try:
            if prop == "startup":
                desktop.configure_startup(value)
            else:
                setattr(self.options, prop, value)
                self.options.save()
                if prop == "automatic":
                    self.engine.share_current(value)
                self.update()
        except OSError as exc:
            self.ignore_toggle = True
            widget.set_active(not value)
            self.ignore_toggle = False
            if prop != "startup":
                setattr(self.options, prop, not value)
            self.error(exc)

    def uninstall(self):
        dlg = Gtk.MessageDialog(transient_for=self.window, modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text="Desinstalar Em call?")
        dlg.format_secondary_text("O aviso será removido do Discord. O aplicativo, seus atalhos e "
                                  "suas preferências locais serão apagados.")
        dlg.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        dlg.add_button("Desinstalar", Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.CANCEL)
        result = dlg.run()
        dlg.destroy()
        if result == Gtk.ResponseType.OK:
            self.engine.close()
            try:
                desktop.remove()
                self.quit()
            except OSError as exc:
                self.error(exc)

    def do_shutdown(self):
        if self.engine:
            self.engine.close()
        if self.tray:
            self.tray.stop()
        Gtk.Application.do_shutdown(self)


if __name__ == "__main__":
    GLib.set_application_name(desktop.TITLE)
    GLib.set_prgname("em-call")
    sys.exit(Application().run(sys.argv))
