"""Classement des grandes sociétés, suivi des idées et ETF comparés entre eux (données inventées, aucun appel au réseau)."""
import datetime as dt

import pytest

from finanza.analyse import classement as cl
from finanza.analyse import tendances as td
from finanza.analyse.avis import judge
from finanza.analyse.fonds import judge_fund
from finanza.analyse.models import Fundamentals, Prices, YearData

JOUR = dt.date(2026, 12, 29)


def _serie(nom, *pts, devise="EUR"):
    return {"meta": {"type": [nom]}, nom: [{"asOfDate": d, "currencyCode": devise, "reportedValue": {"raw": v}} for d, v in pts] + [None]}


def _rep(*series):
    return {"timeseries": {"result": list(series)}}


def test_mesures_tirees_des_comptes():
    d = _rep(_serie("annualTotalAssets", ("2025-12-31", 200e9), ("2024-12-31", 160e9)), _serie("annualGrossProfit", ("2025-12-31", 80e9)), _serie("trailingGrossProfit", ("2026-09-30", 100e9)),
             _serie("annualOperatingIncome", ("2025-12-31", 40e9)), _serie("annualFreeCashFlow", ("2025-12-31", 10e9)), _serie("annualOrdinarySharesNumber", ("2024-12-31", 100), ("2025-12-31", 98)))
    m = cl.mesures(d, lambda c: {"EUR": 1.2}[c], JOUR)
    assert m == {"gpa": .5, "roa": .2, "fcf": 12.0, "dilution": -.02, "actif": .25}                       # douze derniers mois d'abord, cash en dollars
    division = _rep(_serie("annualTotalAssets", ("2025-12-31", 1)), _serie("annualOrdinarySharesNumber", ("2024-12-31", 100), ("2025-12-31", 1000)))
    assert cl.mesures(division, lambda c: 1, JOUR)["dilution"] is None
    assert cl.mesures(_rep(_serie("annualTotalAssets", ("2023-12-31", 1))), lambda c: 1, JOUR) is None    # comptes trop vieux
    assert cl.mesures({}, lambda c: 1, JOUR) is None


def test_comptes_livres_et_relus():
    L = cl.livres()
    assert len(L) > 900 and {"AAPL", "MSFT", "MC.PA"} <= set(L) and set(L["AAPL"]) == {"gpa", "roa", "fcf", "dilution", "actif", "le"}
    neuf, vieux = {**L["AAPL"], "le": "2099-01-01", "gpa": .9}, {**L["AAPL"], "le": "2000-01-01", "gpa": .1}
    assert cl.comptes({"AAPL": neuf})["AAPL"]["gpa"] == .9 and cl.comptes({"AAPL": vieux})["AAPL"]["gpa"] == L["AAPL"]["gpa"]
    C = {"A": {"le": "2026-01-01"}, "B": {"le": "2025-01-01"}, "C": {"le": "2026-12-20"}}
    assert cl.a_relire(C, ["A", "B", "C"], JOUR) == ["B", "A"]
    assert len(cl.a_relire({f"S{i}": {"le": "2020-01-01"} for i in range(500)}, [f"S{i}" for i in range(500)], JOUR)) == cl.LOT


def test_les_meilleures_passent_devant(monkeypatch):
    monkeypatch.setattr(td, "secteurs", lambda: {"Logiciels": [[f"L{i}", 50.0, None] for i in range(30)], "Boissons et tabac": [[f"B{i}", 50.0, None] for i in range(30)],
                                                 "Banques": [["BANK", 900.0, None]], "Restaurants": [["PETITE", 2.0, None]]})
    monkeypatch.setattr(td, "date", lambda: JOUR.isoformat())
    region = {t: "US" for l in td.secteurs().values() for t, *_ in l}
    C = {t: {"gpa": .1 + i / 100, "roa": i / 100, "fcf": i / 10, "dilution": -i / 1000, "actif": 0.0, "le": "2026-12-01"} for i, t in enumerate(region)}
    N = cl.note(region, {t: {"mom": .1} for t in region}, {t: [1.0, 1.0] for t in region}, C, JOUR)
    assert "BANK" not in N and "PETITE" not in N and len(N) == 60                                          # ni banque, ni société trop petite
    assert N["B29"]["note"] > N["L0"]["note"] and N["B29"]["rentable"] > 90 and N["L0"]["cash"] < 30
    l = cl.meilleures(N, region)
    assert l[:3] == ["B29", "B28", "B27"] and sum(t[0] == "B" for t in l) == 3 and sum(t[0] == "L" for t in l) == 3   # trois au plus par secteur
    assert len(cl.meilleures(N, region, 2)) == 12


def test_revue_chaque_trimestre():
    assert [cl.trimestre(dt.date(*d)) for d in ((2026, 12, 29), (2026, 11, 20), (2026, 11, 19), (2027, 2, 19), (2027, 2, 20), (2027, 1, 5), (2026, 8, 31))] == \
        ["2026-11", "2026-11", "2026-08", "2026-11", "2027-02", "2026-11", "2026-08"]


