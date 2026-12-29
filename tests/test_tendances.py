"""Secteurs en tête et sélection d'ETF, sur des cours inventés."""
import collections
import datetime as dt
import types

from finanza.analyse import idees, tendances as td


def cours(pas, n=105, casse=None, apres=0.0):
    c = [100.0]
    for i in range(1, n):
        c.append(c[-1] * (1 + (apres if casse is not None and i >= casse else pas)))
    return c


def test_liste_des_secteurs():
    S, connus = td.secteurs(), idees.companies()
    assert len(S) > 40 and sum(map(len, S.values())) > 1400 and set(td.PROCHE) <= set(S)
    codes = [x[0] for l in S.values() for x in l]
    assert len(codes) == len(set(codes)) and set(codes) <= set(connus) and all(l and l == sorted(l, key=lambda x: -x[1]) for l in S.values())
    for i, z in enumerate(("EU", "US")):                                   # tout ETF proposé pour un secteur est lu chaque jour
        lus = {t for l in td.ETF[z].values() for t in l}
        assert all(v[i] is None or v[i] in lus for v in td.PROCHE.values())
    assert td.zone("CA") == "US" and td.zone("FR") == "EU" and td.PEA.search("ETF PEA Monde") and not td.PEA.search("PEAK ETF")


def test_indice_pese_par_la_taille():
    l = [["A", 90.0, None], ["B", 5.0, None], ["C", 5.0, None], ["NEUVE", 50.0, None]]
    c = {"A": cours(0.01), "B": cours(0), "C": cours(0), "NEUVE": cours(0.2, 20)}
    i = td.indice(l, c)
    assert len(i) == 105 and 2.3 < i[-1] / i[0] < 2.84                      # presque celui de A ; la nouvelle venue n'entre pas
    assert td.indice(l[:2], c) is None


def test_classement_et_garde():
    ind = {f"S{i:02}": cours(0.0005 * i) for i in range(30)}
    o = td.classe(ind)
    assert o[0] == "S29" and o[-1] == "S00"
    assert td.tient(o, []) == o[:5]
    assert set(td.tient(o, ["S18", "S17", "S29"])) == {"S29", "S18", "S28", "S27", "S26"}                 # 12e : reste ; 13e : sort


def test_tete_une_fois_par_mois():
    ind = {f"S{i:02}": cours(0.0005 * i) for i in range(30)}
    t = td.tete(ind, {}, "2026-03")
    assert t == {f"S{i}": "2025-04" for i in (29, 28, 27, 26, 25)}                                        # l'année passée est rejouée
    neuf = {**ind, "S00": cours(0.05)}
    assert td.tete(neuf, {"mois": "2026-03", "tete": t}, "2026-03") == t                                  # rien ne bouge en cours de mois
    u = td.tete({**neuf, "S25": cours(-0.01)}, {"mois": "2026-03", "tete": t}, "2026-04")
    assert u["S00"] == "2026-04" and "S25" not in u and u["S29"] == "2025-04"


def test_recherche_complete(tmp_path):
    from finanza.db import Database
    S, base = td.secteurs(), Database(tmp_path / "t.db")
    pas = {t: 0.0002 * i for i, l in enumerate(S.values()) for t, *_ in l}
    juges = []

    def avis(t):
        juges.append(t)
        f = t in td.ETF["EU"]["Monde"]
        return {"quote_type": "ETF" if f else "EQUITY", "name": f"{t} PEA", "decision": "Investir", "score": 70, "price": 1.0, "currency": "EUR", "figures": {"fees_pct": .2, "cagr_pct": 9.0, "cagr_years": 5}}
    ana = types.SimpleNamespace(src=types.SimpleNamespace(installed=lambda s: True), y=types.SimpleNamespace(weekly=lambda l: {t: cours(pas.get(t, 0.0)) for t in l}, fx=lambda a, b: 1.0, brut=lambda u: {}),
                                _watch=lambda: [], held=lambda a: [], _cached=lambda t: None, avis=avis)
    x = idees.Ideas(base, ana, types.SimpleNamespace(list=lambda: []), pause=0)
    assert x.sectors()["at"] is None and x.funds()["familles"] == []
    x.run()
    v, dernier = x.sectors(), list(S)[-1]
    assert v["tete"][0]["nom"] == dernier and len(v["tete"]) == 5 and v["tete"][0]["chefs"] and len(v["rang"]) >= 40 and v["solides"]
    assert [f["nom"] for f in x.funds()["familles"]] == ["Monde"] and x.funds()["familles"][0]["etf"][0]["pea"]
    e, l = x.state(), x.state()["liste"]
    assert len(l) == 20 and [r["rang"] for r in l] == list(range(1, 21)) and all(0 <= r[k] <= 100 for r in l for k in ("rentable", "cash", "elan"))
    assert max(collections.Counter(r["secteur"] for r in l).values()) <= 3 and not {r["secteur"] for r in l} & td.SANS_RENTABLES
    assert e["suivi"]["classement"]["idees"] == 20 and e["suivi"]["classement"]["gain"] is None and not e["suivi"]["lignes"]
    x.run()                                                                                                # le lendemain : même liste, rien d'inscrit deux fois
    assert [r["ticker"] for r in x.state()["liste"]] == [r["ticker"] for r in l] and x.state()["suivi"]["classement"]["idees"] == 20
    assert td.etudie({}, {}, dt.date(2026, 1, 1)) == {}                                                   # sans cours, le classement d'hier reste
