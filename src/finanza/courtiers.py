"""Courtiers et banques qui donnent eux-mêmes à leurs clients une clé de lecture : Trading 212, eToro, Up, Starling, Akahu.

Tous sont officiels et gratuits. Finanza n'appelle que des adresses de lecture (GET) : ni ordre, ni virement. La clé est essayée avant
d'être gardée, chiffrée (voir vault.py). Chaque service tient ses propres comptes, comme Finary ou Interactive Brokers.

Documentation : https://docs.trading212.com/api, https://api-portal.etoro.com, https://developer.up.com.au,
https://developer.starlingbank.com/docs, https://developers.akahu.nz/docs/personal-apps"""
from __future__ import annotations

import base64
import re
import time
import urllib.parse
import uuid
from typing import Callable, Optional

from .db import atomic
from .exchanges import COIN_IDS, _http
from .finary import yahoo_of
from .sources import SourceError, Unreachable
from .vault import Vault

EVERY, RETRY = 3600, 1800

# free : la clé peut aussi porter d'autres droits que la lecture, l'utilisateur confirme qu'il n'a coché que celui-là
SERVICES = {
    "trading212": {"name": "Trading 212", "kind": "courtier", "country": "", "host": "live.trading212.com", "free": True, "fields": [["key", "Clé d'API"], ["secret", "Clé secrète"]]},
    "etoro": {"name": "eToro", "kind": "courtier", "country": "", "host": "public-api.etoro.com", "free": True, "fields": [["key", "Clé publique (Public API Key)"], ["secret", "Clé utilisateur (User Key)"]]},
    "starling": {"name": "Starling Bank", "kind": "banque", "country": "GB", "host": "api.starlingbank.com", "free": True, "fields": [["key", "Jeton d'accès personnel"]]},
    "up": {"name": "Up", "kind": "banque", "country": "AU", "host": "api.up.com.au", "free": False, "fields": [["key", "Jeton d'accès personnel"]]},
    "akahu": {"name": "Akahu", "kind": "banque", "country": "NZ", "host": "api.akahu.io", "free": False, "fields": [["key", "Jeton de l'application (App ID Token)"], ["secret", "Jeton utilisateur (User Access Token)"]]},
}

# Places de cotation qui s'écrivent pareil chez eToro et chez Yahoo
PLACES = {"PA", "DE", "L", "MI", "AS", "BR", "MC", "ST", "OL", "CO", "HE", "HK"}


