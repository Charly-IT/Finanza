"""Barre de recherche et analyse des cryptos, sur des données inventées."""
import math
import types

from finanza import cryptos as cr
from finanza.db import Database
from finanza.recherche import cherche
from finanza.sources import SourceError, issued


def serie(vol, pas=0.0, n=366):
    """Un jour en hausse, un jour en baisse : des variations régulières, autour d'une pente."""
    c = [100.0]
    for i in range(1, n):
        c.append(c[-1] * math.exp(pas + (vol if i % 2 else -vol) / math.sqrt(365)))
    return c


def base(tmp_path):
    return Database(tmp_path / "t.db")


def test_risque_et_creux():
    assert [cr.etat(serie(v))["risk"] for v in (.4, .8, 1.5)] == ["modere", "eleve", "fort"]
    assert cr.risque(None) is None and cr.risque(60) == "eleve"
    assert cr.creux([100.0] * 40 + [50.0, 80.0]) == -50.0 and cr.creux([1.0]) is None
    e = cr.etat(serie(.5, .002), serie(.4, .001))
    assert e["state"] == "hausse" and 8 < e["btc90"] < 11
    assert cr.etat([1.0, 2.0])["risk"] is None


def test_monnaies_stables_ecartees():
    assert all(cr.stable({"name": n, "symbol": s}) for n, s in (("Tether", "USDT"), ("USDC", "USDC"), ("Wrapped Bitcoin", "WBTC"), ("PAX Gold", "PAXG"), ("Lido Staked Ether", "STETH"), ("Overnight Swap Fund", "OSF")))
    assert not any(cr.stable({"name": n, "symbol": s}) for n, s in (("Bitcoin", "BTC"), ("Ethereum", "ETH"), ("Solana", "SOL"), ("Sui", "SUI")))
    assert issued({"circulating_supply": 50, "max_supply": 200}) == 25 and issued({"circulating_supply": 50}) is None and issued({"circulating_supply": 9, "total_supply": 9}) == 100


def test_lecture(tmp_path):
    db, S = base(tmp_path), {"BTC-USD": serie(.4), "ETH-USD": serie(.8, .002), "FAUX-USD": serie(.9)}
    coin = lambda i, s, p, r: {"id": i, "symbol": s, "name": i.title(), "price": p, "rank": r, "on": False, "emis": 90}     # noqa: E731
    l = [coin("bitcoin", "BTC", S["BTC-USD"][-1], 1), coin("ethereum", "ETH", S["ETH-USD"][-1], 2), coin("faux", "FAUX", 5.0, 3), coin("tether", "USDT", 1.0, 4)]
    lus = []

    def histoire(cid, cur, jours):
        lus.append(cid)
        return [("j", x) for x in serie(1.6)]
    src = types.SimpleNamespace(installed=lambda s: True, convert=lambda a, f, t: a, coin_history=histoire)
    ana = types.SimpleNamespace(y=types.SimpleNamespace(weekly=lambda p, r, s: {t: S[t] for t in p if t in S}))
    c = cr.Cryptos(db, src, ana, types.SimpleNamespace(market=lambda: {"coins": l}, _cur=lambda: "EUR"))
    c.pause = 0
    c.run()
    v = c.view()
    assert {r["id"]: r["risk"] for r in v["rows"]} == {"bitcoin": "modere", "ethereum": "eleve", "faux": "fort"} and lus == ["faux"]        # même sigle, autre cours : relu ailleurs
    assert v["btc"]["btc90"] is None and v["mieux"] == [1, 2] and v["hausse"][1] == 3 and not v["job"]
    assert c.one("ethereum", serie(.1))["lost"] == 13 and c.one("neuve", serie(.1))["risk"] == "modere"                # la fiche dit la même chose que la liste
    ana.y.weekly = lambda p, r, s: {}
    src.coin_history = lambda *a: (_ for _ in ()).throw(SourceError("limite"))
    c._safe()
    assert "répondent pas" in c.view()["error"] and len(c.view()["rows"]) == 3                                   # la lecture d'avant reste affichée


def test_recherche(tmp_path):
    db = base(tmp_path)
    db.kv_set("tx", [{"id": str(i), "date": f"2026-01-{i + 1:02}", "amount": -9.5, "label": "CB BOULANGERIE DU PORT"} for i in range(8)])
    db.kv_set("goals", [{"id": "g", "name": "Été en vélo"}])
    k = [{"id": "ethereum", "symbol": "ETH", "name": "Ethereum"}, {"id": "bitcoin", "symbol": "BTC", "name": "Bitcoin"}]
    a = [{"id": "x", "name": "Compte Éric", "institution": "Banque du Port", "type": "courant"}]
    r = cherche("boulang", db, a, k)
    assert r["nb"] == 8 and len(r["operations"]) == 6 and r["operations"][0]["date"] == "2026-01-08" and "label" not in r["operations"][0]
    assert cherche("ete", db, a, k)["objectifs"] == [{"name": "Été en vélo"}]
    assert cherche("ERIC", db, a, k)["comptes"][0]["id"] == "x" and cherche("eth", db, a, k)["cryptos"][0]["id"] == "ethereum"
    assert cherche("aapl", db, a, k)["titres"][0]["ticker"] == "AAPL" and "apple" in cherche("apple", db, a, k)["titres"][0]["name"].lower()
    assert not any(cherche("a", db, a, k).values())
