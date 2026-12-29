"""Ícone de notificação e atalho de inicialização opcional do usuário."""

from __future__ import annotations

import ctypes as C
import sys
from ctypes import wintypes as W
from pathlib import Path

from win_audio import (
    PTR,
    api,
    call,
    checked,
    create,
    guid,
    initialize,
    interface,
    kernel,
    uninitialize,
)

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
ART = ROOT / "assets"
PHOTOS = (ROOT if getattr(sys, "frozen", False) else ROOT.parent / "app") / "images"
USER = C.WinDLL("user32", use_last_error=True)
SHELL = C.WinDLL("shell32", use_last_error=True)
LRESULT = C.c_ssize_t
WP = C.c_size_t
LP = C.c_ssize_t
PROC = C.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, WP, LP)
CLASS = "EmCall.SonicG21.NotificationArea"
EVENT, SHOW = 0x8001, 0x8002


class WndClass(C.Structure):
    _fields_ = [
        ("style", W.UINT),
        ("proc", PROC),
        ("extra", C.c_int),
        ("window_extra", C.c_int),
        ("instance", W.HINSTANCE),
        ("icon", W.HICON),
        ("cursor", W.HANDLE),
        ("brush", W.HBRUSH),
        ("menu", W.LPCWSTR),
        ("name", W.LPCWSTR),
    ]


class IconData(C.Structure):
    _fields_ = [
        ("size", W.DWORD),
        ("hwnd", W.HWND),
        ("id", W.UINT),
        ("flags", W.UINT),
        ("callback", W.UINT),
        ("icon", W.HICON),
        ("tip", W.WCHAR * 128),
        ("state", W.DWORD),
        ("mask", W.DWORD),
        ("info", W.WCHAR * 256),
        ("timeout", W.UINT),
        ("title", W.WCHAR * 64),
        ("info_flags", W.DWORD),
        ("guid", C.c_ubyte * 16),
        ("balloon", W.HICON),
    ]


find = api(USER, "FindWindowW", W.HWND, W.LPCWSTR, W.LPCWSTR)
post = api(USER, "PostMessageW", W.BOOL, W.HWND, W.UINT, WP, LP)
default = api(USER, "DefWindowProcW", LRESULT, W.HWND, W.UINT, WP, LP)
register = api(USER, "RegisterClassW", W.ATOM, C.POINTER(WndClass))
unregister = api(USER, "UnregisterClassW", W.BOOL, W.LPCWSTR, W.HINSTANCE)
new_window = api(
    USER,
    "CreateWindowExW",
    W.HWND,
    W.DWORD,
    W.LPCWSTR,
    W.LPCWSTR,
    W.DWORD,
    C.c_int,
    C.c_int,
    C.c_int,
    C.c_int,
    W.HWND,
    W.HMENU,
    W.HINSTANCE,
    PTR,
)
destroy = api(USER, "DestroyWindow", W.BOOL, W.HWND)
notify = api(SHELL, "Shell_NotifyIconW", W.BOOL, W.DWORD, C.POINTER(IconData))
load_icon = api(
    USER, "LoadImageW", W.HANDLE, W.HINSTANCE, W.LPCWSTR, W.UINT, C.c_int, C.c_int, W.UINT
)
drop_icon = api(USER, "DestroyIcon", W.BOOL, W.HICON)
create_menu = api(USER, "CreatePopupMenu", W.HMENU)
append = api(USER, "AppendMenuW", W.BOOL, W.HMENU, W.UINT, WP, W.LPCWSTR)
destroy_menu = api(USER, "DestroyMenu", W.BOOL, W.HMENU)
foreground = api(USER, "SetForegroundWindow", W.BOOL, W.HWND)
position = api(USER, "GetCursorPos", W.BOOL, C.POINTER(W.POINT))
popup = api(USER, "TrackPopupMenu", W.UINT, W.HMENU, W.UINT, C.c_int, C.c_int, C.c_int, W.HWND, PTR)


def activate_existing():
    hwnd = find(CLASS, None)
    if hwnd:
        return bool(post(hwnd, SHOW, 0, 0))
    return False


