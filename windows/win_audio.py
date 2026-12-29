"""Metadados das sessões de captura do Windows. Não abre o microfone."""

from __future__ import annotations

import ctypes as C
import ntpath
import os
import threading
import time
import uuid
from contextlib import contextmanager
from ctypes import wintypes as W

from customrp_core.ipc import connect_path, ipc_paths

DWORD, PTR, HR = W.DWORD, C.c_void_p, C.c_long
PP, PD = C.POINTER(PTR), C.POINTER(DWORD)
ole = C.WinDLL("ole32")
kernel = C.WinDLL("kernel32", use_last_error=True)


def api(lib, name, restype, *params):
    fn = getattr(lib, name)
    fn.argtypes, fn.restype = params, restype
    return fn


def guid(text):
    return (C.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)


ENUM_CLSID = guid("BCDE0395-E52F-467C-8E3D-C4579291692E")
ENUM_IID = guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
MANAGER_IID = guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")
CONTROL2_IID = guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")
initialize = api(ole, "CoInitializeEx", HR, PTR, DWORD)
uninitialize = api(ole, "CoUninitialize", None)
create = api(ole, "CoCreateInstance", HR, PTR, PTR, DWORD, PTR, PP)
open_process = api(kernel, "OpenProcess", W.HANDLE, DWORD, W.BOOL, DWORD)
close = api(kernel, "CloseHandle", W.BOOL, W.HANDLE)
query_path = api(kernel, "QueryFullProcessImageNameW", W.BOOL, W.HANDLE, DWORD, W.LPWSTR, PD)
session = api(kernel, "ProcessIdToSessionId", W.BOOL, DWORD, PD)
pipe_pid = api(kernel, "GetNamedPipeServerProcessId", W.BOOL, W.HANDLE, PD)
CLIENTS = {"discord.exe", "discordcanary.exe", "discordptb.exe", "discorddevelopment.exe"}


def client_path(pid):
    # Limita o pareamento de voz e RPC à mesma sessão do Windows.
    own, target = DWORD(), DWORD()
    if not pid or not session(os.getpid(), C.byref(own)) or not session(pid, C.byref(target)):
        return None
    if own.value != target.value:
        return None
    h = open_process(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        buf, size = C.create_unicode_buffer(32768), DWORD(32768)
        if query_path(h, 0, buf, C.byref(size)):
            path = ntpath.normcase(buf.value)
            if ntpath.basename(path) in CLIENTS:
                return path
    finally:
        close(h)
    return None


def discord_pipe(pid):
    expected = client_path(pid)
    if not expected:
        raise ConnectionError("O cliente de voz já foi fechado.")
    for path in ipc_paths(-1):
        stream = None
        try:
            stream = connect_path(path)
            server = DWORD()
            if pipe_pid(stream.handle, C.byref(server)) and client_path(server.value) == expected:
                # O processo de áudio pode ser um filho do cliente Electron.
                return stream
        except OSError:
            pass
        if stream is not None:
            stream.close()
    raise ConnectionError("Nenhum IPC do mesmo Discord nesta sessão.")


def checked(value):
    if value < 0:
        raise OSError(f"Windows Audio HRESULT {value & 0xFFFFFFFF:08X}")


def call(obj, index, types, *args):
    # Índices definidos por mmdeviceapi.h e audiopolicy.h do Windows SDK.
    table = C.cast(obj, C.POINTER(C.POINTER(PTR))).contents
    method = C.WINFUNCTYPE(HR, PTR, *types)(table[index])
    return method(obj, *args)


@contextmanager
def apartment():
    checked(initialize(None, 0))  # COINIT_MULTITHREADED, thread dedicada
    try:
        yield
    finally:
        uninitialize()


@contextmanager
def interface(obj=None, index=0, types=(), *args):
    result = PTR()
    if obj is None:
        checked(create(ENUM_CLSID, None, 1, ENUM_IID, C.byref(result)))
    else:
        checked(call(obj, index, types + (PP,), *args, C.byref(result)))
    if not result.value:
        raise OSError("Interface de áudio indisponível")
    try:
        yield result
    finally:
        call(result, 2, ())  # IUnknown.Release


def number(obj, slot):
    value = DWORD()
    checked(call(obj, slot, (PD,), C.byref(value)))
    return value.value


def session_pids(device):
    found = set()
    # IMMDevice.Activate, IAudioSessionManager2.GetSessionEnumerator
    with (
        interface(device, 3, (PTR, DWORD, PTR), MANAGER_IID, 23, None) as manager,
        interface(manager, 5) as items,
    ):
        for i in range(number(items, 3)):
            try:
                with interface(items, 4, (C.c_int,), i) as control:
                    if number(control, 3) != 1:  # AudioSessionStateActive
                        continue
                    with interface(control, 0, (PTR,), CONTROL2_IID) as second:
                        found.add(number(second, 14))  # GetProcessId
            except OSError:
                continue  # A sessão desapareceu durante a consulta.
    return found


def capture_clients():
    pids = set()
    valid = 0
    with (
        interface() as enum,
        # eCapture, DEVICE_STATE_ACTIVE. Não enumera a reprodução de sons.
        interface(enum, 3, (C.c_int, DWORD), 1, 1) as devices,
    ):
        count = number(devices, 3)
        for index in range(count):
            try:
                with interface(devices, 4, (DWORD,), index) as dev:
                    pids.update(session_pids(dev))
                    valid += 1
            except OSError:
                continue
    if not valid:
        return None
    return frozenset(pid for pid in pids if client_path(pid))


class WindowsWatch(threading.Thread):
    def __init__(self, snapshot):
        super().__init__(name="Em-call-CoreAudio", daemon=True)
        self.snapshot = snapshot
        self.stop_requested = threading.Event()

    def run(self):
        stop = self.stop_requested
        while not stop.is_set():
            try:
                with apartment():
                    while not stop.is_set():
                        pids = capture_clients()
                        self.snapshot(pids, time.monotonic())
                        stop.wait(1.0)
            except (OSError, ValueError):
                self.snapshot(None, time.monotonic())
                stop.wait(2.5)
