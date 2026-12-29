"""Idées d'investissement : les grandes sociétés cotées passées au crible, puis l'avis complet de Finanza sur les meilleures.

1. Deux ans de cours pour 1 700 sociétés (États-Unis au-dessus de 10 milliards de dollars, grands indices européens).
2. Classement sur leurs comptes et leur élan, région par région (classement.py) : rentabilité, cash, peu d'actions créées, trois par secteur.
3. Avis complet sur les mieux classées, les plus grosses, et ce que l'utilisateur détient ou suit.
4. Les secteurs en tête et leurs grandes sociétés, puis une sélection d'ETF (tendances.py).
5. Chaque idée est inscrite le jour où elle paraît, puis comparée à un ETF Monde pendant un an.
La recherche se fait seule, une fois par jour, par petits paquets. Une idée n'est pas un ordre, et aucune règle ne garantit un gain."""
from __future__ import annotations

import datetime as dt
import json
import math
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional

from ..sources import SourceError
from . import classement as cl
from . import tendances as td
from .avis import BUY, METHODE, NO, UNKNOWN, WAIT

KEY = "idees"                       # résultat propre à ce PC : un autre appareil fait sa propre recherche
LIST = Path(__file__).with_name("societes.json")
EVERY_S = 20 * 3600                 # une recherche par jour
START_S = 240                       # jamais dans les premières minutes : l'ouverture de l'app passe d'abord
RETRY_S = 1800
AN = 53                             # semaines regardées pour les idées
BIG = 25                            # plus grosses sociétés toujours regardées
BENCH = {"US": "^GSPC", "EU": "^STOXX"}
PACK, PAUSE_S = 3, 2.0              # avis demandés à la fois, puis une pause : Yahoo reste servi normalement
RANK = {BUY: 0, WAIT: 1, UNKNOWN: 2, NO: 3}
FIELDS = ("name", "decision", "score", "headline", "points", "pepite", "potentiel", "sector", "country", "price", "currency", "change_pct")


def companies() -> dict[str, tuple[str, str]]:
    """Code du titre → (nom, région)."""
    d = json.loads(LIST.read_text(encoding="utf-8"))
    return {t: (n, r) for r in ("US", "EU") for t, n in d[r]}


def signals(close: list[float], bench: Optional[list[float]] = None) -> Optional[dict]:
    """Signaux tirés d'un an de clôtures hebdomadaires, de la plus ancienne à la plus récente."""
    c = [x for x in close if x and x > 0]
    if len(c) < 50:
        return None
    ma = sum(c[-40:]) / 40
    half = c[-1] / c[-27] - 1
    rs = (1 + half) / (bench[-1] / bench[-27]) - 1 if bench and len(bench) >= 27 and bench[-27] > 0 else half
    rets = [math.log(b / a) for a, b in zip(c[-14:], c[-13:])]
    m = sum(rets) / len(rets)
    return {"trend": c[-1] > ma, "mom": c[-5] / c[0] - 1, "rs": rs, "m1": c[-1] / c[-5] - 1, "hi": c[-1] / max(c) - 1,
            "calm": -math.sqrt(sum((r - m) ** 2 for r in rets) / (len(rets) - 1))}


