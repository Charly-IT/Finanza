"""Terminal crypto : des ordres fictifs, exécutés ici sur les vrais cours publics de MEXC. Aucun compte, aucune clé, aucun ordre envoyé.

Un ordre au marché prend les prix du carnet d'ordres, niveau par niveau, et paie les frais du contrat. Un stop, un objectif, un ordre limite
ou une liquidation se vérifie minute par minute, même si Finanza était fermé : la suite est relue sur les vrais cours, dans l'ordre.
Dans le doute (stop et objectif dans la même minute), c'est la perte qui compte. Le financement des positions n'est pas compté.

`terminal` : le compte fictif. Il n'est écrit que lorsqu'un ordre passe, et suit le compte Finanza d'un appareil à l'autre."""
from __future__ import annotations

import datetime as dt
import math
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Optional

from .accounts import _amount
from .sources import SourceError

CLE, CAPITAL, GARDE = "terminal", 10_000.0, 200
MEXC, BINANCE = "https://contract.mexc.com/api/v1/contract/", "https://fapi.binance.com/fapi/v1/"
COMPTANT = "https://data-api.binance.vision/api/v3/"          # les cryptos que Binance cote sans contrat
UNITES = {"1m": ("Min1", 60), "5m": ("Min5", 300), "15m": ("Min15", 900), "1h": ("Min60", 3600), "4h": ("Hour4", 14400), "1d": ("Day1", 86400)}
PLACES = ("mexc", "binance")
NB = 400                                                     # bougies lues pour le graphique
POSITIONS = 50


