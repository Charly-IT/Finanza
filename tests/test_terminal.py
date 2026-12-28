"""Terminal crypto : ordres fictifs exécutés sur un carnet inventé ; stop, objectif, liquidation, limite, rattrapage, refus."""
import pytest
from fastapi.testclient import TestClient

from finanza import terminal as tm
from finanza.api import create_app
from finanza.db import Database
from finanza.sources import SourceError

T0 = 1_800_000_000 // 60 * 60


class Marche:
    """Une place inventée : un carnet, un cours, et des minutes écrites à l'avance."""

    def __init__(self):
        self.prix, self.minutes, self.panne = 100.0, {}, False

    def __call__(self, place, chemin):
        if self.panne:
            raise SourceError("Service injoignable. Réessaie plus tard.")
        if chemin == "detail":
            return [{"symbol": "ZUT_USDT", "baseCoin": "ZUT", "quoteCoin": "USDT", "state": 0, "contractSize": 0.1, "maxLeverage": 50, "takerFeeRate": 0.001, "makerFeeRate": 0.0, "maintenanceMarginRate": 0.005, "priceScale": 2}]
        if chemin.startswith("ticker?"):
            return {"symbol": "ZUT_USDT", "lastPrice": self.prix, "riseFallRate": 0.01}
        if chemin == "ticker":
            return [{"symbol": "ZUT_USDT", "lastPrice": self.prix, "riseFallRate": 0.01, "amount24": 5}]
        if chemin.startswith("depth"):
            return {"asks": [[self.prix + 1, 100, 1], [self.prix + 2, 1000, 1]], "bids": [[self.prix - 1, 100, 1], [self.prix - 2, 1000, 1]]}
        if chemin.startswith("deals"):
            return [{"p": self.prix, "v": 3, "T": 2, "t": T0 * 1000}]
        if chemin.startswith("kline"):
            q = dict(x.split("=") for x in chemin.split("?")[1].split("&"))
            L = [(t, *b) for t, b in sorted(self.minutes.items()) if int(q["start"]) <= t <= int(q["end"])]
            return {k: [x[i] for x in L] for i, k in enumerate(("time", "open", "high", "low", "close"))} | {"amount": [1] * len(L)}
        raise ValueError("Contrat inconnu.") if place == "comptant" else AssertionError(chemin)


@pytest.fixture()
def t(tmp_path, monkeypatch):
    m, h = Marche(), [T0 + 30]
    monkeypatch.setattr(tm.time, "time", lambda: h[0])
    x = tm.Terminal(Database(tmp_path / "f.db"), None, m)
    monkeypatch.setattr(x.cours, "garde", lambda cle, duree, fn: fn())
    x.m, x.h = m, h
    return x


def ordre(t, **k):
    return t.ordre({"paire": "ZUTUSDT", "sens": "achat", "marge": 100, "levier": 5, **k})


def test_achat_prend_le_carnet_et_paie_les_frais(t):
    r = ordre(t, marge="100", levier=5)                        # 500 $ : 10 à 101 $... le premier niveau suffit
    assert r == {"pris": True, "prix": pytest.approx(101)}
    c = t.compte()
    p = c["positions"][0]
    assert p["qte"] == pytest.approx(500 / 101) and p["liq"] == pytest.approx(101 * (1 - 1 / 5 + 0.005))
    assert c["dispo"] == pytest.approx(10_000 - 100 - 0.5) and c["valeur"] == pytest.approx(10_000 - 0.5 - 500 / 101)
    assert ordre(t, marge=1000, levier=2)["prix"] == pytest.approx(2000 / (10 + 990 / 102))       # deuxième niveau du carnet


def test_ferme_en_deux_fois(t):
    ordre(t)
    i = t.compte()["positions"][0]["id"]
    t.m.prix = 121
    t.fermer(i, {"part": 50})
    c = t.compte()
    assert c["positions"][0]["marge"] == pytest.approx(50)
    q = 250 / 101
    assert c["journal"][0]["gain"] == pytest.approx(q * (120 - 101) - q * 120 * 0.001 - 0.25)
    t.fermer(i, {})
    c = t.compte()
    assert not c["positions"] and c["gagnes"] == 2 and c["valeur"] == c["dispo"] == pytest.approx(10_000 + sum(j["gain"] for j in c["journal"]))


def test_vente_gagne_quand_ca_baisse(t):
    assert ordre(t, sens="vente", stop=110, but=80)["prix"] == pytest.approx(99)
    t.h[0] += 5
    t.m.prix = 79
    t.tick()
    j = t.compte()["journal"][0]
    assert j["motif"] == "Objectif" and j["prix"] == 79 and j["gain"] > 0


