"""Bot crypto et pépites : ce que le compte ouvre, un morceau par droit.

Le bot et les pépites ne tournent pas ici : une installation les a (`SOURCES`), les autres reçoivent du serveur de comptes les morceaux
que leurs droits ouvrent, et rien d'autre. Lecture seule : aucun ordre, aucune donnée de la personne ne part.
Le bot d'alertes n'est pour personne d'autre que l'admin : sa vue passe d'un de ses appareils à l'autre dans le paquet chiffré de ses
données (donnees.py), que le serveur ne peut pas ouvrir, et ne se montre qu'à lui. Les pages propres à son installation (« pages », une liste
que l'interface dessine sans rien en connaître) suivent le même chemin. `sec_exclusif` garde les
derniers morceaux reçus et ce qui a déjà été annoncé ; il n'est ni exporté, ni synchronisé."""
from __future__ import annotations

import contextlib
import csv
import datetime as dt
import hashlib
import io
import json
import math
import threading
import time
from typing import Callable

from .compte import serveur
from .db import atomic
from .langue import tr

CLE = "sec_exclusif"
SOURCES: dict[str, Callable] = {}               # sur l'installation qui les a : {"bot": …, "pepites": …, "alertes": …, "pages": …}, chacune rend sa vue ou None
HEURE_S, SEMAINE = 3600, dt.timedelta(days=7)
ALERTES = "~bot_alertes"
ADMIN, PAUSE = {"alertes": ALERTES, "pages": "~pages"}, 170             # ce qui passe par les données du compte, pour l'admin seul ; secondes entre deux envois
DROITS = ("bot_", "pep_")


def _recents(ordres: list, vu: str) -> tuple[list, list]:
    """Les ordres des 7 derniers jours, et ceux d'avant."""
    limite = (dt.datetime.fromisoformat(vu) - SEMAINE).isoformat()
    return [o for o in ordres if o["t"] > limite], [o for o in ordres if o["t"] <= limite]


def coupe_bot(v: dict) -> dict:
    """La vue du bot, coupée en morceaux : aucun ne laisse voir ce qu'un autre droit ouvre."""
    tous = v.get("historique") or v["ordres"]
    jour, passes = _recents(tous, v["vu"])
    der = max((o["t"] for o in tous), default="")
    return {"bot_valeur": {k: v[k] for k in ("depuis", "vu", "capital", "valeur", "bitcoin", "chute", "courbe", "courbe_btc", "essai") if k in v},
            "bot_bilan": {"bilan": v["bilan"]},
            "bot_passe": {"passes": passes[:40]},
            "bot_jour": {"valeur": v["valeur"], "dollars": v["dollars"], "lignes": v["lignes"], "recents": jour},
            "bot_btc_eth": {"prevu": v["prevu"], "previsions": [p for p in v["previsions"] if p["nom"] in ("BTC", "ETH")]},
            "bot_30": {"prevu": v["prevu"], "previsions": v["previsions"]},
            "bot_eviter": {"eviter": v.get("eviter") or []},
            "bot_alerte": {"t": der, "ordres": [{"nom": o["nom"], "achat": o["somme"] > 0} for o in tous if o["t"] == der]},
            "bot_alerte_moi": {"cryptos": [{k: x[k] for k in ("nom", "jour", "hausse")} for x in v.get("eviter") or []]},
            "bot_export": {"courbe": v["courbe"], "ordres": tous}}


def coupe_pepites(v: dict) -> dict:
    return {"pep_bilan": {"bilan": v["bilan"]},
            "pep_passees": {"passees": v["passees"]},
            "pep_liste": {"moment": v["moment"], "etudiees": v["etudiees"], "listes": {h: [{k: x[k] for k in ("code", "nom", "metier")} for x in l] for h, l in v["listes"].items()}},
            "pep_raisons": {"raisons": {h: [x["raisons"] for x in l] for h, l in v["listes"].items()}},
            "pep_alerte": {"moment": v["moment"]}}


COUPES = {"bot": coupe_bot, "pepites": coupe_pepites}


def recolle(p: dict, debut: str) -> dict:
    """Les morceaux reçus, remis ensemble pour la page. Un morceau absent laisse sa clé absente : sa carte ne se montre pas."""
    out: dict = {}
    for k in ("btc_eth", "30", "valeur", "bilan", "passe", "jour", "eviter") if debut == "bot_" else ("bilan", "passees", "liste", "raisons"):
        out.update(p.get(debut + k) or {})                    # les prévisions des 30 passent après celles des deux
    if debut == "bot_" and ("recents" in out or "passes" in out):
        out["ordres"] = (out.pop("recents", []) + out.pop("passes", []))[:40]
    return out