def _f(x, defaut: float = 0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return defaut


def _dec(pas: float) -> int:
    """Le nombre de décimales d'un pas de cotation : 0,01 donne 2."""
    return max(0, min(12, round(-math.log10(pas)) if pas > 0 else 0))


def _iso(s: float) -> str:
    return dt.datetime.fromtimestamp(s, dt.timezone.utc).isoformat()


class Cours:
    """Les cours publics, gardés un instant : deux écrans ouverts ne demandent pas deux fois la même chose."""

    def __init__(self, src, lire: Optional[Callable] = None):
        self.src, self.lire = src, lire or self._lire
        self._mem: dict[str, tuple[float, object]] = {}
        self._dit: dict[str, float] = {}
        self._lock = threading.Lock()

    def _lire(self, place: str, chemin: str):
        source = "mexc" if place == "mexc" else "binance"
        if not self.src.installed(source):
            raise SourceError("La source de ces cours est désactivée.")
        url = {"mexc": MEXC, "binance": BINANCE, "comptant": COMPTANT}[place] + chemin
        try:
            d = self.src.ask(url, lambda: self.src.get(url))
        except SourceError as e:
            self._note(source, str(e))
            raise
        self._note(source)
        if place == "mexc":
            if not isinstance(d, dict) or not d.get("success"):
                raise SourceError("MEXC ne donne pas ce cours.")
            return d.get("data")
        return d

    def _note(self, place: str, erreur: Optional[str] = None) -> None:
        """L'état de la source, une fois par minute : la page demande des cours sans arrêt."""
        if time.monotonic() - self._dit.get(place, -99) > 60:
            self._dit[place] = time.monotonic()
            self.src._called(place, erreur)

    def garde(self, cle: str, duree: float, fn: Callable):
        now = time.monotonic()
        with self._lock:
            hit = self._mem.get(cle)
        if hit and now - hit[0] < duree:
            return hit[1]
        v = fn()
        with self._lock:
            if len(self._mem) > 300:
                self._mem = {k: x for k, x in self._mem.items() if now - x[0] < 60 or k.startswith("contrats")}
            self._mem[cle] = (time.monotonic(), v)
        return v

    def contrats(self, place: str) -> dict:
        def fn():
            if place == "mexc":
                return {f"{x['baseCoin']}{x['quoteCoin']}": {"s": x["symbol"], "nom": x["baseCoin"], "taille": _f(x.get("contractSize"), 1) or 1, "levier": int(min(200, _f(x.get("maxLeverage"), 20))),
                                                            "frais": _f(x.get("takerFeeRate")), "limite": _f(x.get("makerFeeRate")), "mmr": _f(x.get("maintenanceMarginRate"), .004) or .004, "dec": int(_f(x.get("priceScale"), 2)), "lieu": place}
                        for x in self.lire(place, "detail") if x.get("quoteCoin") == "USDT" and x.get("state") == 0 and not x.get("isHidden")}
            return {x["symbol"]: {"s": x["symbol"], "nom": x["baseAsset"], "taille": 1.0, "levier": 20, "frais": .0005, "limite": .0002, "mmr": .01, "lieu": place,
                                    "dec": _dec(next((_f(f.get("tickSize")) for f in x.get("filters") or [] if f.get("filterType") == "PRICE_FILTER"), .01))}
                    for x in self.lire(place, "exchangeInfo")["symbols"] if x.get("quoteAsset") == "USDT" and x.get("status") == "TRADING"}
        return self.garde(f"contrats/{place}", 6 * 3600, fn)

    def contrat(self, place: str, paire: str) -> dict:
        if place not in PLACES:
            raise ValueError("Contrat inconnu.")
        c = self.contrats(place).get(paire) or (self._comptant(paire) if place == "binance" else None)
        if not c:
            raise ValueError("Contrat inconnu.")
        return c

    def _comptant(self, paire: str) -> Optional[dict]:
        """Une crypto cotée chez Binance sans contrat : ni levier, ni vente à découvert."""
        x = self.garde("comptant", 60, lambda: {x["symbol"]: _f(x["price"]) for x in self.lire("comptant", "ticker/price")}).get(paire)
        if not x or not paire.endswith("USDT"):
            return None

        def fn():
            i = self.lire("comptant", f"exchangeInfo?symbol={urllib.parse.quote(paire)}")["symbols"][0]
            return {"s": paire, "nom": i["baseAsset"], "taille": 1.0, "levier": 1, "frais": .001, "limite": .001, "mmr": 0.0, "lieu": "comptant",
                    "dec": _dec(next((_f(f.get("tickSize")) for f in i.get("filters") or [] if f.get("filterType") == "PRICE_FILTER"), .01))}
        return self.garde(f"contrats/comptant/{paire}", 6 * 3600, fn)

    @staticmethod
    def _ticker(place: str, x: dict, i: Optional[dict] = None) -> dict:
        if place == "mexc":
            return {"prix": _f(x["lastPrice"]), "var": _f(x.get("riseFallRate")), "haut": _f(x.get("high24Price")), "bas": _f(x.get("lower24Price")), "volume": _f(x.get("amount24")),
                    "index": _f(x.get("indexPrice")), "funding": _f(x.get("fundingRate"))}
        i = i or {}
        return {"prix": _f(x["lastPrice"]), "var": _f(x.get("priceChangePercent")) / 100, "haut": _f(x.get("highPrice")), "bas": _f(x.get("lowPrice")), "volume": _f(x.get("quoteVolume")),
                "index": _f(i.get("indexPrice")), "funding": _f(i.get("lastFundingRate"))}

    def ticker(self, place: str, paire: str) -> dict:
        c = self.contrat(place, paire)
        s, lieu = urllib.parse.quote(c["s"]), c["lieu"]

        def fn():
            if lieu == "comptant":
                return self._ticker(place, self.lire(lieu, f"ticker/24hr?symbol={s}"))
            if place == "mexc":
                return self._ticker(place, self.lire(place, f"ticker?symbol={s}"))
            return self._ticker(place, self.lire(place, f"ticker/24hr?symbol={s}"), self.lire(place, f"premiumIndex?symbol={s}"))
        return self.garde(f"ticker/{place}/{paire}", 1.2, fn)

    def tous(self) -> list[dict]:
        """La liste des contrats, du plus échangé au moins échangé."""
        def fn():
            noms = {c["s"]: (p, c["nom"]) for p, c in self.contrats("mexc").items()}
            L = [{"paire": noms[x["symbol"]][0], "nom": noms[x["symbol"]][1], **{k: v for k, v in self._ticker("mexc", x).items() if k in ("prix", "var", "volume")}}
                 for x in self.lire("mexc", "ticker") if x.get("symbol") in noms]
            return sorted(L, key=lambda x: -x["volume"])
        return self.garde("tous", 20, fn)

    def prix(self) -> dict[str, float]:
        """Le dernier cours de chaque contrat Binance : ceux que suit le bot d'alertes."""
        return self.garde("prix", 8, lambda: {x["symbol"]: _f(x["price"]) for lieu in ("comptant", "binance") for x in self.lire(lieu, "ticker/price") if x["symbol"].endswith("USDT")})

    def carnet(self, place: str, paire: str, duree: float = 1.0) -> dict:
        """Ventes et achats en attente : prix, quantité en crypto. Du plus proche du cours au plus loin."""
        c = self.contrat(place, paire)
        s = urllib.parse.quote(c["s"])

        def fn():
            d = self.lire(c["lieu"], f"depth/{s}?limit=100" if place == "mexc" else f"depth?symbol={s}&limit=100")
            return {k: [[_f(x[0]), _f(x[1]) * c["taille"]] for x in d.get(k) or []] for k in ("asks", "bids")}
        return self.garde(f"carnet/{place}/{paire}", duree, fn)

    def echanges(self, place: str, paire: str) -> list:
        """Les derniers échanges : heure, prix, quantité, 1 achat ou -1 vente."""
        c = self.contrat(place, paire)
        s = urllib.parse.quote(c["s"])

        def fn():
            if place == "mexc":
                L = [[int(x["t"]), _f(x["p"]), _f(x["v"]) * c["taille"], 1 if x.get("T") == 1 else -1] for x in self.lire(place, f"deals/{s}?limit=30") or []]
            else:
                L = [[int(x["time"]), _f(x["price"]), _f(x["qty"]), -1 if x.get("isBuyerMaker") else 1] for x in self.lire(c["lieu"], f"trades?symbol={s}&limit=30")]
            return sorted(L, key=lambda x: -x[0])[:30]
        return self.garde(f"echanges/{place}/{paire}", 1.2, fn)

    def bougies(self, place: str, paire: str, unite: str, debut: int, fin: int) -> list[list]:
        """Heure en secondes, ouverture, haut, bas, clôture, dollars échangés. La dernière peut être en cours."""
        nom, pas = UNITES[unite]
        c = self.contrat(place, paire)
        s = urllib.parse.quote(c["s"])
        if place == "mexc":
            d = self.lire(place, f"kline/{s}?interval={nom}&start={debut // pas * pas}&end={fin}") or {}
            return [[int(t), *map(_f, x)] for t, *x in zip(d.get("time") or [], d.get("open") or [], d.get("high") or [], d.get("low") or [], d.get("close") or [], d.get("amount") or [])]
        return [[int(r[0]) // 1000, *map(_f, r[1:5]), _f(r[7])] for r in self.lire(c["lieu"], f"klines?symbol={s}&interval={unite}&limit=1000&startTime={debut // pas * pas * 1000}&endTime={fin * 1000}")]


def remplit(niveaux: list, dollars: float = 0.0, qte: float = 0.0) -> float:
    """Le prix moyen payé pour cette somme, ou cette quantité, en prenant les niveaux du carnet l'un après l'autre."""
    pris = cout = 0.0
    for p, q in niveaux:
        if p <= 0:
            continue
        n = min(q, qte - pris if qte else (dollars - cout) / p)
        pris, cout = pris + n, cout + n * p
        if (pris >= qte * (1 - 1e-9)) if qte else (cout >= dollars * (1 - 1e-9)):
            return cout / pris
    raise ValueError("Le carnet d'ordres est trop mince pour cette taille.")


def liquidation(entree: float, sens: int, levier: float, mmr: float) -> float:
    return max(0.0, entree * (1 - sens * (1 / levier - mmr)))


def issue(p: dict, L: list) -> Optional[tuple[int, float, str]]:
    """Où la position se ferme sur ces bougies : heure, prix, motif. La perte d'abord."""
    s = p["sens"]
    bas = max(p.get("stop") or 0, p["liq"]) if s > 0 else min(p.get("stop") or float("inf"), p["liq"] or float("inf"))
    motif = "Stop" if p.get("stop") and bas == p["stop"] else "Liquidation"
    for t, o, h, b, *_ in L:
        pire, mieux = (b, h) if s > 0 else (h, b)
        if s * (o - bas) <= 0:
            return t, o, motif
        if s * (pire - bas) <= 0:
            return t, bas, motif
        if p.get("but") and s * (mieux - p["but"]) >= 0:
            return t, max(o, p["but"]) if s > 0 else min(o, p["but"]), "Objectif"
    return None


class Terminal:
    def __init__(self, db, src, lire: Optional[Callable] = None):
        self.db, self.src, self.cours = db, src, Cours(src, lire)
        self._lock, self._avance = threading.RLock(), threading.Lock()
        self._vu: dict[str, int] = {}                        # jusqu'où chaque ligne est vérifiée ; perdu à l'arrêt, donc relu depuis son dernier changement
        self._ex = ThreadPoolExecutor(6, thread_name_prefix="terminal")

    # --- le compte fictif --------------------------------------------------------------------------------
    def _etat(self) -> dict:
        return self.db.kv_get(CLE, None) or {"capital": CAPITAL, "solde": CAPITAL, "debut": int(time.time()), "n": 0, "pos": [], "ordres": [], "journal": []}

    @staticmethod
    def _dispo(S: dict) -> float:
        return S["solde"] - sum(p["marge"] for p in S["pos"]) - sum(o["marge"] for o in S["ordres"])

    @staticmethod
    def _entre(S: dict, o: dict, prix: float, taux: float, quand: int) -> None:
        notionnel = o["marge"] * o["levier"]
        S["solde"] -= notionnel * taux
        S["pos"].append({**{k: o[k] for k in ("id", "place", "paire", "nom", "sens", "levier", "marge", "stop", "but", "mmr", "taux")}, "qte": notionnel / prix, "entree": prix,
                         "liq": liquidation(prix, o["sens"], o["levier"], o["mmr"]), "frais": notionnel * taux, "t": quand, "vu": quand})

    @staticmethod
    def _sort(S: dict, p: dict, prix: float, motif: str, quand: int, part: float = 1.0) -> None:
        """Ferme tout ou partie. Une position ne perd jamais plus que sa marge."""
        marge, qte, entree = p["marge"] * part, p["qte"] * part, p["frais"] * part
        sortie = qte * prix * p["taux"]
        brut = max(-marge, p["sens"] * qte * (prix - p["entree"]) - sortie) if motif != "Liquidation" else -marge
        S["solde"] += brut
        S["journal"] = (S["journal"] + [{**{k: p[k] for k in ("nom", "paire", "place", "sens", "levier", "entree")}, "marge": marge, "prix": prix, "gain": brut - entree, "motif": motif, "de": p["t"], "a": quand}])[-GARDE:]
        if part >= 1:
            S["pos"].remove(p)
        else:
            p.update(marge=p["marge"] - marge, qte=p["qte"] - qte, frais=p["frais"] - entree)

    def ouvrir_source(self, place: str) -> dict:
        if place not in PLACES:
            raise ValueError("Contrat inconnu.")
        if not self.src.installed(place):
            self.src.install(place)
        return {"ok": True}

    @staticmethod
    def _niveaux(body: dict, sens: int, prix: float) -> tuple[Optional[float], Optional[float]]:
        stop, but = (round(_amount(body[k]), 12) if body.get(k) not in (None, "", 0) else None for k in ("stop", "but"))
        if stop is not None and (stop <= 0 or sens * (prix - stop) <= 0):
            raise ValueError("Le stop doit être sous le prix pour un achat, au-dessus pour une vente.")
        if but is not None and (but <= 0 or sens * (but - prix) <= 0):
            raise ValueError("L'objectif doit être au-dessus du prix pour un achat, en dessous pour une vente.")
        return stop, but

    def ordre(self, body: dict) -> dict:
        place, paire = str(body.get("place") or "mexc"), str(body.get("paire") or "")
        c = self.cours.contrat(place, paire)
        sens = {"achat": 1, "vente": -1}.get(str(body.get("sens")))
        marge, levier = round(_amount(body.get("marge")), 2), int(_amount(body.get("levier", 1)))
        if not sens:
            raise ValueError("Réglage inconnu.")
        if marge < 1:
            raise ValueError("Il faut au moins 1 $ de marge.")
        if not 1 <= levier <= c["levier"]:
            raise ValueError(f"Le levier va de 1 à {c['levier']} sur ce contrat.")
        if c["lieu"] == "comptant" and sens < 0:
            raise ValueError("Cette crypto n'a pas de contrat : elle s'achète seulement.")
        if 1 / levier <= c["mmr"] * 1.5:
            raise ValueError("Ce levier serait liquidé aussitôt.")
        now, limite = int(time.time()), _amount(body["prix"]) if body.get("type") == "limite" else None
        if limite is not None and limite <= 0:
            raise ValueError("Le prix doit être positif.")
        carnet = self.cours.carnet(place, paire, 0)
        cote = carnet["asks"] if sens > 0 else carnet["bids"]
        if not cote:
            raise ValueError("Le carnet d'ordres est trop mince pour cette taille.")
        direct = limite is None or sens * (limite - cote[0][0]) >= 0        # une limite déjà atteinte passe au marché
        prix = remplit(cote, dollars=marge * levier) if direct else limite
        stop, but = self._niveaux(body, sens, prix)
        taux = c["frais"] if direct else c["limite"]
        with self._lock:
            S = self._etat()
            if len(S["pos"]) + len(S["ordres"]) >= POSITIONS:
                raise ValueError(f"{POSITIONS} positions et ordres au plus.")
            if marge * (1 + levier * taux) > self._dispo(S) + 1e-6:
                raise ValueError("Pas assez d'argent fictif disponible.")
            S["n"] += 1
            o = {"id": f"{now}-{S['n']}", "place": place, "paire": paire, "nom": c["nom"], "sens": sens, "levier": levier, "marge": marge, "stop": stop, "but": but, "mmr": c["mmr"], "taux": c["frais"], "limite": c["limite"]}
            if direct:
                self._entre(S, o, prix, taux, now)
            else:
                S["ordres"].append({**o, "prix": limite, "t": now, "vu": now})
            self.db.kv_set(CLE, S)
        return {"pris": direct, "prix": prix}

    def _trouve(self, S: dict, i: str, quoi: str = "pos") -> dict:
        for p in S[quoi]:
            if p["id"] == i:
                return p
        raise KeyError(i)

    def fermer(self, i: str, body: dict) -> dict:
        part = _amount(body.get("part") or 100) / 100
        if not 0 < part <= 1:
            raise ValueError("Réglage inconnu.")
        p = self._trouve(self._etat(), i)
        carnet = self.cours.carnet(p["place"], p["paire"], 0)
        prix = remplit(carnet["bids"] if p["sens"] > 0 else carnet["asks"], qte=p["qte"] * part)
        with self._lock:
            S = self._etat()
            self._sort(S, self._trouve(S, i), prix, "Fermée à la main", int(time.time()), part)
            self.db.kv_set(CLE, S)
        return {"prix": prix}

    def proteger(self, i: str, body: dict) -> dict:
        """Change le stop et l'objectif d'une position : ils valent à partir de maintenant."""
        p = self._trouve(self._etat(), i)
        prix = self.cours.ticker(p["place"], p["paire"])["prix"]
        stop, but = self._niveaux(body, p["sens"], prix)
        with self._lock:
            S = self._etat()
            p, now = self._trouve(S, i), int(time.time())
            p.update(stop=stop, but=but, vu=now)
            self._vu[i] = now
            self.db.kv_set(CLE, S)
        return {"ok": True}

    def annuler(self, i: str) -> dict:
        with self._lock:
            S = self._etat()
            S["ordres"].remove(self._trouve(S, i, "ordres"))
            self.db.kv_set(CLE, S)
        return {"ok": True}

    def recommencer(self, body: dict) -> dict:
        capital = round(_amount(body.get("capital") or CAPITAL), 2)
        if not 10 <= capital <= 1_000_000:
            raise ValueError("Choisis un capital fictif entre 10 et 1 000 000.")
        with self._lock:
            self.db.kv_set(CLE, {**self._etat(), "capital": capital, "solde": capital, "debut": int(time.time()), "pos": [], "ordres": [], "journal": []})
        return {"ok": True}

    # --- la suite des cours ---------------------------------------------------------------------------------
    def _suite(self, place: str, paire: str, vu: int, now: int) -> list:
        """Ce qui s'est passé depuis `vu` : la fin de sa minute (sa clôture), les minutes entières, puis le cours du moment."""
        m, L = vu // 60 * 60, []
        if now // 60 * 60 > m:
            debut = m
            while debut < now // 60 * 60:
                bloc = [b for b in self.cours.bougies(place, paire, "1m", debut, min(now, debut + 999 * 60)) if b[0] >= debut]
                L += bloc
                debut = max(debut + 1000 * 60, bloc[-1][0] + 60 if bloc else 0)
            L = [[b[0] + 59, b[4], b[4], b[4], b[4]] if b[0] == m else b[:5] for b in L if b[0] < now // 60 * 60]
        p = self.cours.ticker(place, paire)["prix"]
        return L + [[now, p, p, p, p]]

    def tick(self) -> None:
        """Appelé en fond : ordres limites, stops, objectifs, liquidations. Sans position, ne fait rien."""
        S = self._etat()
        if not (S["pos"] or S["ordres"]) or not self._avance.acquire(blocking=False):
            return
        try:
            now, suites = int(time.time()), {}
            for x in S["pos"] + S["ordres"]:
                vu = max(x["vu"], self._vu.get(x["id"], 0))
                k = (x["place"], x["paire"])
                suites.setdefault(k, vu)
                suites[k] = min(suites[k], vu)
            for k, vu in list(suites.items()):
                try:
                    suites[k] = self._suite(*k, vu, now)
                except (SourceError, ValueError):            # cours absents : la ligne attend, rien n'est perdu
                    del suites[k]
            with self._lock:
                S, change = self._etat(), False
                for o in list(S["ordres"]):
                    L = [b for b in suites.get((o["place"], o["paire"]), ()) if b[0] > max(o["vu"], self._vu.get(o["id"], 0))]
                    b = next((b for b in L if o["sens"] * (o["prix"] - (b[3] if o["sens"] > 0 else b[2])) >= 0), None)
                    if b:
                        S["ordres"].remove(o)
                        self._entre(S, o, o["prix"], o["limite"], now if b is L[-1] else b[0] // 60 * 60 + 59)       # la suite de cette minute n'est pas jouée
                        change = True
                for p in list(S["pos"]):
                    L = [b for b in suites.get((p["place"], p["paire"]), ()) if b[0] > max(p["vu"], self._vu.get(p["id"], 0))]
                    if L and (r := issue(p, L)):
                        self._sort(S, p, r[1], r[2], r[0])
                        change = True
                if change:
                    self.db.kv_set(CLE, S)
                for x in S["pos"] + S["ordres"]:
                    if (x["place"], x["paire"]) in suites:
                        self._vu[x["id"]] = now
                ids = {x["id"] for x in S["pos"] + S["ordres"]}
                self._vu = {k: v for k, v in self._vu.items() if k in ids}
        finally:
            self._avance.release()

    # --- ce que la page montre ----------------------------------------------------------------------------------
    def compte(self) -> dict:
        S = self._etat()
        prix: dict = {}
        for k in {(p["place"], p["paire"]) for p in S["pos"] + S["ordres"]}:
            try:
                prix[k] = self.cours.ticker(*k)["prix"]
            except (SourceError, ValueError):
                pass
        P, latent = [], 0.0
        for p in S["pos"]:
            x = prix.get((p["place"], p["paire"]))
            gain = max(-p["marge"], p["sens"] * p["qte"] * (x - p["entree"])) if x else 0.0
            latent += gain
            P.append({**{k: p[k] for k in ("id", "place", "paire", "nom", "sens", "levier", "marge", "qte", "entree", "liq", "stop", "but")}, "t": _iso(p["t"]), "prix": x, "gain": gain})
        v, courbe = S["capital"], [[_iso(S["debut"]), S["capital"]]]
        for j in S["journal"]:
            v += j["gain"]
            courbe.append([_iso(j["a"]), round(v, 2)])
        G = [j["gain"] for j in S["journal"]]
        return {"capital": S["capital"], "valeur": S["solde"] + latent, "dispo": max(0.0, self._dispo(S)), "positions": P[::-1],
                "ordres": [{**{k: o[k] for k in ("id", "place", "paire", "nom", "sens", "levier", "marge", "stop", "but", "prix")}, "t": _iso(o["t"]), "cours": prix.get((o["place"], o["paire"]))} for o in S["ordres"][::-1]],
                "journal": [{**j, "de": _iso(j["de"]), "a": _iso(j["a"])} for j in S["journal"][::-1]], "courbe": courbe + [[_iso(time.time()), round(S["solde"] + latent, 2)]],
                "gagnes": sum(g > 0 for g in G), "perdus": sum(g <= 0 for g in G)}

    def marche(self, place: str, paire: str, unite: str, leger: bool = False, bot: bool = False) -> dict:
        """Tout l'écran en une demande. leger : seulement les dernières bougies."""
        if unite not in UNITES:
            raise ValueError("Réglage inconnu.")
        if not self.src.installed(place) and self.cours.lire == self.cours._lire:
            return {"source": False, "connue": place in self.src._st(), "compte": self.compte()}
        c, now, pas = self.cours.contrat(place, paire), int(time.time()), UNITES[unite][1]
        nb = 3 if leger else NB
        J = {"ticker": self._ex.submit(self.cours.ticker, place, paire), "carnet": self._ex.submit(self.cours.carnet, place, paire), "echanges": self._ex.submit(self.cours.echanges, place, paire),
             "bougies": self._ex.submit(self.cours.garde, f"bougies/{place}/{paire}/{unite}/{nb}", 1.5, lambda: self.cours.bougies(place, paire, unite, now - nb * pas, now))}
        if bot and self.src.installed("binance"):
            J["prix"] = self._ex.submit(self.cours.prix)
            self._ex.submit(self.cours.contrats, "binance")          # prêts pour l'ouverture d'une position du bot
        out: dict = {"source": True, "place": place, "paire": paire, "nom": c["nom"], "levier": c["levier"], "frais": c["frais"], "mmr": c["mmr"], "dec": c["dec"], "comptant": c["lieu"] == "comptant", "unite": unite}
        for k, f in J.items():
            try:
                out[k] = f.result()
            except SourceError:
                if k == "ticker":
                    raise
                out[k] = None
        if out["carnet"]:
            out["carnet"] = {k: v[:40] for k, v in out["carnet"].items()}
        out["compte"] = self.compte()
        return out
