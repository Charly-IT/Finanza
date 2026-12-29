"""Fond d'écran du thème Verre (facultatif) : une image de la galerie (web/fonds) ou une photo de l'utilisateur.

Sa photo reste dans le dossier des données de ce PC : jamais envoyée, jamais synchronisée. L'interface la réduit avant de l'enregistrer,
ce qui retire aussi la date et le lieu écrits dans le fichier d'origine."""
from __future__ import annotations

import base64
import re
import time
from pathlib import Path
from typing import Optional

from .db import Database

MAX_BYTES = 1_500_000
KINDS = {"webp": "image/webp", "jpg": "image/jpeg"}
GALERIE = Path(__file__).parent / "web" / "fonds"
DIM_MAX = 85                 # part de noir posée au plus sur une photo claire, en %


def _kind(raw: bytes) -> Optional[str]:
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    return "jpg" if raw[:3] == b"\xff\xd8\xff" else None


class Backdrop:
    def __init__(self, db: Database):
        self.db = db
        self.folder = None if db.path == ":memory:" else Path(db.path).parent

    def _file(self) -> Optional[Path]:
        f = self.db.kv_get("fond", None)
        p = self.folder / f"fond-{int(f['v'])}.{f['kind']}" if f and self.folder and f.get("kind") in KINDS and f.get("v") else None
        return p if p and p.is_file() else None

    def info(self) -> Optional[dict]:
        """Le fond choisi (g : une image de la galerie, « photo » ou « sans »), numéro de la photo gardée et part de noir à poser dessus ; rien si rien n'est choisi."""
        f, photo = self.db.kv_get("fond", None) or {}, bool(self._file())
        g = f.get("g") or "photo"
        if g not in ("photo", "sans") and not self._connu(g) or g == "photo" and not photo:
            g = "photo" if photo else "sans"
        return {"g": g, "v": f["v"] if photo else None, "d": f.get("d", 0) if photo else 0} if photo or g != "sans" else None

    @staticmethod
    def _connu(nom: str) -> bool:
        return bool(re.fullmatch(r"[a-z-]{1,30}", nom)) and (GALERIE / f"{nom}.webp").is_file()

    def choose(self, nom: str) -> Optional[dict]:
        """Change de fond sans toucher à la photo de l'utilisateur, qui reste dans la galerie."""
        if nom != "sans" and not (self._file() if nom == "photo" else self._connu(nom)):
            raise ValueError("Ce fond n'existe pas.")
        with self.db.lock:
            self.db.kv_set("fond", {**(self.db.kv_get("fond", None) or {}), "g": nom})
        return self.info()

    def get(self) -> tuple[bytes, str]:
        p = self._file()
        if not p:
            raise KeyError("fond")
        return p.read_bytes(), KINDS[p.suffix[1:]]

    def save(self, body: dict) -> Optional[dict]:
        if "choix" in body:
            return self.choose(str(body["choix"]))
        try:
            raw = base64.b64decode(str(body.get("data") or ""), validate=True)
        except ValueError:
            raw = b""
        kind = _kind(raw)
        if not kind:
            raise ValueError("Image illisible. Choisis une photo JPG, PNG ou WebP.")
        if len(raw) > MAX_BYTES:
            raise ValueError("Cette photo est trop lourde.")
        if not self.folder:
            raise ValueError("Aucun dossier où garder la photo.")
        dim, v = min(DIM_MAX, max(0, int(body.get("dim") or 0))), int(time.time() * 1000)
        (self.folder / f"fond-{v}.{kind}").write_bytes(raw)      # le fichier d'abord : une coupure laisse l'ancienne photo en place
        with self.db.lock:
            self.db.kv_set("fond", {"v": v, "d": dim, "kind": kind, "g": "photo"})
        self._clean()
        return self.info()

    def delete(self) -> None:
        """Retire la photo ; une image de la galerie reste choisie."""
        with self.db.lock:
            g = (self.db.kv_get("fond", None) or {}).get("g") or "photo"
            self.db.kv_set("fond", {"g": g} if g not in ("photo", "sans") else None)
        self._clean()

    def _clean(self) -> None:
        keep = self._file()
        for p in self.folder.glob("fond-*.*") if self.folder else ():
            if p != keep and p.suffix[1:] in KINDS and p.stem[5:].isdigit():
                try:
                    p.unlink()
                except OSError:                               # encore lue par un autre appareil : la prochaine fois
                    pass