class Tray:
    def __init__(self, events):
        self.events = events
        self.menu = [(1, "Abrir Em call"), (5, "Sair")]
        self.data = IconData()
        self.data.size = C.sizeof(IconData)
        self.data.id, self.data.flags, self.data.callback = 1, 7, EVENT
        self.restart = api(USER, "RegisterWindowMessageW", W.UINT, W.LPCWSTR)("TaskbarCreated")
        self.instance = api(kernel, "GetModuleHandleW", W.HINSTANCE, W.LPCWSTR)(None)
        self.proc = PROC(self.handle)
        wc = WndClass()
        wc.proc, wc.name, wc.instance = self.proc, CLASS, self.instance
        if not register(C.byref(wc)):
            raise C.WinError(C.get_last_error())
        hwnd = new_window(0, CLASS, "Em call", 0, 0, 0, 0, 0, None, None, self.instance, None)
        if not hwnd:
            unregister(CLASS, self.instance)
            raise C.WinError(C.get_last_error())
        self.data.hwnd = hwnd
        self.icons = {
            key: load_icon(None, str(ART / (key + ".ico")), 1, 24, 24, 0x10)
            for key in ("em-call", "em-call-ativo", "em-call-pausado")
        }
        self.present = False
        self.update("Em call", "em-call")

    def update(self, text, icon):
        self.data.tip, self.data.icon = text[:125], self.icons[icon]
        self.present = bool(notify(1 if self.present else 0, C.byref(self.data)))
        if not self.present:
            self.present = bool(notify(0, C.byref(self.data)))

    def handle(self, hwnd, msg, wp, lp):
        if msg == self.restart and self.data.hwnd:
            self.present = bool(notify(0, C.byref(self.data)))
            return 0
        if msg == SHOW or (msg == EVENT and lp == 0x0202):
            self.events.put(1)
            return 0
        if msg == EVENT and lp == 0x0205:
            menu = create_menu()
            try:
                for key, label in self.menu:
                    append(menu, 0 if key else 0x0800, key, label)
                point = W.POINT()
                position(C.byref(point))
                foreground(hwnd)
                action = popup(menu, 0x102, point.x, point.y, 0, hwnd, None)
                post(hwnd, 0, 0, 0)
                if action:
                    self.events.put(action)
            finally:
                destroy_menu(menu)
            return 0
        if msg == 0x0016 and wp:
            self.events.put(5)
        return default(hwnd, msg, wp, lp)

    def close(self):
        notify(2, C.byref(self.data))
        destroy(self.data.hwnd)
        unregister(CLASS, self.instance)
        for icon in self.icons.values():
            if icon:
                drop_icon(icon)


def startup_path():
    folder = C.create_unicode_buffer(32768)
    get_folder = api(
        SHELL, "SHGetFolderPathW", C.c_long, W.HWND, C.c_int, W.HANDLE, W.DWORD, W.LPWSTR
    )
    checked(get_folder(None, 7, None, 0, folder))  # CSIDL_STARTUP do usuário
    return Path(folder.value) / "Em call - SonicG21.lnk"


def change_startup(enabled):
    """Chamado somente ao clicar em Iniciar com o Windows."""
    path = startup_path()
    if not enabled:
        path.unlink(missing_ok=True)
        return
    if not getattr(sys, "frozen", False):
        raise OSError("A inicialização automática está disponível no programa .exe.")
    checked(initialize(None, 2))
    try:
        obj = PTR()
        cls = guid("00021401-0000-0000-C000-000000000046")
        iid = guid("000214F9-0000-0000-C000-000000000046")
        persist = guid("0000010B-0000-0000-C000-000000000046")
        checked(create(cls, None, 1, iid, C.byref(obj)))
        try:
            checked(call(obj, 20, (W.LPCWSTR,), sys.executable))
            checked(call(obj, 11, (W.LPCWSTR,), "--background"))
            checked(call(obj, 7, (W.LPCWSTR,), "Em call • Atividade de voz do Discord"))
            with interface(obj, 0, (PTR,), persist) as file:
                checked(call(file, 6, (W.LPCWSTR, W.BOOL), str(path), True))
        finally:
            call(obj, 2, ())
    finally:
        uninitialize()
