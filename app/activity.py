"""Um único modelo para a prévia, as preferências e o envio ao Discord."""
from __future__ import annotations
from dataclasses import dataclass, fields
from datetime import datetime
from ipaddress import ip_address
import re
from urllib.parse import urlsplit

from customrp_core import (ActivityType, Presence, StatusDisplay, build_activity,
                           PresenceError, check)

TITLE = "🎧 Em uma chamada"
NAME = "Chamada de voz"
KINDS = {2: "Ouvindo", 0: "Jogando", 3: "Assistindo"}
IMAGES = {"1f3a7": "Fone", "1f399": "Microfone", "1f319": "Lua",
          "1f3ae": "Controle", "1f43e": "Patinhas", "1f49c": "Coração"}


def picture(code):
    return f"https://fonts.gstatic.com/s/e/notoemoji/latest/{code}/512.png" if code in IMAGES else ""


def image_url(value):
    if not value or value in IMAGES:
        return picture(value)
    error = "Use o link HTTPS direto de uma imagem pública."
    if len(value) > 256 or any(c.isspace() or ord(c) < 32 or c == chr(92) for c in value):
        raise ValueError(error)
    try:
        loc = urlsplit(value)
        host = (loc.hostname or "").rstrip(".").lower().encode("idna").decode()
        port = loc.port
    except (ValueError, UnicodeError):
        raise ValueError(error) from None
    if (not value.startswith("https://") or not host or "." not in host or
            not re.fullmatch(r"[a-z0-9.-]+", host) or ".." in host or not loc.path.strip("/") or
            loc.username is not None or port not in (None, 443) or loc.fragment or
            host.endswith((".local", ".lan", ".internal", ".localhost", ".home", ".onion")) or
            host in ("discord.gg","discord.com","discordapp.com","www.discord.com") or
            host.endswith(".discord.gg")):
        raise ValueError(error)
    try:
        address = ip_address(host)
    except ValueError:
        if not re.search("[a-z]", host.split(".")[-1]):
            raise ValueError(error) from None
    else:
        if not address.is_global:
            raise ValueError(error)
    return value


@dataclass(frozen=True)
class Card:
    name: str = NAME
    details: str = TITLE
    state: str = ""
    kind: int = 2
    show_details: bool = False
    image: str = ""
    tooltip: str = ""
    badge: str = ""

    @classmethod
    def decode(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Configuração de atividade inválida.")
        result = cls(**{f.name: data[f.name] for f in fields(cls) if f.name in data})
        result.form()
        return result

    def form(self):
        if type(self.kind) is not int or self.kind not in KINDS or type(self.show_details) is not bool:
            raise ValueError("Selecione um tipo de atividade.")
        for key, title in (("name","Nome"), ("details","Descrição"),
                           ("state","Complemento"), ("tooltip","Legenda")):
            val = getattr(self,key)
            if not isinstance(val,str) or (key == "name" and not val.strip()):
                raise ValueError("Preencha o nome da atividade.")
            if not val:
                continue
            if len(val.strip())<2:
                raise ValueError(f"{title} precisa de pelo menos dois caracteres.")
            if any(ord(c)<32 for c in val) or re.search(
                    r"(?:discord(?:app)?\.com/(?:invite|channels)/|discord\.gg/|discord://)", val, re.I):
                raise ValueError("Não inclua convites ou links de canal no texto.")
            if len(val.encode()) > 128:
                raise ValueError(f"{title} muito longo. Encurte o texto ou use menos emojis.")
        if not isinstance(self.image,str) or not isinstance(self.badge,str) or (
                self.badge and self.badge not in IMAGES):
            raise ValueError("Confira a imagem escolhida.")
        image = image_url(self.image)
        result = Presence(type=ActivityType(self.kind), name=self.name, details=self.details,
                          state=self.state, status_display=StatusDisplay.DETAILS
                          if self.show_details and self.details else StatusDisplay.NAME,
                          large_image=image, large_text=self.tooltip if image else "",
                          small_image=picture(self.badge) if image else "")
        try:
            check(result)
        except PresenceError:
            raise ValueError("O link é longo demais para o Discord. Tente um link direto mais curto.") from None
        return result


def payload(start: int, timer: bool, card=Card()) -> dict:
    form = card.form()
    when = datetime.fromtimestamp(start).astimezone()
    data = build_activity(form, connected_at=when, started_at=when, proxy_discord_cdn=False).payload
    allowed = ("name", "details", "state", "type", "status_display_type")
    result = {key: data[key] for key in allowed if key in data}
    if data.get("assets"):
        result["assets"] = {k:v for k,v in data["assets"].items()
                            if k in ("large_image","large_text","small_image")}
    if timer:
        result["timestamps"] = {"start": start * 1000}
    return result
