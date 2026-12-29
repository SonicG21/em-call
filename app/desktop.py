"""Integração local com o menu de apps, a bandeja e a inicialização do KDE."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile
from activity import Card

APP_ID = "local.emcall.Painel"
TITLE = "Em call"
DATA = Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local/share")
CONFIG = Path(os.getenv("XDG_CONFIG_HOME") or Path.home()/".config")
APPDIR = DATA / "em-call"
BUNDLE = APPDIR / "Em-call.pyz"
PREFS = ((Path(os.environ["LOCALAPPDATA"]) / "EmCall") if sys.platform == "win32"
         else CONFIG / "em-call") / "opcoes.json"
MENU = DATA / "applications" / f"{APP_ID}.desktop"
AUTO = CONFIG / "autostart" / MENU.name
ICONS = APPDIR / "icons"
PRIMARY = ICONS / "em-call.svg"
MARKER = "X-EmCall-Local=true"
PALETTE = {"em-call": "#B3A6FF", "em-call-ativo": "#70EDBE", "em-call-pausado": "#9BA0B4"}


def icon(fill: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
<rect x="1.5" y="1.5" width="61" height="61" rx="18" fill="#202131" stroke="{fill}" stroke-width="2"/>
<path d="M13 38v-6a19 19 0 0 1 38 0v6" stroke="{fill}" stroke-width="5" stroke-linecap="round" fill="none"/>
<g fill="{fill}"><rect x="10" y="31" width="11" height="18" rx="5"/><rect x="43" y="31" width="11" height="18" rx="5"/></g>
<path d="M26 37v5m6-11v17m6-13v9" stroke="{fill}" stroke-width="3.5" stroke-linecap="round"/>
</svg>"""


def write(path: Path, data: bytes, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.read_bytes() == data and path.stat().st_mode & 0o777 == mode:
        return
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".em-call-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            if hasattr(os, "fchmod"):
                os.fchmod(f.fileno(), mode)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


@dataclass
class Options:
    enabled: bool = True
    timer: bool = True
    automatic: bool = True
    card: Card = Card()

    @classmethod
    def read(cls):
        try:
            raw = json.loads(PREFS.read_text("utf-8"))
            if not isinstance(raw, dict):
                raise ValueError
            return cls(enabled=raw.get("enabled", True) is True, timer=raw.get("timer", True) is True,
                       automatic=raw.get("automatic", True) is True,
                       card=Card.decode(raw.get("card", {})))
        except FileNotFoundError:
            return cls()
        except (OSError, ValueError):
            return cls(enabled=False, timer=False)

    def save(self):
        self.card.form()
        write(PREFS, (json.dumps(asdict(self), ensure_ascii=False) + "\n").encode())


def desktop_file(auto=False) -> bytes:
    # Caminhos absolutos e Exec sem shell. Ícone específico da instalação local.
    suffix = " --background" if auto else ""
    path = str(BUNDLE).replace("%", "%%")
    for char in ('\\', '"', '`', '$'):
        path = path.replace(char, '\\' + char)
    path = path.replace('\\', '\\\\')
    return f"""[Desktop Entry]
Type=Application
Version=1.0
Name=Em call
GenericName=Status de voz no Discord
Comment=Mostra no Discord quando você está em uma chamada
Exec=/usr/bin/python3 -I "{path}"{suffix}
Icon={PRIMARY}
Terminal=false
StartupNotify=false
Categories=Network;InstantMessaging;
Keywords=Discord;Voz;Chamada;Call;Status;
{MARKER}
""".encode()


def _owned(path: Path):
    return path.is_file() and MARKER in path.read_text("utf-8").splitlines()


def autostart():
    return _owned(AUTO) and AUTO.read_bytes() == desktop_file(True)


def configure_startup(enabled):
    if AUTO.exists() and not _owned(AUTO):
        raise FileExistsError("Atalho de inicialização de outro aplicativo")
    if enabled:
        if not BUNDLE.is_file():
            install()
        write(AUTO, desktop_file(True), 0o644)
    elif _owned(AUTO):
        AUTO.unlink()


def install():
    src = Path(sys.argv[0]).resolve()
    if not zipfile.is_zipfile(src):
        raise ValueError("Execute a versão Em-call.pyz para instalar.")
    if MENU.exists() and not _owned(MENU):
        raise FileExistsError("Já existe um atalho diferente com o mesmo nome.")
    if BUNDLE.exists() and not _owned(MENU) and BUNDLE.read_bytes() != src.read_bytes():
        raise FileExistsError("Já existe outro aplicativo nesta pasta.")
    write(BUNDLE, src.read_bytes(), 0o755)
    for key, color in PALETTE.items():
        write(ICONS / (key + ".svg"), icon(color).encode(), 0o644)
    write(MENU, desktop_file(), 0o644)


def remove():
    # Só exclui os arquivos conhecidos, nunca apaga uma pasta recursivamente.
    if not _owned(MENU):
        return False
    if _owned(AUTO):
        AUTO.unlink()
    for key in PALETTE:
        (ICONS / (key + ".svg")).unlink(missing_ok=True)
    for path in (MENU, BUNDLE, PREFS):
        path.unlink(missing_ok=True)
    for folder in (ICONS, APPDIR, PREFS.parent):
        try:
            folder.rmdir()
        except OSError:
            pass
    return True
