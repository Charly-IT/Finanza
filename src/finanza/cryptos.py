"""Analyse des cryptos, sans IA : le risque de chacune, sa tendance, son parcours face au bitcoin. Calculée sur ce PC avec les cours de chaque jour.
Le risque est la seule mesure qui se soit vérifiée sur le passé (PASSE) : aucune note d'achat n'est donnée."""
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import crypto as cy
from .db import atomic
from .sources import SourceError

KEY = "cryptos_avis"
AGE = 6 * 3600                                                # une nouvelle lecture au plus toutes les six heures
SEUILS = ((60, "modere"), (100, "eleve"), (math.inf, "fort"))  # variations par an, en %, sur les 90 derniers jours
SANS = re.compile(r"\b(wrapped|bridged|staked|staking|restaked|gold|usd\w*|\w*usd|dollar|euro|tether|dai|treasury|buidl|heloc|overnight|fund|etf)\b", re.I)
YAHOO = {"SUI": "SUI20947", "UNI": "UNI7083", "TAO": "TAO22974", "PEPE": "PEPE24478", "TON": "TON11419", "APT": "APT21794"}      # sigles partagés : le code de Yahoo
SECOURS = 12                                                  # cryptos lues une à une sur CoinGecko quand Yahoo ne les connaît pas
# Les 50 cryptos les plus échangées chaque semaine, disparues comprises, de fin 2018 à fin 2026 : part de celles qui ont perdu 30 % ou plus dans le mois suivant
PASSE = {"de": 2018, "a": 2026, "perte": {"modere": 3, "eleve": 13, "fort": 26}, "hausse": {"suite": 44, "baisse": 47}}


def risque(vol) -> str | None:
    return None if vol is None else next(n for s, n in SEUILS if vol < s)


def creux(closes: list[float]) -> float | None:
    """Pire baisse depuis un sommet, en %, sur un an."""
    haut = bas = 0.0
    for c in closes[-365:]:
        haut = max(haut, c)
        bas = min(bas, c / haut - 1)
    return round(bas * 100, 1) if len(closes) > 30 else None


def gain(closes: list[float], jours: int) -> float | None:
    return round((closes[-1] / closes[-1 - jours] - 1) * 100, 1) if len(closes) > jours and closes[-1 - jours] > 0 else None


def etat(closes: list[float], btc: list[float] | None = None) -> dict:
    t, g = cy.trend(closes), gain(closes, 90)
    b = gain(btc, 90) if btc else None
    return {"state": t.get("state"), "vol": t.get("vol"), "risk": risque(t.get("vol")), "from_high": t.get("from_high"), "worst": creux(closes), "g90": g,
            "btc90": None if g is None or b is None else round(((1 + g / 100) / (1 + b / 100) - 1) * 100, 1), "days": len(closes)}


def stable(c: dict) -> bool:
    """Une monnaie stable, de l'or ou la copie d'une autre crypto : rien à analyser."""
    return bool(SANS.search(f"{c.get('name') or ''} {c.get('symbol') or ''}"))


