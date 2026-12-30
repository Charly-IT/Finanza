"""Objectifs : progression, effort mensuel, avance ou retard, rythme, date probable."""
import datetime as dt

from fastapi.testclient import TestClient

from finanza.api import create_app


def d(n):
    return (dt.date.today() + dt.timedelta(days=n)).isoformat()


def test_objectif_relie_a_un_compte(tmp_path):
    c = TestClient(create_app(str(tmp_path / "f.db"), lock=False))
    a = c.post("/api/accounts", json={"name": "Livret A", "type": "livret", "balance": 1000, "date": d(-120)}).json()
    c.post(f"/api/accounts/{a['id']}/balance", json={"amount": 1600, "date": d(-1)})
    g = c.post("/api/goals", json={"name": "Voyage", "target": "4 000", "date": d(365), "accounts": [a["id"]]}).json()[0]
    assert g["current"] == 1600 and g["left"] == 2400 and g["pct"] == 40.0
    assert 190 < g["monthly_needed"] < 210                    # 2 400 € sur 12 mois
    assert g["pace"] == 200.0 and g["eta"]                     # +600 € en 3 mois
    assert g["ahead"] == 0.0                                   # créé aujourd'hui : ni avance ni retard
    assert c.post("/api/goals", json={"name": "X", "target": -5}).status_code == 422
    assert c.post("/api/goals", json={"name": "X", "target": 5, "date": d(-3)}).status_code == 422


def test_objectif_a_la_main(tmp_path):
    c = TestClient(create_app(str(tmp_path / "f.db"), lock=False))
    g = c.post("/api/goals", json={"name": "Fonds d'urgence", "target": 3000, "saved": 3200}).json()[0]
    assert g["reached"] and g["left"] == 0 and g["monthly_needed"] is None and g["pace"] is None
    g2 = c.put(f"/api/goals/{g['id']}", json={"saved": 1000}).json()[0]
    assert not g2["reached"] and g2["pct"] == 33.3
    assert c.delete(f"/api/goals/{g['id']}").json() == []
    pid = c.get("/api/pages").json()[0]["id"]
    assert c.post(f"/api/cards/{pid}", json={"type": "objectifs"}).status_code == 200


def test_objectif_et_projection_annoncent_la_meme_arrivee(tmp_path):
    from finanza.goals import _effort
    c = TestClient(create_app(str(tmp_path / "f.db"), lock=False, defaults=False))
    a = c.post("/api/accounts", json={"name": "PEA", "type": "bourse", "balance": 1000}).json()
    c.put("/api/plan", json={"day": 28, "net": 1500, "living": 1000, "cushion": 0})
    loin, pres = ({"name": n, "target": t, "date": d(j), "accounts": [a["id"]]} for n, t, j in (("Loin", 6000, 1500), ("Court", 90000, 400)))
    c.post("/api/goals", json=loin)
    ok, non = c.post("/api/goals", json=pres).json()
    vu = {g["id"]: g["reached"] for g in c.get("/api/projection").json()["goals"]}
    assert ok["forecast"] and ok["on_track"] and ok["eta"] == vu[ok["id"]] and ok["ahead"] > 0
    assert not non["on_track"] and non["ahead"] < 0 and non["eta"] == vu[non["id"]]
    kinds = [(x["kind"], x["title"]) for x in c.get("/api/plan").json()["steps"]]
    assert ("objectif", "Loin") not in kinds and ("objectif", "Court") in kinds                   # à l'heure : rien de plus à verser
    # l'effort demandé mène bien au montant voulu, intérêts compris
    v, m = 1000.0, _effort(1000, 6000, 48, 7)
    for _ in range(48):
        v = v * 1.07 ** (1 / 12) + m
    assert abs(v - 6000) < 1 and m < 5000 / 48 and _effort(0, 1200, 12, 0) == 100


def test_un_seul_mois_habituel(tmp_path):
    app = create_app(str(tmp_path / "f.db"), lock=False, defaults=False)
    c, db = TestClient(app), app.state.alerts.db
    db.kv_set("categories", [{"id": "v", "name": "Vie", "kind": "depense"}, {"id": "p", "name": "Prévu", "kind": "depense", "key": "prevue"}, {"id": "r", "name": "Revenus", "kind": "revenu"}])
    ajd = dt.date.today()
    mois = lambda n: (ajd.replace(day=1) - dt.timedelta(days=28 * n)).replace(day=1)              # noqa: E731
    rows = [(mois(3).replace(day=20), -90, "v"), (mois(2), -600, "v"), (mois(1), -800, "v"), (mois(1), -500, "p"),
            *((mois(n).replace(day=28), 2000, "r") for n in (1, 2)), (ajd, 50, "r"), (ajd, -10, "v")]
    db.kv_set("tx", [{"id": f"t{i}", "h": f"h{i}", "date": j.isoformat(), "label": "X", "amount": float(v), "account": "", "cat": k, "src": "test"} for i, (j, v, k) in enumerate(rows)])
    p, m, s = (c.get(u).json() for u in ("/api/plan", "/api/budget/analyse", "/api/budget/summary"))
    assert p["spent"] == m["usual"][-1] == 700 and p["income"] == s["expected"] == 2000            # mois entamé et dépense planifiée laissés de côté
    c.put("/api/plan", json={"net": 1800})
    assert c.get("/api/budget/summary").json()["expected"] == c.get("/api/budget/analyse").json()["expected"] == 1850        # la paye réglée et ce qui est déjà là
