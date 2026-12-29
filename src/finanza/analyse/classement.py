"""Classement des grandes sociétés : très rentables, riches en cash pour leur prix, qui créent peu d'actions, et que la bourse suit déjà.

Chaque mesure est un rang parmi les grandes sociétés de la même région (10 milliards de dollars et plus, sans banques, assurances ni foncières).
Trois sociétés au plus par secteur, liste revue chaque trimestre. Règle choisie sur 2011-2018, puis essayée une seule fois sur 2019-2026 :
17,5 % par an contre 11,3 % pour l'ensemble de ces sociétés et 12,3 % pour un ETF Monde. Un écart trop faible pour écarter le hasard, et dû
pour l'essentiel à cinq actions : c'est une façon de trouver des sociétés à étudier, pas une promesse."""
from __future__ import annotations

import datetime as dt
import json
import time
import urllib.parse
from pathlib import Path
from typing import Optional

from . import tendances as td

KEY = "idees_comptes"               # comptes relus depuis la livraison, propres à ce PC
SUIVI = "idees_suivi"               # idées inscrites le jour où elles paraissent
LIST = Path(__file__).with_name("comptes.json")
CAP = 10.0                          # milliards de dollars
PLACES = {"US": 14, "EU": 6}        # sociétés retenues par région
PAR_SECTEUR = 3
POIDS = {"gpa": 1, "roa": 1, "cash": 2, "dilution": -.5, "actif": -.5, "mom": 2}
LOT, AGE = 60, 20                   # comptes relus par jour, et seulement après vingt jours
MONDE = "IWDA.AS"                   # ETF Monde qui sert de repère, en euros, dividendes réinvestis
ESSAI = {"debut": 2019, "fin": 2026, "classement": 17.5, "toutes": 11.3, "monde": 12.3}
DUREE = 365                         # une idée est suivie un an
SERIES = ("GrossProfit", "OperatingIncome", "FreeCashFlow", "TotalAssets", "OrdinarySharesNumber")
URL = "https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/"
TYPES = ",".join([f"annual{s}" for s in SERIES] + [f"trailing{s}" for s in SERIES[:3]])


# ================= Comptes =================
def adresse(ticker: str, jour: dt.date) -> str:
    fin = int(dt.datetime(jour.year, jour.month, jour.day, tzinfo=dt.timezone.utc).timestamp())
    return f"{URL}{urllib.parse.quote(ticker)}?type={TYPES}&period1={fin - 3 * 366 * 86400}&period2={fin}"


def mesures(d: dict, change, jour: dt.date) -> Optional[dict]:
    """Réponse de Yahoo → marge brute et résultat rapportés aux actifs, cash libre en milliards de dollars, évolution des actions et des actifs.
    change(devise) : dollars pour une unité."""
    s: dict[str, list] = {}
    for r in ((d or {}).get("timeseries") or {}).get("result") or []:
        nom = ((r.get("meta") or {}).get("type") or [""])[0]
        s[nom] = sorted((p["asOfDate"], v, p.get("currencyCode")) for p in r.get(nom) or []
                        if p and p.get("asOfDate") and (v := (p.get("reportedValue") or {}).get("raw")) is not None)
    vieux = (jour - dt.timedelta(days=550)).isoformat()
    der = lambda n: next((l[-1] for k in (f"trailing{n}", f"annual{n}") if (l := s.get(k)) and l[-1][0] > vieux), None)      # noqa: E731
    actif = der("TotalAssets")
    if not actif or actif[1] <= 0:
        return None

    def evolue(n: str) -> Optional[float]:
        l = s.get(f"annual{n}") or []
        return l[-1][1] / l[-2][1] - 1 if len(l) > 1 and l[-1][0] > vieux and l[-2][1] > 0 else None
    part = lambda x: round(x[1] / actif[1], 4) if x else None                                                             # noqa: E731
    fcf, dil, croit = der("FreeCashFlow"), evolue("OrdinarySharesNumber"), evolue("TotalAssets")
    return {"gpa": part(der("GrossProfit")), "roa": part(der("OperatingIncome")), "fcf": round(fcf[1] * change(fcf[2] or "USD") / 1e9, 3) if fcf else None,
            "dilution": round(dil, 4) if dil is not None and -.3 < dil < .6 else None,        # au-delà : division d'actions, pas une création
            "actif": round(croit, 4) if croit is not None else None}