class Cryptos:
    def __init__(self, db, src, ana, crypto):
        self.db, self.src, self.ana, self.crypto = db, src, ana, crypto
        self.job = self.error = None
        self.pause, self._tried, self._gate = 3.0, 0.0, threading.Lock()

    def _saved(self) -> dict:
        return self.db.kv_get(KEY, None) or {}

    def view(self) -> dict:
        """Ce qui est déjà calculé, tout de suite ; une lecture plus récente part à côté."""
        s = self._saved()
        if time.time() - (s.get("at") or 0) > AGE and time.time() - self._tried > 900 and self.src.installed("coingecko"):
            self.start()
        rows = s.get("rows") or []
        known = [r for r in rows if r.get("state")]
        alt = [r for r in known if r["id"] != "bitcoin" and r.get("btc90") is not None]
        return {"at": s.get("at"), "rows": rows, "btc": next((r for r in rows if r["id"] == "bitcoin"), None), "passe": PASSE, "job": bool(self.job), "error": self.error,
                "hausse": [sum(r["state"] == "hausse" for r in known), len(known)], "mieux": [sum(r["btc90"] > 0 for r in alt), len(alt)]}

    def one(self, cid: str, closes: list[float]) -> dict:
        """Le risque d'une crypto, pour sa fiche : le même que dans la liste quand elle y est."""
        r = next((r for r in self._saved().get("rows") or [] if r["id"] == cid), {})
        e = r if r.get("risk") else etat(closes)
        return {"risk": e["risk"], "worst": e["worst"], "btc90": r.get("btc90"), "lost": PASSE["perte"].get(e["risk"])}

    def start(self) -> None:
        with self._gate:
            if self.job:
                return
            self.job, self._tried = True, time.time()
        threading.Thread(target=self._safe, name="finanza-cryptos", daemon=True).start()

    def _safe(self) -> None:
        try:
            self.run()
            self.error = None
        except (SourceError, ValueError) as e:
            self.error = str(e)
        except Exception as e:                                # noqa: BLE001  une lecture en panne ne gêne pas le reste
            from . import support
            support.note("analyse des cryptos", e)
            self.error = "L'analyse s'est arrêtée. Elle reprendra toute seule."
        finally:
            self.job = None

    def _closes(self, coins: list[dict], cur: str) -> dict[str, list[float]]:
        """Clôtures en dollars. Le même sigle peut cacher une autre crypto : le cours du moment les départage."""
        out: dict[str, list[float]] = {}
        if self.src.installed("yahoo"):
            codes = {f"{YAHOO.get(c['symbol'], c['symbol'])}-USD": c for c in coins if re.fullmatch(r"[A-Z0-9]{1,10}", c["symbol"])}
            packs = [list(codes)[i:i + 20] for i in range(0, len(codes), 20)]

            def pack(p):
                try:
                    return self.ana.y.weekly(p, "1y", "1d")
                except SourceError:
                    return {}
            with ThreadPoolExecutor(3) as ex:
                for got in ex.map(pack, packs):
                    for t, closes in got.items():
                        c = codes.get(t)
                        if c and len(closes) >= 100 and abs(self.src.convert(closes[-1], "USD", cur) / c["price"] - 1) < 0.05:
                            out[c["id"]] = closes
        return out

    def _rest(self, coins: list[dict], out: dict[str, list[float]]) -> None:
        """Celles que Yahoo ne connaît pas, une à une."""
        for n, c in enumerate([c for c in coins if c["id"] not in out][:SECOURS]):
            time.sleep(self.pause if n else 0)
            for essai in range(2):                            # CoinGecko limite les demandes par minute : une pause, puis un dernier essai
                try:
                    out[c["id"]] = [p for _, p in self.src.coin_history(c["id"], "USD", 365)]
                    break
                except SourceError:
                    if essai:
                        return
                    time.sleep(self.pause * 20)

    def run(self) -> None:
        m, cur = self.crypto.market(), self.crypto._cur()
        coins = [c for c in m["coins"] if c.get("price") and not stable(c)]
        closes = self._closes(coins, cur)
        if "bitcoin" in closes and len(closes) >= len(coins) / 2:
            self._keep(coins, closes)                         # l'essentiel s'affiche tout de suite, le reste suit
        self._rest(coins, closes)
        if "bitcoin" not in closes or len(closes) < len(coins) / 2:
            raise SourceError("Les cours des cryptos ne répondent pas pour le moment. Réessaie plus tard.")
        self._keep(coins, closes)

    @atomic
    def _keep(self, coins: list[dict], closes: dict[str, list[float]]) -> None:
        rows, avant = [], {r["id"]: r for r in self._saved().get("rows") or []}
        for c in coins:
            if c["id"] not in closes and c["id"] in avant:    # pas relue cette fois : son dernier état connu
                rows.append(avant[c["id"]])
                continue
            e = etat(closes[c["id"]], closes["bitcoin"]) if c["id"] in closes else {}
            if e.get("risk") and (e["vol"] or 0) > 5:         # moins de 5 % par an : une monnaie stable au nom inattendu
                rows.append({**{k: c.get(k) for k in ("id", "symbol", "name", "rank", "on", "emis")}, **e, "btc90": None if c["id"] == "bitcoin" else e["btc90"]})
        self.db.kv_set(KEY, {"at": int(time.time()), "rows": rows})