def allege(v: dict) -> dict:
    """La vue du bot d'alertes, avec 120 points de courbe au plus par canal : elle part toutes les trois minutes."""
    c = v.get("courbe") or []
    pas = max(1, math.ceil(len(c) / 120))
    v = {**v, "courbe": c[:-1][::pas] + c[-1:]}
    if v.get("canaux"):
        v["canaux"] = {n: allege(x) for n, x in v["canaux"].items()}
    return v


class Exclusif:
    def __init__(self, db, compte, tell: Callable, miennes: Callable, prevenir: Callable):
        self.db, self.compte, self.tell, self.miennes, self.prevenir = db, compte, tell, miennes, prevenir      # miennes : codes des cryptos détenues
        self._lock = threading.Lock()
        self._part: tuple = (0.0, {})
        self.regarde: Callable = lambda: None                   # la vue d'un autre appareil est à l'écran

    def _st(self) -> dict:
        return self.db.kv_get(CLE, None) or {}

    @atomic
    def _up(self, neuf: bool = False, **k) -> None:
        self.db.kv_set(CLE, {**({} if neuf else self._st()), **k})

    # --- ce que la page montre ------------------------------------------------------------------------
    def morceaux(self) -> dict:
        if SOURCES:
            out: dict = {}
            for nom, lire in list(SOURCES.items()):
                if nom not in COUPES:                 # « alertes » et « pages » : à l'admin seulement, par ses données
                    continue
                try:
                    v = lire()
                    out.update(COUPES[nom](v) if v else {})
                except (OSError, ValueError, KeyError, TypeError):        # vue absente ou en cours d'écriture : le reste s'affiche
                    pass
            return out
        moi = (self.compte.compte() or {}).get("pseudo")
        st = self._st()
        return {k: x["d"] for k, x in (st.get("pieces") or {}).items()} if moi and st.get("pseudo") == moi else {}      # un autre compte s'est connecté ici

    def state(self) -> dict:
        p = self.morceaux()
        out = {n: v for n, d in (("bot", "bot_"), ("pepites", "pep_")) if (v := recolle(p, d))}
        if "bot" in out:
            out["bot"]["export"] = "bot_export" in p
        for nom in ADMIN:
            with contextlib.suppress(OSError, ValueError):        # vue absente ou en cours d'écriture
                if v := SOURCES[nom]() if nom in SOURCES else self._recue(nom):
                    out[nom] = v
        return out

    def _admin(self) -> bool:
        return bool((self.compte.compte() or {}).get("admin"))

    def _recue(self, nom: str) -> dict | list | None:
        """Une vue venue d'un autre appareil de l'admin."""
        t = (self.db.kv_get("sync_plus", None) or {}).get(ADMIN[nom])
        if not t or not self._admin():
            return None
        if nom == "alertes":                                      # elle bouge sans arrêt : les données se relisent plus souvent
            self.regarde()
        return json.loads(t)

    def partage(self) -> dict:
        """Ce que cet appareil donne aux autres du même compte. Rien sans la source, ni hors du compte de l'admin."""
        ici = [n for n in ADMIN if n in SOURCES]
        if not ici or not self._admin():
            return {}
        if time.time() - self._part[0] > PAUSE:
            part = dict(self._part[1])
            for nom in ici:
                with contextlib.suppress(OSError, ValueError):    # vue en cours d'écriture : la précédente reste
                    if v := SOURCES[nom]():
                        part[ADMIN[nom]] = json.dumps(allege(v) if nom == "alertes" else v, ensure_ascii=False, separators=(",", ":"))
            if part:
                self._part = (time.time(), part)
        return self._part[1]

    def alertes(self) -> bool:
        return any(k in self.morceaux() for k in ("bot_alerte", "bot_alerte_moi", "pep_alerte"))

    def historique(self, lang: str = "fr") -> str:
        """Tout le carnet du bot, à ouvrir dans un tableur."""
        d = self.morceaux().get("bot_export")
        if not d:
            raise ValueError("L'historique du bot n'est pas ouvert à ton compte.")
        f = io.StringIO()
        w = csv.writer(f, delimiter=";", lineterminator="\r\n")
        w.writerow([tr(x, lang) for x in ("Date", "Type", "Crypto", "Montant en dollars", "Prix en dollars")])
        nb = lambda x: f"{x:.10f}".rstrip("0").rstrip(".").replace(".", ",")  # noqa: E731
        L = [(t, "Valeur", "", nb(v), "") for t, v in d["courbe"]] + [(o["t"], "Achat" if o["somme"] > 0 else "Vente", o["nom"], nb(abs(o["somme"])), nb(o["prix"])) for o in d["ordres"]]
        w.writerows((t[:19].replace("T", " "), tr(genre, lang), *r) for t, genre, *r in sorted(L))
        return "\ufeff" + f.getvalue()

    # --- tâche de fond --------------------------------------------------------------------------------
    def tick(self) -> bool:
        """Dépose ou lit, puis prévient. Sans droit et sans source, rien ne part."""
        if not self._lock.acquire(blocking=False):
            return False
        try:
            fait = self._deposer() if SOURCES else self._lire()
            self._prevenir()
            return fait
        finally:
            self._lock.release()

    def _lire(self) -> bool:
        c, st = self.compte.compte() or {}, self._st()
        droits = sorted(d for d in c.get("droits") or [] if d.startswith(DROITS))
        if not droits:
            if st:
                self._up(neuf=True)
            return False
        if st.get("pseudo") != c["pseudo"]:
            self._up(neuf=True, pseudo=c["pseudo"])
            st = {}
        if st.get("droits") == droits and 0 <= time.time() - st.get("lu", 0) < HEURE_S:
            return False
        avant = st.get("pieces") or {}
        try:
            r = self.compte.appel("GET", "/v1/exclusif?a=" + ",".join(f"{k}.{x['le']}" for k, x in avant.items()))["pieces"]
            pieces = {k: {"le": x["le"], "d": x["d"] if "d" in x else avant[k]["d"]} for k, x in r.items()}
        except (ValueError, KeyError, TypeError, AttributeError):         # serveur en panne : les derniers morceaux restent
            return False
        self._up(pieces=pieces, droits=droits, lu=int(time.time()))
        return True

    def _deposer(self) -> bool:
        """Les morceaux qui ont changé partent vers le serveur, depuis le compte de l'admin seulement."""
        if not serveur() or not (self.compte.compte() or {}).get("admin"):
            return False
        st = self._st()
        env = st.get("envoye") or {}
        textes = {k: json.dumps(d, ensure_ascii=False, separators=(",", ":"), allow_nan=False) for k, d in self.morceaux().items()}
        marques = {k: hashlib.sha256(t.encode()).hexdigest() for k, t in textes.items()}
        neufs = {k: t for k, t in textes.items() if marques[k] != env.get(k)}
        if not neufs:
            return False
        try:
            self.compte.appel("PUT", "/v1/exclusif", neufs)
        except ValueError:                                               # au prochain passage
            return False
        self._up(envoye={**env, **{k: marques[k] for k in neufs}})
        return True

    def _prevenir(self) -> None:
        """Une seule fois par nouveauté ; ce qui était déjà là à l'ouverture du droit n'est pas annoncé."""
        p, dit = self.morceaux(), dict(self._st().get("dit") or {})
        avant, on, out = dict(dit), self.prevenir(), []
        if (d := p.get("bot_alerte")) and d["t"]:
            if dit.get("bot") and d["t"] > dit["bot"]:
                l = {a: ", ".join(o["nom"] for o in d["ordres"] if o["achat"] == a) for a in (True, False)}
                out.append(("Bot crypto", " ".join(f"{m} : {l[a]}." for a, m in ((True, "Achat fictif"), (False, "Vente fictive")) if l[a]), "#/crypto/simulateur"))
            dit["bot"] = max(d["t"], dit.get("bot") or "")
        if (d := p.get("bot_alerte_moi")) is not None:
            vus = dit.get("eviter")
            miennes = {str(x or "").upper() for x in self.miennes()} if d["cryptos"] else set()
            touche = [x for x in d["cryptos"] if x["nom"].upper() in miennes]
            for x in touche:
                if f"{x['nom']} {x['jour']}" not in (vus or []):         # détenue et pompée : elle s'annonce même au premier passage
                    out.append(("Crypto à éviter", f"{x['nom']} : hausse de {x['hausse'] * 100:.0f} % en un jour, volume anormal.", "#/crypto/simulateur"))
            dit["eviter"] = [f"{x['nom']} {x['jour']}" for x in touche]
        if d := p.get("pep_alerte"):
            if dit.get("pep") and d["moment"] > dit["pep"]:
                out.append(("Pépites", "La liste de la semaine est prête.", "#/analyse/pepites"))
            dit["pep"] = max(d["moment"], dit.get("pep") or 0)
        if dit != avant:
            self._up(dit=dit)              # rangé avant de prévenir : jamais deux fois
        for t, b, lien in out if on else ():
            self.tell(t, b, lien)