def livres() -> dict[str, dict]:
    """Comptes livrés avec cette version : la première recherche n'attend pas."""
    d = json.loads(LIST.read_text(encoding="utf-8"))
    return {t: {**dict(zip(d["mesures"], v)), "le": d["le"]} for t, v in d["comptes"].items()}


def comptes(lus: dict) -> dict[str, dict]:
    base = livres()
    return {**base, **{t: c for t, c in lus.items() if t not in base or c["le"] > base[t]["le"]}}


def a_relire(C: dict[str, dict], codes, jour: dt.date) -> list[str]:
    """Les comptes les plus anciens d'abord, un petit lot par jour."""
    vieux = (jour - dt.timedelta(days=AGE)).isoformat()
    return sorted((t for t in codes if (C.get(t) or {}).get("le", "") < vieux), key=lambda t: ((C.get(t) or {}).get("le", ""), t))[:LOT]


# ================= Classement =================
def _rangs(v: dict[str, Optional[float]]) -> dict[str, float]:
    c = sorted((x, t) for t, x in v.items() if x is not None)
    return {t: .5 for t in v} | {t: i / max(1, len(c) - 1) for i, (_x, t) in enumerate(c)}


def note(region: dict[str, str], sigs: dict[str, dict], closes: dict[str, list[float]], C: dict[str, dict], jour: dt.date) -> dict[str, dict]:
    """Société → note et ses trois parts, de 0 à 100, parmi les grandes de sa région."""
    S = td.secteurs()
    le = dt.date.fromisoformat(td.date())
    recul = max(0, (jour - le).days // 7)
    M: dict[str, dict[str, dict]] = {}
    for nom, l in S.items():
        for t, cap, _r in l if nom not in td.SANS_RENTABLES else ():
            c = closes.get(t) or []
            if t not in sigs or t not in region or not cap or not c:
                continue
            cap = cap * c[-1] / c[max(0, len(c) - 1 - recul)]                                 # la taille du jour de la liste, remise au cours d'aujourd'hui
            x = C.get(t)
            if cap >= CAP and x:
                M.setdefault(region[t], {})[t] = {**x, "mom": sigs[t]["mom"], "cash": x["fcf"] / cap if x.get("fcf") is not None else None, "secteur": nom}
    out = {}
    for l in M.values():
        R = {m: _rangs({t: x.get(m) for t, x in l.items()}) for m in POIDS}
        bon = lambda m, t: R[m][t] if POIDS[m] > 0 else 1 - R[m][t]                           # noqa: E731
        for t, x in l.items():
            out[t] = {"note": round(sum(abs(p) * bon(m, t) for m, p in POIDS.items()) / sum(map(abs, POIDS.values())) * 100, 2), "secteur": x["secteur"],
                      "rentable": round((R["gpa"][t] + R["roa"][t]) * 50), "cash": round((2 * R["cash"][t] + .5 * bon("dilution", t) + .5 * bon("actif", t)) / 3 * 100),
                      "elan": round(R["mom"][t] * 100)}
    return out


def limite(codes: list[str], secteur, n: int, par: int = PAR_SECTEUR) -> list[str]:
    """Les n premiers, `par` au plus dans un même secteur : une mode ne remplit pas la liste."""
    out: list[str] = []
    vus: dict[str, int] = {}
    for t in codes:
        s = secteur(t)
        if len(out) < n and (not s or vus.get(s, 0) < par):
            out.append(t)
            vus[s] = vus.get(s, 0) + 1
    return out


def meilleures(N: dict[str, dict], region: dict[str, str], fois: int = 1) -> list[str]:
    """La liste, de la mieux à la moins bien notée : une part fixe par région, trois sociétés au plus par secteur. fois : autant de fois plus longue, pour choisir quoi analyser."""
    out: list[str] = []
    places, vus = {r: n * fois for r, n in PLACES.items()}, {}
    for t in sorted(N, key=lambda t: (-N[t]["note"], t)):
        r, s = region.get(t), N[t]["secteur"]
        if places.get(r, 0) > 0 and vus.get(s, 0) < PAR_SECTEUR * fois:
            out.append(t)
            places[r], vus[s] = places[r] - 1, vus.get(s, 0) + 1
    return out


def trimestre(jour: dt.date) -> str:
    """Mois de la dernière revue : février, mai, août, novembre, une fois les comptes publiés, comme dans l'essai."""
    m = jour.year * 12 + jour.month - 1 - (1 if jour.day < 20 else 0)
    m -= (m % 12 - 1) % 3
    return f"{m // 12}-{m % 12 + 1:02}"


# ================= Suivi =================
def suit(suivi: list[dict], groupes: dict[str, list[str]], closes: dict[str, list[float]], infos: dict[str, dict], change, jour: dt.date) -> list[dict]:
    """Inscrit les nouvelles idées et met à jour les autres, face à l'ETF Monde sur les mêmes jours.
    change(devise) : euros pour une unité ; vide si le cours manque. Une idée garde son résultat au bout d'un an."""
    monde = closes.get(MONDE) or []
    if not monde:
        return suivi
    out = []
    for x in suivi:
        age, c = (jour - dt.date.fromisoformat(x["d"])).days, closes.get(x["t"]) or []
        if not x.get("fini") and c and (ch := change(x["c"])):
            recul = min(len(c), age // 7 + 1)
            p = x["p"] if .67 < c[-recul] / x["p"] < 1.5 else c[-recul]                       # action divisée depuis : le cours d'alors, remis à l'échelle
            x = {**x, "g": round((c[-1] * ch / (p * x["x"]) - 1) * 100, 2), "m": round((monde[-1] / x["w"] - 1) * 100, 2), "fini": age >= DUREE}
        out.append(x)
    ouvertes = {(x["k"], x["t"]) for x in out if not x.get("fini")}
    for k, l in groupes.items():
        for t in l:
            i, c = infos.get(t) or {}, closes.get(t)
            if (k, t) not in ouvertes and c and i.get("currency") and (ch := change(i["currency"])):
                out.append({"k": k, "t": t, "n": i.get("name") or t, "d": jour.isoformat(), "c": i["currency"], "p": c[-1], "x": ch, "w": monde[-1], "g": 0.0, "m": 0.0})
    return out


def bilan(suivi: list[dict], jour: dt.date) -> dict:
    """Moyennes par liste, sur les idées d'au moins une semaine."""
    def un(k: str) -> dict:
        tout = [x for x in suivi if x["k"] == k]
        l = [x for x in tout if (jour - dt.date.fromisoformat(x["d"])).days >= 7]
        moy = lambda c: round(sum(x[c] for x in l) / len(l), 1) if l else None               # noqa: E731
        return {"idees": len(tout), "gain": moy("g"), "monde": moy("m"), "devant": sum(1 for x in l if x["g"] > x["m"]), "jugees": len(l)}
    return {"depuis": min((x["d"] for x in suivi), default=None), "classement": un("classement"), "investir": un("investir"),
            "lignes": [{"ticker": x["t"], "name": x["n"], "le": x["d"], "gain": x["g"], "monde": x["m"], "liste": x["k"]}
                       for x in sorted((x for x in suivi if (jour - dt.date.fromisoformat(x["d"])).days >= 7), key=lambda x: (-dt.date.fromisoformat(x["d"]).toordinal(), -(x["g"] - x["m"]), x["t"]))[:40]]}


def lit(yahoo, codes: list[str], change, jour: dt.date, pause: float, paquet: int = 3) -> dict[str, dict]:
    """Relit les comptes de quelques sociétés, par petits paquets. Une société sans comptes est datée quand même : elle n'est pas redemandée demain."""
    from concurrent.futures import ThreadPoolExecutor

    from ..sources import SourceError, Unreachable
    le = jour.isoformat()

    def un(t: str):
        try:
            return {**(mesures(yahoo.brut(adresse(t, jour)), change, jour) or {}), "le": le}
        except Unreachable:
            return None
        except (SourceError, ValueError, KeyError, TypeError):
            return {"le": le}
    out = {}
    with ThreadPoolExecutor(paquet) as ex:
        for i in range(0, len(codes), paquet):
            got = dict(zip(codes[i:i + paquet], ex.map(un, codes[i:i + paquet])))
            out.update({t: c for t, c in got.items() if c})
            if not any(got.values()):                                                          # Yahoo ne répond plus : on reprendra demain
                break
            time.sleep(pause)
    return out