class Ideas:
    def __init__(self, db, analyse, accounts, pause: float = PAUSE_S, country=lambda: "FR"):
        self.db, self.ana, self.acc, self.pause, self.country = db, analyse, accounts, pause, country
        self.job: Optional[dict] = None                       # recherche en cours : {step, done, total}
        self.error: Optional[str] = None
        self._born, self._tried = time.monotonic(), 0.0
        self._gate = threading.Lock()

    # --- quand chercher -----------------------------------------------------------------------------
    def _saved(self) -> dict:
        return self.db.kv_get(KEY, None) or {}

    def tick(self) -> None:
        """Tâche de fond : une recherche par jour (tout de suite si la façon de juger a changé depuis la dernière), seulement pour qui s'en sert (page ouverte une fois, placement ou action suivie)."""
        s, now = self._saved(), time.time()
        if time.monotonic() - self._born < START_S or (now - (s.get("at") or 0) < EVERY_S and s.get("methode") == METHODE) or now - self._tried < RETRY_S:
            return
        used = s.get("on") or self.ana._watch() or any(a["type"] == "bourse" for a in self.acc.list())
        if used and self.ana.src.installed("yahoo"):
            self.start()

    def start(self) -> dict:
        """Lance la recherche à part : la page montre où elle en est."""
        if self.job is None:
            self.job, self._tried = {"step": "cours", "done": 0, "total": 0}, time.time()
            threading.Thread(target=self._safe, name="finanza-idees", daemon=True).start()
        return self.state()

    def _safe(self) -> None:
        try:
            self.run()
            self.error = None
        except (SourceError, ValueError) as e:
            self.error = str(e)
        except Exception as e:                                # noqa: BLE001  une recherche en panne ne gêne pas le reste
            from .. import support
            support.note("recherche d'idées", e)
            self.error = "La recherche s'est arrêtée. Elle reprendra toute seule."
        finally:
            self.job = None

    # --- la recherche -------------------------------------------------------------------------------
    def _closes(self, tickers: list[str]) -> dict[str, list[float]]:
        packs = [tickers[i:i + 20] for i in range(0, len(tickers), 20)]
        out, err = {}, None
        self.job = {"step": "cours", "done": 0, "total": len(tickers)}
        with ThreadPoolExecutor(4) as ex:
            for part, got in zip(packs, ex.map(self._pack, packs)):
                if isinstance(got, SourceError):
                    err = got
                else:
                    out.update(got)
                self.job["done"] += len(part)
        if len(out) < len(tickers) * 0.5:                     # la moitié manque : mieux vaut garder la liste d'hier
            raise err or SourceError("Yahoo n'a pas donné assez de cours. Réessaie plus tard.")
        return out

    def _pack(self, part: list[str]):
        try:
            return self.ana.y.weekly(part)
        except SourceError as e:
            return e

    def _judge(self, ticker: str) -> Optional[dict]:
        try:
            a = self.ana.avis(ticker)
        except (SourceError, ValueError, KeyError, ZeroDivisionError):
            return None
        return {"ticker": ticker, **{k: a.get(k) for k in FIELDS}} if a.get("quote_type") == "EQUITY" else None

    def _fund(self, ticker: str) -> Optional[dict]:
        try:
            a = self.ana.avis(ticker)
        except (SourceError, ValueError, KeyError, ZeroDivisionError):
            return None
        f = a.get("figures") or {}
        return {"ticker": ticker, **{k: a.get(k) for k in FIELDS}, "pea": bool(td.PEA.search(a.get("name") or "")),
                **{k: f.get(k) for k in ("fees_pct", "cagr_pct", "cagr_years", "drawdown_pct", "world_pct")}} if a.get("quote_type") == "ETF" else None

    def _sectors(self) -> dict:
        return self.db.kv_get(td.KEY, None) or {}

    def sectors(self) -> dict:
        return {**td.vue(self._sectors(), {r["ticker"]: r for r in self.rows()}, self.country()), "job": self.job, "error": self.error}

    def _taux(self, vers: str):
        """Cours d'une devise, lu une fois par recherche ; vide s'il manque."""
        lus: dict[str, Optional[float]] = {}

        def un(devise: str) -> Optional[float]:
            if devise not in lus:
                try:
                    lus[devise] = 1.0 if devise == vers else self.ana.y.fx(devise, vers)
                except (SourceError, ValueError, ZeroDivisionError):
                    lus[devise] = None
            return lus[devise]
        return un

    def _comptes(self, codes: list[str], jour: dt.date) -> dict[str, dict]:
        """Comptes des sociétés : ceux de la livraison, et ceux relus depuis, un petit lot par jour."""
        lus = self.db.kv_get(cl.KEY, None) or {}
        C = cl.comptes(lus)
        taux = self._taux("USD")

        def dollars(devise: str) -> float:
            if (v := taux(devise)) is None:
                raise ValueError(devise)
            return v
        lot = cl.a_relire(C, codes, jour)
        self.job = {"step": "comptes", "done": 0, "total": len(lot)}
        if neufs := cl.lit(self.ana.y, lot, dollars, jour, self.pause / 2) if lot else {}:
            # une société sans comptes lisibles garde les anciens, à la date du jour
            lus = {**lus, **{t: c if len(c) > 1 else {**(C.get(t) or {}), "le": c["le"]} for t, c in neufs.items()}}
            with self.db.lock:
                self.db.kv_set(cl.KEY, lus)
        return cl.comptes(lus)

    def funds(self) -> dict:
        return {**td.vue_etf(self._sectors(), self.country()), "job": self.job, "error": self.error}

    def run(self) -> dict:
        if not self._gate.acquire(blocking=False):
            return self.state()
        try:
            known = companies()
            jour, fonds = dt.date.today(), [t for l in td.ETF[td.zone(self.country())].values() for t in l]
            suivi = self.db.kv_get(cl.SUIVI, None) or []
            closes = self._closes(list(dict.fromkeys(list(known) + sorted(BENCH.values()) + [cl.MONDE] + [x["t"] for x in suivi])))
            region = {t: r for t, (_, r) in known.items()}
            an = {t: c[-AN:] for t, c in closes.items()}
            sigs = {t: s for t in known if (s := signals(an.get(t) or [], an.get(BENCH[region[t]])))}
            avant = self._sectors()
            sect = td.etudie(closes, avant)
            mine = [h["ticker"] for h in self.ana.held(self.acc.list())] + [w["ticker"] for w in self.ana._watch()]
            N = cl.note(region, sigs, closes, self._comptes([t for t in cl.livres() if t in sigs], jour), jour)
            vieux, trim = self._saved(), cl.trimestre(jour)
            if vieux.get("trimestre") == trim and vieux.get("liste"):                          # la liste tient jusqu'à la prochaine revue, comme dans l'essai
                liste = [t for t in vieux["liste"] if t in known]
            else:
                liste = cl.meilleures(N, region)
            todo = list(dict.fromkeys(liste + cl.meilleures(N, region, 2) + list(known)[:BIG] + mine + td.a_juger(sect or avant)))
            fonds = fonds if sect else []
            rows: list[dict] = []
            etf: list[dict] = []
            self.job = {"step": "avis", "done": 0, "total": len(todo) + len(fonds)}
            with ThreadPoolExecutor(PACK) as ex:
                for i in range(0, len(todo), PACK):
                    part = todo[i:i + PACK]
                    rows += [r for r in ex.map(self._judge, part) if r]
                    self.job["done"] += len(part)
                    time.sleep(self.pause)
                for i in range(0, len(fonds), PACK):
                    part = fonds[i:i + PACK]
                    etf += [r for r in ex.map(self._fund, part) if r]
                    self.job["done"] += len(part)
                    time.sleep(self.pause)
            if not rows:
                raise SourceError("Yahoo ne répond pas pour le moment. Réessaie plus tard.")
            for r in rows:
                r["name"] = known.get(r["ticker"], (r["name"],))[0] or r["name"]
            infos = {r["ticker"]: r for r in rows}
            suivi = cl.suit(suivi, {"classement": liste, "investir": [r["ticker"] for r in self._montrees(rows, liste)]}, closes, infos, self._taux("EUR"), jour)
            with self.db.lock:
                self.db.kv_set(KEY, {"on": True, "at": int(time.time()), "methode": METHODE, "read": len(sigs), "items": rows, "trimestre": trim, "liste": liste,
                                     "notes": {t: N[t] for t in infos if t in N}})
                self.db.kv_set(cl.SUIVI, suivi)
                if sect:
                    self.db.kv_set(td.KEY, {**sect, "at": int(time.time()), "etf": etf or avant.get("etf") or []})
            return self.state()
        finally:
            self._gate.release()

    # --- pour l'interface -----------------------------------------------------------------------------
    def rows(self) -> list[dict]:
        """Résultat de la dernière recherche, avec l'avis le plus récent de chaque titre encore à investir."""
        out = []
        for r in self._saved().get("items") or []:
            a = self.ana._cached(r["ticker"]) if r["decision"] == BUY else None
            out.append({**r, **{k: a.get(k) for k in FIELDS if k != "name"}} if a else r)
        return sorted(out, key=lambda r: (not r["pepite"], RANK.get(r["decision"], 9), -(r["score"] or 0), r["ticker"]))

    @staticmethod
    def _montrees(rows: list[dict], liste: list[str]) -> list[dict]:
        """Sociétés à investir : d'abord celles que le classement retient aussi, puis les mieux notées ; trois au plus par secteur."""
        S = {x[0]: s for s, l in td.secteurs().items() for x in l}
        par = {r["ticker"]: r for r in sorted(rows, key=lambda r: (r["ticker"] not in liste, not r["pepite"], -(r["score"] or 0), r["ticker"])) if r["decision"] == BUY}
        return [par[t] for t in cl.limite(list(par), lambda t: S.get(t) or par[t].get("sector"), len(par))]

    def state(self, opened: bool = False) -> dict:
        s = self._saved()
        if opened and not s.get("on"):
            with self.db.lock:
                self.db.kv_set(KEY, {**self._saved(), "on": True})
        rows, liste, notes = self.rows(), s.get("liste") or [], s.get("notes") or {}
        rows = [{**r, "rang": liste.index(r["ticker"]) + 1 if r["ticker"] in liste else None} for r in rows]
        par = {r["ticker"]: r for r in rows}
        bonnes = sorted(self._montrees(rows, liste), key=lambda r: (-(r["score"] or 0), -(r.get("potentiel") or 0), r["ticker"]))     # de la meilleure note à la moins bonne
        return {"at": s.get("at"), "read": s.get("read") or 0, "count": len(rows), "counts": {**{d: sum(1 for r in rows if r["decision"] == d) for d in RANK}, BUY: len(bonnes)},
                "pepites": [r for r in bonnes if r["pepite"]], "investir": [r for r in bonnes if not r["pepite"]],
                "liste": [{**par[t], **{k: (notes.get(t) or {}).get(k) for k in ("rentable", "cash", "elan", "secteur")}} for t in liste if t in par],
                "trimestre": s.get("trimestre"), "suivi": cl.bilan(self.db.kv_get(cl.SUIVI, None) or [], dt.date.today()), "essai": cl.ESSAI,
                "job": self.job, "error": self.error}