def _f(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _low(d) -> dict:
    """eToro écrit ses noms tantôt « instrumentID », tantôt « instrumentId »."""
    return {str(k).lower(): v for k, v in d.items()} if isinstance(d, dict) else {}


class Courtiers:
    def __init__(self, db, accounts, sources, http: Optional[Callable] = None):
        self.db, self.acc, self.src, self.http = db, accounts, sources, http or _http
        self.vault = Vault(db)

    # --- lecture : une fonction par service, qui rend [{"key", "name", "type", "bank", "positions", "cash", "balance", "cur"}] ----------
    def _get(self, sid: str, path: str, headers: dict):
        x = SERVICES[sid]
        try:
            st, d = self.http("GET", f"https://{x['host']}{path}", headers)
        except Unreachable:
            raise Unreachable(f"{x['name']} ne répond pas.") from None
        except SourceError:
            raise SourceError(f"{x['name']} : réponse illisible.") from None
        if st in (401, 403):
            raise SourceError(f"{x['name']} refuse la clé : vérifie-la, ainsi que son droit de lecture.")
        if st == 429:
            raise Unreachable(f"{x['name']} : trop de demandes, réessaie dans quelques minutes.")
        if st >= 500:
            raise Unreachable(f"{x['name']} ne répond pas.")
        if st != 200:
            raise SourceError(f"{x['name']} a répondu {st}.")
        return d

    def trading212(self, c: dict) -> list[dict]:
        h = {"Authorization": "Basic " + base64.b64encode(f"{c['key']}:{c['secret']}".encode()).decode()}
        s, rows = self._get("trading212", "/api/v0/equity/account/summary", h), self._get("trading212", "/api/v0/equity/positions", h)
        cur, cash, pos = s.get("currency") or "EUR", s.get("cash") or {}, []
        for p in rows if isinstance(rows, list) else []:
            i, w, qty = p.get("instrument") or {}, p.get("walletImpact") or {}, _f(p.get("quantity"))
            if qty <= 0:
                continue
            isin, code = str(i.get("isin") or ""), str(i.get("ticker") or "")
            # « AAPL_US_EQ » : un titre américain garde son code ; ailleurs, la dernière lettre minuscule est la place (« MCp_EQ »)
            plain = code.split("_")[0]
            sym = yahoo_of(isin, plain if "_US_" in code else re.sub(r"[a-z]$", "", plain), {"GBX": "GBP"}.get(i.get("currency"), str(i.get("currency") or "")))
            pos.append({"symbol": sym, "isin": isin, "name": str(i.get("name") or plain or "?"), "qty": qty, "worth": _f(w.get("currentValue")), "cur": w.get("currency") or cur,
                        "cost": _f(w.get("totalCost"))})
        money = sum(_f(cash.get(k)) for k in ("availableToTrade", "reservedForOrders", "inPies"))
        return [{"key": str(s.get("id") or "1"), "name": "Trading 212", "type": "bourse", "positions": pos, "cash": {cur: round(money, 2)} if money > 0 else {}}]

    def etoro(self, c: dict) -> list[dict]:
        h = lambda: {"x-api-key": c["key"], "x-user-key": c["secret"], "x-request-id": str(uuid.uuid4())}                      # noqa: E731
        d = _low(self._get("etoro", "/api/v1/trading/info/real/pnl", h()))
        p = _low(d.get("clientportfolio") or d)
        if "credit" not in p and "positions" not in p:
            raise SourceError("eToro : réponse illisible.")
        gain = lambda x: _f(_low(x["unrealizedpnl"]).get("pnl")) if isinstance(x.get("unrealizedpnl"), dict) else _f(x.get("pnl"))      # noqa: E731
        rows = [_low(x) for x in p.get("positions") or []]
        ids = sorted({str(int(_f(x.get("instrumentid")))) for x in rows})
        names: dict = {}
        for n in range(0, len(ids), 50):
            r = _low(self._get("etoro", "/api/v1/market-data/instruments?" + urllib.parse.urlencode({"instrumentIds": ",".join(ids[n:n + 50])}), h()))
            names.update({str(int(_f(i.get("instrumentid")))): i for i in map(_low, r.get("instrumentdisplaydatas") or [])})
        by: dict = {}
        for x in rows:
            iid = str(int(_f(x.get("instrumentid"))))
            i = names.get(iid, {})
            code, plain = str(i.get("symbolfull") or ""), x.get("isbuy") is not False and _f(x.get("leverage") or 1) <= 1
            # un achat simple suit le cours du titre ; à découvert ou à effet de levier, seule la valeur donnée par eToro est juste
            y = by.setdefault((iid, plain), {"symbol": "", "coin": "", "isin": "", "name": str(i.get("instrumentdisplayname") or code or iid), "qty": 0.0, "worth": 0.0, "cost": 0.0, "cur": "USD"})
            y["qty"] += _f(x.get("units")); y["cost"] += _f(x.get("amount")); y["worth"] += _f(x.get("amount")) + gain(x)
            if plain and str(i.get("instrumenttypeid")) == "10" and code.upper() in COIN_IDS:
                y["coin"] = COIN_IDS[code.upper()]
            elif plain and re.fullmatch(r"[A-Z]{1,5}|[A-Z0-9\-]{1,10}\.(?:%s)" % "|".join(PLACES), code) and str(i.get("instrumenttypeid")) in ("5", "6"):
                y["symbol"] = code
        pos = [y for y in by.values() if y["qty"] > 0]
        for m in map(_low, p.get("mirrors") or []):                      # portefeuilles copiés : une ligne chacun
            sub = [_low(x) for x in m.get("positions") or []]
            worth = _f(m.get("availableamount")) + sum(_f(x.get("amount")) + gain(x) for x in sub)
            if worth > 0:
                pos.append({"symbol": "", "isin": "", "name": str(m.get("parentusername") or "Copie"), "qty": 1.0, "worth": worth, "cost": 0, "cur": "USD"})
        cash = _f(p.get("credit"))                                       # l'argent des ordres en attente y est encore
        return [{"key": "etoro", "name": "eToro", "type": "bourse", "positions": pos, "cash": {"USD": round(cash, 2)} if cash > 0 else {}}]

    def up(self, c: dict) -> list[dict]:
        out, path = [], "/api/v1/accounts?" + urllib.parse.urlencode({"page[size]": 100})
        for _ in range(10):
            d = self._get("up", path, {"Authorization": f"Bearer {c['key']}"})
            for x in d.get("data") or []:
                a = x.get("attributes") or {}
                b = a.get("balance") or {}
                out.append({"key": str(x.get("id")), "name": str(a.get("displayName") or "Up"), "type": "livret" if a.get("accountType") == "SAVER" else "emprunt" if a.get("accountType") == "HOME_LOAN" else "courant",
                            "balance": _f(b.get("value")), "cur": b.get("currencyCode") or "AUD"})
            nxt = urllib.parse.urlsplit(str((d.get("links") or {}).get("next") or ""))
            if nxt.netloc != SERVICES["up"]["host"]:                      # la suite n'est lue que chez lui
                break
            path = f"{nxt.path}?{nxt.query}"
        return out

    def starling(self, c: dict) -> list[dict]:
        h, out = {"Authorization": f"Bearer {c['key']}"}, []
        for x in self._get("starling", "/api/v2/accounts", h).get("accounts") or []:
            uid = str(x.get("accountUid") or "")
            if not re.fullmatch(r"[0-9a-fA-F\-]{36}", uid):
                continue
            b = self._get("starling", f"/api/v2/accounts/{uid}/balance", h)
            b = b.get("effectiveBalance") or b.get("clearedBalance") or {}
            out.append({"key": uid, "name": str(x.get("name") or "Starling"), "type": "emprunt" if x.get("accountType") == "LOAN" else "courant",
                        "balance": _f(b.get("minorUnits")) / 100, "cur": b.get("currency") or x.get("currency") or "GBP"})
        return out

    def akahu(self, c: dict) -> list[dict]:
        d, out = self._get("akahu", "/v1/accounts", {"Authorization": f"Bearer {c['secret']}", "X-Akahu-Id": c["key"]}), []
        types = {"CHECKING": "courant", "SAVINGS": "livret", "TERMDEPOSIT": "livret", "CREDITCARD": "emprunt", "LOAN": "emprunt", "KIWISAVER": "retraite", "INVESTMENT": "bourse", "FOREIGN": "courant", "WALLET": "courant"}
        for x in d.get("items") or []:
            b, typ = x.get("balance") or {}, types.get(str(x.get("type")))
            if x.get("status") == "INACTIVE" or not typ or not re.fullmatch(r"[A-Z]{3}", str(b.get("currency") or "")):
                continue                                                  # points de fidélité, comptes fermés
            out.append({"key": str(x.get("_id")), "name": str(x.get("name") or "?"), "type": typ, "bank": str((x.get("connection") or {}).get("name") or ""), "balance": _f(b.get("current")), "cur": b["currency"]})
        return out

    # --- état -------------------------------------------------------------------------------------------------
    @staticmethod
    def _known(sid: str) -> str:
        if sid not in SERVICES:
            raise ValueError("Service inconnu.")
        return "co_" + sid

    def _st(self, sid: str) -> dict:
        return {"known": [], **(self.db.kv_get(self._known(sid), None) or {})}

    @atomic
    def _up(self, sid: str, **new) -> None:
        self.db.kv_set(self._known(sid), {**self._st(sid), **new})

    def _keys(self, sid: str) -> dict:
        try:
            return self.vault.get(self._known(sid)) or {}
        except ValueError:                                                # base copiée d'un autre PC
            return {}

    def _mine(self, sid: str) -> dict:
        return {a["feed"]["key"]: a for a in self.acc.list(archived=True) if (a.get("feed") or {}).get("id") == sid}

    def one(self, sid: str) -> dict:
        self._known(sid)
        d, on = self._st(sid), bool(self._keys(sid))
        return {"id": sid, **SERVICES[sid], "on": on, "lost": bool(d.get("linked")) and not on, "error": d.get("error"), "last_sync": d.get("at"),
                "accounts": [{"id": a["id"], "name": a["name"], "institution": a.get("institution") or ""} for a in self._mine(sid).values()], "same": self.acc.maybe_same(sid)}

    def list(self) -> list[dict]:
        return [self.one(s) for s in SERVICES]

    # --- connexion ----------------------------------------------------------------------------------------------
    def config(self, sid: str, body: dict) -> dict:
        x = SERVICES[self._known(sid)[3:]]
        creds = {f: re.sub(r"\s", "", str(body.get(f) or "")) for f, _ in x["fields"]}
        if any(not v or len(v) > 4000 or not v.isascii() for v in creds.values()):
            raise ValueError("Remplis chaque champ avec la clé copiée en entier.")
        if x["free"] and not body.get("readonly"):
            raise ValueError("Confirme que la clé n'a que le droit de consulter.")
        data = getattr(self, sid)(creds)                                  # essayée avant d'être gardée
        if not data:
            raise ValueError(f"{x['name']} ne donne aucun compte avec cette clé.")
        self._store(sid, data)
        self.vault.put(self._known(sid), creds)
        self._up(sid, linked=True)
        return self.one(sid)

    @atomic
    def forget(self, sid: str) -> dict:
        """Les comptes restent, avec leurs lignes et leur historique, en saisie manuelle."""
        self._known(sid)
        for a in self._mine(sid).values():
            self.acc.set_feed(a["id"], None)
        self.vault.drop(self._known(sid))
        self.db.kv_set(self._known(sid), None)
        return self.one(sid)

    # --- lecture ------------------------------------------------------------------------------------------------
    def sync(self) -> None:
        for sid in SERVICES:
            self.read(sid)

    def read(self, sid: str, force: bool = False) -> dict:
        self._known(sid)
        d, now = self._st(sid), time.time()
        if not d.get("linked") or not force and now - max(d.get("tried", 0), d.get("at") or 0) < (RETRY if d.get("error") else EVERY):
            return self.one(sid)
        k = self._keys(sid)
        if not k:
            return self.one(sid)
        self._up(sid, tried=int(now))
        try:
            self._store(sid, getattr(self, sid)(k))
        except SourceError as e:
            # une panne passagère n'est dite qu'après trois heures sans aucune lecture
            if force or not isinstance(e, Unreachable) or now - (d.get("at") or 0) > 3 * EVERY:
                self._up(sid, error=str(e))
            if force:
                raise
        return self.one(sid)

    def _positions(self, rows: list[dict], home: str) -> list[dict]:
        out = []
        for x in rows:
            kind = "crypto" if x.get("coin") and self.src.installed("coingecko") else "bourse" if x["symbol"] else "fixe"
            p = {"kind": kind, "symbol": x["coin"] if kind == "crypto" else x["symbol"] if kind == "bourse" else (x["isin"] or x["name"])[:20], "name": x["name"][:40], "qty": round(x["qty"], 8),
                 "worth": round(self.src.convert(x["worth"], x["cur"], home), 2)}
            if x["cost"] > 0:
                unit = x["cost"] / x["qty"]
                p.update({"pru": round(self.src.convert(unit, x["cur"], home), 6)} if kind == "crypto" else {"pru": round(unit, 6), "pru_cur": x["cur"]})
            if x["isin"]:
                p["isin"] = x["isin"]
            out.append(p)
        return out

    def _store(self, sid: str, data: list[dict]) -> None:
        home, name, todo = self.src.home(), SERVICES[sid]["name"], []
        for x in data:                                                    # les conversions d'abord : elles peuvent demander un taux à Internet
            bal = None if x.get("balance") is None else round(self.src.convert(x["balance"], x["cur"], home), 2)
            todo.append((x, self._positions(x.get("positions") or [], home), abs(bal) if bal is not None and x["type"] == "emprunt" else bal))
        with self.db.lock:
            d, every, mine = self._st(sid), self.acc.list(archived=True), self._mine(sid)
            known, by_hand = set(d["known"]), {a["group"] for a in every if self.acc._by_hand(a) and not a.get("archived")}
            for x, pos, bal in todo:
                a = mine.get(x["key"])
                if a is None and x["key"] in known:
                    continue                                              # supprimé ici : il n'y revient pas
                if a is None:
                    # le même compte, tenu jusqu'ici par Finary : il garde son nom et son historique, lu à la source désormais
                    a = next((o for o in every if x["type"] == "bourse" and (o.get("feed") or {}).get("id") == "finary" and str(o.get("institution") or "").lower() == name.lower()), None)
                    fresh = a is None
                    a = a or self.acc.add({"name": x["name"][:40], "type": x["type"], "institution": x.get("bank") or name})
                    every = [o for o in every if o["id"] != a["id"]]
                    self.acc.set_feed(a["id"], {"id": sid, "key": x["key"], **({"ask": True} if fresh and a["group"] in by_hand else {})})
                    known.add(x["key"])
                cash = x.get("cash") or {}
                self.acc.feed(a["id"], pos, cash, bal if bal is not None else None if pos or cash else 0)
            self.db.kv_set(self._known(sid), {**d, "known": sorted(known), "at": int(time.time()), "error": None})
        if any(pos or x.get("cash") for x, pos, _ in todo):
            self.acc.refresh(self.src, home, force=True, feed=sid)