def test_rattrapage_apres_un_arret_dans_l_ordre(t):
    ordre(t, stop=95, but=120)
    t.m.minutes = {T0: (100, 130, 50, 100), T0 + 60: (100, 101, 99, 100), T0 + 120: (100, 125, 94, 110), T0 + 180: (110, 140, 100, 135)}
    t.h[0], t.m.prix = T0 + 250, 135
    neuf = tm.Terminal(t.db, None, t.m)                          # Finanza redémarre
    neuf.tick()
    j = neuf.compte()["journal"][0]
    # la minute de l'ordre ne compte pas (ses extrêmes ont pu précéder l'ordre) ; stop et objectif dans la même minute : le stop
    assert (j["motif"], j["prix"], j["a"]) == ("Stop", 95, tm._iso(T0 + 120))


def test_saut_de_cours_le_stop_prend_le_cours_du_moment(t):
    ordre(t, stop=95)
    t.m.prix, t.h[0] = 90, t.h[0] + 5
    t.tick()
    assert t.compte()["journal"][0]["prix"] == 90


def test_liquidation_ne_perd_que_la_marge(t):
    ordre(t, levier=20)
    t.m.prix, t.h[0] = 40, t.h[0] + 5
    t.tick()
    c = t.compte()
    assert c["journal"][0]["motif"] == "Liquidation" and c["valeur"] == pytest.approx(10_000 - 100 - 2) and c["dispo"] == c["valeur"]


def test_limite_attend_puis_passe(t):
    assert ordre(t, type="limite", prix=90, stop=80)["pris"] is False
    assert t.compte()["dispo"] == pytest.approx(9_900)
    t.h[0] += 5
    t.tick()
    assert len(t.compte()["ordres"]) == 1
    t.m.prix, t.h[0] = 89, t.h[0] + 5
    t.tick()
    p = t.compte()["positions"][0]
    assert p["entree"] == 90 and not t.compte()["ordres"]
    assert ordre(t, type="limite", prix=200)["pris"] is True     # déjà atteinte : au marché, au prix du carnet
    ordre(t, type="limite", prix=50)
    t.annuler(t.compte()["ordres"][0]["id"])
    assert not t.compte()["ordres"]


def test_un_stop_deplace_vaut_a_partir_de_maintenant(t):
    ordre(t, stop=95)
    t.m.minutes = {T0: (100, 100, 97, 100), T0 + 60: (100, 100, 97, 100)}
    t.h[0] = T0 + 150
    t.proteger(t.compte()["positions"][0]["id"], {"stop": "98", "but": ""})
    t.tick()
    assert t.compte()["positions"][0]["stop"] == 98


def test_source_muette_rien_ne_bouge(t):
    ordre(t, stop=95)
    avant = t.db.kv_get("terminal")
    t.m.panne, t.h[0] = True, T0 + 600
    t.tick()
    assert t.db.kv_get("terminal") == avant


@pytest.mark.parametrize("mal", [{"sens": "x"}, {"marge": 0}, {"marge": "abc"}, {"marge": 20_000}, {"levier": 51}, {"levier": 0}, {"stop": 105}, {"but": 90}, {"paire": "RIENUSDT"},
                                 {"place": "ailleurs"}, {"marge": 9000, "levier": 50}, {"type": "limite", "prix": -1}, {"stop": -4}, {"marge": float("nan")}])
def test_ordres_refuses(t, mal):
    with pytest.raises(ValueError):
        ordre(t, **mal)
    assert t.db.kv_get("terminal") is None


def test_recommencer(t):
    ordre(t)
    t.recommencer({"capital": 500})
    c = t.compte()
    assert c["valeur"] == c["dispo"] == 500 and not c["positions"] and not c["journal"]


def test_pages(tmp_path):
    a = create_app(str(tmp_path / "f.db"), lock=False, background=False)
    c = TestClient(a)
    r = c.get("/api/terminal").json()                              # source pas encore ouverte : aucune demande ne part
    assert r["source"] is False and r["connue"] is False and r["compte"]["valeur"] == 10_000
    a.state.terminal.cours.lire = Marche()
    r = c.get("/api/terminal", params={"paire": "ZUTUSDT"}).json()
    assert r["ticker"]["prix"] == 100 and r["carnet"]["asks"][0] == [101, 10] and r["echanges"][0][3] == -1 and r["dec"] == 2
    assert c.get("/api/terminal/contrats").json()[0]["paire"] == "ZUTUSDT"
    assert c.post("/api/terminal/ordre", json={"paire": "ZUTUSDT", "sens": "achat", "marge": 100, "levier": 2}).json()["pris"]
    i = c.get("/api/terminal", params={"paire": "ZUTUSDT", "leger": True}).json()["compte"]["positions"][0]["id"]
    assert c.put(f"/api/terminal/position/{i}", json={"stop": 90}).status_code == 200
    assert c.post(f"/api/terminal/fermer/{i}", json={}).status_code == 200
    assert c.post(f"/api/terminal/fermer/{i}", json={}).status_code == 404 and c.delete("/api/terminal/ordre/rien").status_code == 404
    assert c.get("/api/terminal", params={"unite": "2m"}).status_code == 422 and c.post("/api/terminal/source/ailleurs").status_code == 422
