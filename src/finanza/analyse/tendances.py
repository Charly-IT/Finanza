"""Secteurs en tête, grandes sociétés très rentables et sélection d'ETF. Tout est calculé, sans IA.

Un secteur = ses sociétés cotées, pesées par leur taille (secteurs.json). Chaque mois, les secteurs sont classés sur 3, 6 et 12 mois ;
les cinq premiers sont « en tête », et un secteur y reste tant qu'il est dans les douze premiers. Règle choisie sur 1930-1989, puis essayée
une seule fois sur 1990-2026 : 13,7 % par an contre 10,9 % pour le marché américain, un écart trop faible pour écarter le hasard.
C'est donc une information, pas une promesse."""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Optional

KEY = "tendances"                   # résultat propre à ce PC, comme les idées
LIST = Path(__file__).with_name("secteurs.json")
N, GARDE, MIN = 5, 12, 3            # secteurs en tête, rang jusqu'où ils y restent, sociétés qu'il faut pour juger un secteur
DUREES = (13, 26, 52)               # 3, 6 et 12 mois, en semaines
CHEFS, SOLIDES, RENTABLE = 4, 12, 0.30
PASSE = {"debut": 1990, "fin": 2026, "secteurs": 13.7, "marche": 10.9, "depuis2010": [15.3, 14.0], "rentables": [12.6, 10.9]}

# ETF comparés, par famille. Noms, frais et cours viennent de Yahoo : rien n'est recopié ici
ETF = {
    "EU": {"Monde": ["WPEA.PA", "DCAM.PA", "IWDA.AS", "VWCE.DE"], "États-Unis": ["PSP5.PA", "CSPX.AS", "PANX.PA", "CNDX.AS"], "Europe": ["MEUD.PA", "IMAE.AS"],
           "Pays émergents": ["PAEEM.PA", "IS3N.DE"], "Petites sociétés et styles": ["IUSN.DE", "IWQU.L", "IWVL.L", "IWMO.L"],
           "Secteurs": ["QDVE.DE", "IU5C.DE", "QDVG.DE", "QDVH.DE", "EXV1.DE", "EXH5.DE", "2B7C.DE", "QDVK.DE", "EXV5.DE", "EXV9.DE",
                        "2B7D.DE", "QDVF.DE", "2B7A.DE", "2B7B.DE", "IQQ6.DE"],
           "Thématiques": ["VVSM.DE", "L0CK.DE", "2B70.DE", "DFEN.DE", "G2X.DE", "4COP.DE", "NUKL.DE", "IQQQ.DE"]},
    "US": {"Monde": ["VT"], "États-Unis": ["VOO", "QQQM"], "Europe": ["VGK"], "Pays émergents": ["IEMG"], "Petites sociétés et styles": ["VTWO", "AVUV"],
           "Secteurs": ["XLK", "XLC", "XLV", "XLF", "XLI", "XLY", "XLP", "XLE", "XLU", "XLB",
                        "XLRE", "GLDM"],
           "Thématiques": ["SMH", "IGV", "CIBR", "IBB", "IHI", "KBE", "KIE", "ITA", "JETS", "XHB", "XOP", "OIH", "GDX", "COPX", "URA"]},
}
# ETF le plus proche de chaque secteur (Europe, États-Unis). Absent : aucun ne lui ressemble assez
PROCHE = {
    "Semi-conducteurs": ("VVSM.DE", "SMH"), "Logiciels": ("QDVE.DE", "IGV"), "Matériel informatique": ("QDVE.DE", "XLK"), "Électronique": (None, "XLK"),
    "Services informatiques": ("QDVE.DE", "XLK"), "Internet": ("IU5C.DE", "XLC"), "Commerce en ligne": ("QDVK.DE", "XLY"), "Télécoms": (None, "XLC"),
    "Médias et jeux vidéo": ("IU5C.DE", "XLC"), "Banques": ("EXV1.DE", "KBE"), "Assurance": ("EXH5.DE", "KIE"), "Gestion et bourses": ("QDVH.DE", "XLF"),
    "Paiement et crédit": ("QDVH.DE", "XLF"), "Laboratoires": ("QDVG.DE", "XLV"), "Biotechnologies": ("2B70.DE", "IBB"), "Matériel médical": ("QDVG.DE", "IHI"),
    "Services de santé": ("QDVG.DE", "XLV"), "Défense et aéronautique": ("DFEN.DE", "ITA"), "Compagnies aériennes": (None, "JETS"), "Machines et équipements": ("2B7C.DE", "XLI"),
    "Équipement électrique": ("2B7C.DE", "XLI"), "Logement et maison": (None, "XHB"), "Transport et logistique": ("2B7C.DE", "XLI"), "Services aux entreprises": ("2B7C.DE", "XLI"),
    "Eau et déchets": ("IQQQ.DE", None), "Automobile": ("EXV5.DE", "XLY"), "Magasins spécialisés": ("QDVK.DE", "XLY"), "Restaurants": ("QDVK.DE", "XLY"),
    "Voyages et loisirs": ("EXV9.DE", "XLY"), "Grande distribution": ("2B7D.DE", "XLP"), "Alimentation": ("2B7D.DE", "XLP"), "Boissons et tabac": ("2B7D.DE", "XLP"),
    "Hygiène et beauté": ("2B7D.DE", "XLP"), "Pétrole et gaz": ("QDVF.DE", "XLE"), "Services pétroliers": ("QDVF.DE", "OIH"), "Oléoducs et gazoducs": (None, "XLE"),
    "Mines et métaux": ("4COP.DE", "COPX"), "Or et métaux précieux": ("G2X.DE", "GDX"), "Chimie": ("2B7B.DE", "XLB"), "Emballage, papier et bois": ("2B7B.DE", "XLB"),
    "Électricité et gaz": ("2B7A.DE", "XLU"), "Immobilier": ("IQQ6.DE", "XLRE"),
}
PEA = re.compile(r"\bPEA\b")
SANS_RENTABLES = {"Banques", "Assurance", "Gestion et bourses", "Paiement et crédit", "Immobilier"}      # leur rentabilité ne se compare pas à celle des autres