def test_suivi_face_a_l_etf_monde():
    infos = {"AAA": {"currency": "USD", "name": "Alpha"}, "BBB": {"currency": "XXX"}}
    un = lambda c: {"USD": .8, "EUR": 1.0}.get(c)                                                          # noqa: E731
    s = cl.suit([], {"classement": ["AAA", "BBB"], "investir": ["AAA"]}, {"AAA": [90.0, 100.0], "BBB": [1.0], cl.MONDE: [100.0]}, infos, un, JOUR)
    assert [(x["k"], x["t"]) for x in s] == [("classement", "AAA"), ("investir", "AAA")]                  # sans cours de sa devise, une idée n'est pas inscrite
    assert cl.bilan(s, JOUR)["classement"] == {"idees": 1, "gain": None, "monde": None, "devant": 0, "jugees": 0}
    plus = JOUR + dt.timedelta(days=28)
    v = cl.suit(s, {"classement": ["AAA"]}, {"AAA": [100.0, 105, 110, 115, 120.0], cl.MONDE: [104.0]}, infos, lambda c: .88, plus)
    assert len(v) == 2 and v[0]["g"] == pytest.approx(32) and v[0]["m"] == pytest.approx(4)                # le dollar compte aussi
    b = cl.bilan(v, plus)
    assert b["classement"]["devant"] == 1 and b["lignes"][0]["gain"] == pytest.approx(32) and len(b["lignes"]) == 2
    d = cl.suit(s, {}, {"AAA": [10.0, 10.5, 11, 11.5, 12.0], cl.MONDE: [104.0]}, infos, un, plus)
    assert d[0]["g"] == pytest.approx(20)                                                                  # action divisée par dix entre-temps
    f = cl.suit(s, {}, {"AAA": [100.0] * 60, cl.MONDE: [100.0]}, infos, un, JOUR + dt.timedelta(days=365))
    assert f[0]["fini"] and cl.suit(f, {}, {"AAA": [500.0] * 60, cl.MONDE: [100.0]}, infos, un, JOUR + dt.timedelta(days=400))[0]["g"] == f[0]["g"]
    assert cl.suit(s, {"classement": ["AAA"]}, {}, infos, un, plus) == s                                   # sans l'ETF Monde, rien ne bouge


def _cours(pas, n=1300):
    c = [100 * (1 + pas) ** i for i in range(n)]
    d = [(dt.date(2021, 6, 1) + dt.timedelta(days=round(i * 365 / 252))).isoformat() for i in range(n)]
    return Prices(dates=d, high=c, low=c, close=c)


def test_etf_thematique_plus_exigeant():
    lent, vite, monde = _cours(.0002), _cours(.0006), _cours(.0004)
    large, theme = (judge_fund("ETF", "Fonds", lent, monde, fees=.002, genre=g) for g in (None, "theme"))
    assert theme["score"] < large["score"] and theme["decision"] != "Investir" and any("ETF Monde" in w for w in theme["waits"]) and not large["waits"]
    assert not judge_fund("ETF", "Fonds", vite, monde, fees=.002, genre="secteur")["waits"]
    assert td.genre("NUKL.DE") == "theme" and td.genre("xlk") == "secteur" and td.genre("IWDA.AS") is None


def test_gain_par_an_malgre_un_jour_ferie():
    from finanza.analyse.fonds import _cagr
    fin = dt.date(2026, 12, 28)
    j = lambda ecart: [(fin - dt.timedelta(days=1826 - ecart)).isoformat(), fin.isoformat()]              # noqa: E731
    assert _cagr([100.0, 200.0], j(1), 5) == pytest.approx(2 ** .2 - 1) and _cagr([100.0, 200.0], j(40), 5) is None


def test_etf_compares_entre_eux():
    e = lambda t, f, g, d="Investir": {"ticker": t, "name": t, "decision": d, "score": 80, "fees_pct": f, "cagr_pct": g, "world_pct": 10.0, "drawdown_pct": -20.0}      # noqa: E731
    v = td.vue_etf({"etf": [e("IWDA.AS", .2, 9.9), e("WPEA.PA", .12, 9.9), e("VWCE.DE", .05, 9.9, "Attendre"), e("CSPX.AS", .07, 13.0), e("NUKL.DE", .55, 4.0, "Attendre")]}, "FR")
    assert [x["ticker"] for x in v["familles"][0]["etf"]] == ["WPEA.PA", "IWDA.AS", "VWCE.DE"]             # le moins cher devant, à avis égal
    assert v["monde"]["ticker"] == "WPEA.PA" and (v["monde"]["devant"], v["monde"]["compares"]) == (1, 2) and v["familles"][-1]["nom"] == "Thématiques"
    assert td.vue_etf({}, "FR")["monde"] is None


def test_avis_cash_et_actions_creees():
    def note(cash, parts, secteur="Technology"):
        y = [YearData(year=f"{2026 - i}-12", revenue=1e10, operating_income=2e9, net_income=1.5e9, total_assets=2e10, fcf=cash, shares=parts if i == 0 else 100.0) for i in range(4)]
        a = judge(Fundamentals("T", sector=secteur, price=100.0, market_cap=5e10, years=y), _cours(.0004), _cours(.0004), {"grade": "solide"}, {})
        return {l["key"]: l for p in a["pillars"] for l in p["lines"] if l.get("key") in ("cash_yield", "dilution")}
    riche, pauvre = note(4e9, 95.0), note(2e8, 112.0)
    assert riche["cash_yield"]["s"] == 1 and riche["dilution"]["s"] == 1 and pauvre["cash_yield"]["s"] == -1 and pauvre["dilution"]["s"] == -1
    assert "cash_yield" not in note(4e9, 95.0, "Financial Services") and "dilution" not in note(4e9, 1000.0)