def secteurs() -> dict[str, list]:
    """Secteur → [code, taille en milliards de dollars, rentabilité], de la plus grande à la plus petite."""
    return json.loads(LIST.read_text(encoding="utf-8"))["secteurs"]


def date() -> str:
    """Jour où les tailles ont été lues."""
    return json.loads(LIST.read_text(encoding="utf-8"))["le"]


def genre(ticker: str) -> Optional[str]:
    """« theme » ou « secteur » pour un ETF qui ne couvre qu'une partie du marché."""
    return next((g for l in ETF.values() for f, g in (("Thématiques", "theme"), ("Secteurs", "secteur")) if ticker.upper() in l[f]), None)


def zone(country: Optional[str]) -> str:
    return "US" if country in ("US", "CA") else "EU"


def indice(lignes: list, closes: dict[str, list[float]]) -> Optional[list[float]]:
    """Cours d'un secteur, semaine par semaine : ses sociétés au poids de leur taille."""
    long = [(cap, c) for t, cap, _r in lignes if cap and len(c := closes.get(t) or []) > DUREES[-1]]
    if len(long) < MIN:
        return None
    n = sorted((len(c) for _p, c in long), reverse=True)[len(long) // 2]                       # une société cotée depuis peu ne raccourcit pas tout le secteur
    gros = [(cap, c) for cap, c in long if len(c) >= n]
    return [sum(cap * c[i - n] / c[-1] for cap, c in gros) for i in range(n)] if len(gros) >= MIN else None


def classe(ind: dict[str, list[float]], recul: int = 0) -> list[str]:
    """Secteurs du plus fort au plus faible : rang moyen sur 3, 6 et 12 mois, `recul` semaines plus tôt."""
    bons = {s: c for s, c in ind.items() if len(c) - 1 - recul >= DUREES[-1]}
    note = dict.fromkeys(bons, 0)
    for d in DUREES:
        gain = {s: c[-1 - recul] / c[-1 - recul - d] for s, c in bons.items()}
        for i, s in enumerate(sorted(gain, key=lambda s: (gain[s], s))):
            note[s] += i
    return sorted(note, key=lambda s: (-note[s], s))


def tient(ordre: list[str], avant: list[str]) -> list[str]:
    """Ceux qui étaient en tête y restent tant qu'ils sont dans les douze premiers ; les meilleurs prennent les places libres."""
    garde = [s for s in ordre[:GARDE] if s in avant][:N]
    return garde + [s for s in ordre if s not in garde][:N - len(garde)]


def _mois(m: str, k: int) -> str:
    a = int(m[:4]) * 12 + int(m[5:7]) - 1 - k
    return f"{a // 12}-{a % 12 + 1:02}"


def tete(ind: dict[str, list[float]], avant: dict, mois: str) -> dict[str, str]:
    """Secteurs en tête → mois depuis lequel ils y sont. Revu une fois par mois ; la première fois, l'année passée est rejouée."""
    if avant.get("mois") == mois and all(s in ind for s in avant.get("tete") or {}) and avant.get("tete"):
        return avant["tete"]
    if avant.get("tete"):
        l = tient(classe(ind), list(avant["tete"]))
        return {s: avant["tete"].get(s, mois) for s in l}
    out: dict[str, str] = {}
    for k in range(11, -1, -1):
        if ordre := classe(ind, round(k * 52 / 12)):
            out = {s: out.get(s, _mois(mois, k)) for s in tient(ordre, list(out))}
    return out


def solides(S: dict[str, list]) -> list[str]:
    """Les plus grandes sociétés parmi les très rentables."""
    l = [x for s, L in S.items() if s not in SANS_RENTABLES for x in L if x[2] is not None and x[2] >= RENTABLE]
    return [x[0] for x in sorted(l, key=lambda x: -x[1])[:SOLIDES]]


def etudie(closes: dict[str, list[float]], avant: dict, jour: Optional[dt.date] = None) -> dict:
    """Tout ce que la page montre, sauf les avis."""
    S = secteurs()
    ind = {s: i for s, L in S.items() if (i := indice(L, closes))}
    if len(ind) < 20:                                                                          # trop peu de cours : le classement d'hier vaut mieux
        return {}
    mois = (jour or dt.date.today()).strftime("%Y-%m")
    t = tete(ind, avant, mois)
    rang = [{"nom": s, "gains": [round((ind[s][-1] / ind[s][-1 - d] - 1) * 100, 1) for d in DUREES], "mini": [round(x, 1) for x in ind[s][-DUREES[-1] - 1::4]]} for s in classe(ind)]
    return {"mois": mois, "tete": t, "rang": rang, "chefs": {s: [x[0] for x in S[s] if closes.get(x[0])][:CHEFS] for s in t}, "solides": solides(S)}


def a_juger(e: dict) -> list[str]:
    return list(dict.fromkeys([t for l in (e.get("chefs") or {}).values() for t in l] + (e.get("solides") or [])))


def vue(e: dict, avis: dict[str, dict], country: Optional[str]) -> dict:
    """La page Secteurs : le classement, avec l'avis de Finanza sur chaque société citée."""
    i, etf = 0 if zone(country) == "EU" else 1, {x["ticker"]: x for x in e.get("etf") or []}
    par = {r["nom"]: r for r in e.get("rang") or []}
    return {"at": e.get("at"), "rang": e.get("rang") or [], "passe": PASSE, "solides": [avis[t] for t in e.get("solides") or [] if t in avis],
            "tete": [{**par[s], "depuis": m, "chefs": [avis[t] for t in e["chefs"].get(s, []) if t in avis], "etf": etf.get(PROCHE.get(s, (None, None))[i])}
                     for s in sorted(e.get("tete") or {}, key=lambda s: list(par).index(s) if s in par else 99) if (m := e["tete"][s]) and s in par]}


def vue_etf(e: dict, country: Optional[str]) -> dict:
    """La page ETF : l'ETF Monde qui sert de repère, puis chaque famille, ses ETF classés entre eux."""
    etf, Z = {x["ticker"]: x for x in e.get("etf") or []}, ETF[zone(country)]
    dans = lambda f: [etf[t] for t in Z[f] if t in etf]                                        # noqa: E731
    monde = max(range_etf(dans("Monde")), key=lambda x: (x.get("cagr_years") or 0, x.get("fees_pct") is not None), default=None)      # le plus long passé, frais connus
    autres = [x for f in Z if f != "Monde" for x in dans(f) if x.get("cagr_pct") is not None and x.get("world_pct") is not None]
    return {"at": e.get("at"), "familles": [{"nom": f, "etf": l} for f in Z if (l := range_etf(dans(f)))],
            "monde": monde and {**monde, "devant": sum(1 for x in autres if x["cagr_pct"] > x["world_pct"]), "compares": len(autres)}}


def range_etf(l: list[dict]) -> list[dict]:
    """ETF d'une même famille, comparés entre eux : les frais comptent double (c'est ce qui prédit le mieux la suite), puis le gain par an et la pire baisse."""
    def rang(k: str, sens: int) -> dict[str, float]:
        c = sorted({x[k] for x in l if x.get(k) is not None}, key=lambda v: sens * v)
        return {x["ticker"]: (c.index(x[k]) / (len(c) - 1) if len(c) > 1 else .5) if x.get(k) is not None else .5 for x in l}
    frais, gain, chute = rang("fees_pct", -1), rang("cagr_pct", 1), rang("drawdown_pct", 1)
    n = {t: 2 * frais[t] + gain[t] + chute[t] for t in frais}
    return sorted(l, key=lambda x: ({"Investir": 0, "Attendre": 1}.get(x["decision"], 2), -n[x["ticker"]], x["ticker"]))
