"""Bot et pépites : chaque droit n'ouvre que son morceau, rien ne part sans droit, chaque nouveauté s'annonce une fois."""
import json

import pytest
from fastapi.testclient import TestClient

from finanza import compte as cp
from finanza import exclusif as ex
from finanza.api import create_app

BOT = {"depuis": "2026-01-01", "vu": "2026-01-20T10:00:00+00:00", "capital": 10000.0, "valeur": 10100.0, "dollars": 9000.0, "bitcoin": .02, "chute": -.01,
       "courbe": [["2026-01-01T00:00:00+00:00", 10000.0], ["2026-01-20T10:00:00+00:00", 10100.0]], "lignes": [{"nom": "AAA", "valeur": 1100.0, "gain": .1}],
       "ordres": [{"t": "2026-01-19T00:05:00+00:00", "nom": "AAA", "somme": 1000.0, "prix": 0.0000042}, {"t": "2026-01-02T00:05:00+00:00", "nom": "VIEUX", "somme": -50.0, "prix": 3.0}],
       "prevu": "2026-01-20", "previsions": [{"nom": n, "prix": 1.0, "hausse": .5, "bornes": [[.9, 1.1]] * 3} for n in ("AAA", "BTC", "ETH")],
       "bilan": {"demain": [3, 2], "fourchettes": [[3, 3]] * 3}, "essai": {"periode": "x", "bot": [.1, -.3], "bitcoin": [.3, -.6]},
       "eviter": [{"nom": "POMPE", "jour": "2026-01-18", "hausse": .36, "depuis": -.1}]}
PEP = {"moment": 1000, "etudiees": 900, "listes": {"court": [{"code": "ZZZ", "nom": "Zed", "metier": "Toys", "raisons": ["Cours peu agité"]}]},
       "bilan": {"court": {"inscrites": 1, "terminees": 0}}, "passees": [{"jour": "2025-12-01", "horizon": "court", "code": "OLD", "nom": "Old", "rendement": .1, "monde": .02}]}
MOI = {"pseudo": "Lea", "email": None, "cree_le": "2026-01-01"}


@pytest.fixture(autouse=True)
def sans_source(monkeypatch):
    monkeypatch.setattr(ex, "SOURCES", {})
    monkeypatch.setenv("FINANZA_COMPTES", "https://comptes.example.org")


@pytest.fixture
def app(tmp_path):
    """Une app et un faux serveur : `droits` est ce que l'admin accorde, `livre` ce qu'il a déposé."""
    a = create_app(str(tmp_path / "f.db"), lock=False)
    a.droits, a.livre, a.vus, a.dit, a.plus = [], {k: {"le": 1, "d": d} for k, d in {**ex.coupe_bot(BOT), **ex.coupe_pepites(PEP)}.items()}, [], [], {}

    def http(m, p, b, t=""):
        if p.startswith("/v1/donnees"):
            raise cp.Absent("Introuvable.")
        if p.startswith("/v1/exclusif"):
            a.vus.append((m, p, b))
            if m == "PUT":
                return {"ok": True}
            deja = p.split("a=")[1].split(",")
            return {"pieces": {k: ({"le": x["le"]} if f"{k}.{x['le']}" in deja else x) for k, x in a.livre.items() if k in a.droits}}
        return {"jeton": "a" * 64, "compte": {**MOI, **a.plus, **({"droits": a.droits} if a.droits else {})}}
    a.state.compte.http = http
    a.state.exclusif.tell = lambda *x: a.dit.append(x)
    return a


def entre(app):
    c = TestClient(app)
    assert c.post("/api/compte/connexion", json={"pseudo": "Lea", "password": "un mot de passe"}).status_code == 200
    return c


def relit(app):
    e = app.state.exclusif
    app.state.compte.relire()
    e.db.kv_set(ex.CLE, {**e._st(), "lu": 0})
    return e.tick()


def test_aucun_morceau_ne_deborde():
    p = {**ex.coupe_bot(BOT), **ex.coupe_pepites(PEP)}
    assert len(p) == 15 and all(isinstance(d, dict) for d in p.values())
    ou = lambda mot: {k for k, d in p.items() if mot in json.dumps(d, ensure_ascii=False)}  # noqa: E731
    assert ou("AAA") == {"bot_jour", "bot_30", "bot_alerte", "bot_export"} and ou("VIEUX") == {"bot_passe", "bot_export"} and ou("POMPE") == {"bot_eviter", "bot_alerte_moi"}
    assert ou("BTC") == {"bot_btc_eth", "bot_30"} and ou("ZZZ") == {"pep_liste"} and ou("peu agité") == {"pep_raisons"} and ou("OLD") == {"pep_passees"}
    assert "dollars" not in p["bot_valeur"]


def test_sans_droit_rien_ne_part(app):
    assert app.state.exclusif.tick() is False and app.vus == []
    c = entre(app)
    assert app.state.exclusif.tick() is False and app.vus == []
    assert c.get("/api/exclusif").json() == {} and "bot" not in c.get("/api/simulateur").json() and c.get("/api/exclusif/historique").status_code == 422
    assert c.get("/api/alerts").json()["exclusif"] is None


def test_chacun_ses_morceaux(app):
    c = entre(app)
    app.droits = ["bot_btc_eth", "bot_eviter", "essais"]
    assert relit(app) and app.state.exclusif.tick() is False                                       # une lecture par heure
    b = c.get("/api/simulateur").json()["bot"]
    assert set(b) == {"prevu", "previsions", "eviter", "export"} and [p["nom"] for p in b["previsions"]] == ["BTC", "ETH"] and b["export"] is False
    app.droits = sorted(app.livre)
    app.state.compte.relire()
    assert app.state.exclusif.tick()                                                              # un droit de plus : lu tout de suite
    d = c.get("/api/exclusif").json()
    assert len(d["bot"]["previsions"]) == 3 and [o["nom"] for o in d["bot"]["ordres"]] == ["AAA", "VIEUX"] and set(d["pepites"]) == {"bilan", "passees", "moment", "etudiees", "listes", "raisons"}
    r = c.get("/api/exclusif/historique")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"] and "2026-01-19 00:05:00;Achat;AAA;1000;0,0000042" in r.text and "Vente;VIEUX;50;3" in r.text
    n = len(app.vus)
    assert relit(app) and "bot_30.1" in app.vus[n][1] and c.get("/api/exclusif").json() == d       # inchangé : le serveur ne renvoie rien, tout reste
    app.droits = ["pep_bilan"]
    assert relit(app) and c.get("/api/exclusif").json() == {"pepites": {"bilan": PEP["bilan"]}}      # droit retiré : effacé d'ici
    app.droits = []
    app.state.compte.relire()
    app.state.exclusif.tick()
    assert app.state.exclusif._st() == {} and c.get("/api/exclusif").json() == {}


def test_deconnecte_ou_en_panne(app):
    c = entre(app)
    app.droits = sorted(app.livre)
    relit(app)
    avant, http = c.get("/api/exclusif").json(), app.state.compte.http

    def panne(*a, **k):
        raise cp.Hors("panne")
    app.state.compte.http = panne
    app.state.exclusif.db.kv_set(ex.CLE, {**app.state.exclusif._st(), "lu": 0})
    assert app.state.exclusif.tick() is False and c.get("/api/exclusif").json() == avant
    app.state.compte.http = http
    c.delete("/api/compte/session")
    assert c.get("/api/exclusif").json() == {}
    from finanza.backups import _private
    assert _private(ex.CLE)                                                                       # ni exporté, ni synchronisé


def test_alertes_une_seule_fois(app):
    c = entre(app)
    e = app.state.exclusif
    app.droits = ["bot_alerte", "bot_alerte_moi", "pep_alerte"]
    e.miennes = lambda: [None, "btc"]
    relit(app)
    assert app.dit == [] and c.get("/api/alerts").json()["exclusif"] is True and c.get("/api/exclusif").json() == {}      # l'alerte ne montre pas le reste
    app.livre["bot_alerte"] = {"le": 2, "d": {"t": "2026-01-21T00:05:00+00:00", "ordres": [{"nom": "SOL", "achat": True}, {"nom": "AAA", "achat": False}]}}
    app.livre["pep_alerte"] = {"le": 2, "d": {"moment": 2000}}
    e.miennes = lambda: ["pompe"]
    relit(app)
    relit(app)
    assert [x[:2] for x in app.dit] == [("Bot crypto", "Achat fictif : SOL. Vente fictive : AAA."), ("Crypto à éviter", "POMPE : hausse de 36 % en un jour, volume anormal."), ("Pépites", "La liste de la semaine est prête.")]
    c.put("/api/alerts", json={"exclusif": False})
    app.livre["pep_alerte"] = {"le": 3, "d": {"moment": 3000}}
    relit(app)
    c.put("/api/alerts", json={"exclusif": True})
    relit(app)
    assert len(app.dit) == 3
    from finanza.langue import tr
    for t in {y for x in app.dit for y in x[:2]}:
        assert tr(t, "en") != t and tr(t, "de") != t, t


def test_l_installation_qui_les_a(app, monkeypatch):
    """Elle montre tout sans rien lire ; elle ne dépose que depuis le compte de l'admin, et seulement ce qui change."""
    vues = {"bot": BOT, "pepites": PEP}
    monkeypatch.setattr(ex, "SOURCES", {n: (lambda n=n: vues[n]) for n in vues})
    e = app.state.exclusif
    c = entre(app)
    assert c.get("/api/simulateur").json()["bot"]["valeur"] == 10100.0 and e.tick() is False and app.vus == []
    app.plus = {"role": "admin", "admin": True}
    app.state.compte.relire()
    assert e.tick() and len(app.vus[-1][2]) == 15 and all(isinstance(t, str) for t in app.vus[-1][2].values()) and e.tick() is False
    vues["pepites"] = {**PEP, "moment": 5000}
    assert e.tick() and set(app.vus[-1][2]) == {"pep_liste", "pep_alerte"}

    def casse():
        raise ValueError
    monkeypatch.setitem(ex.SOURCES, "bot", casse)
    assert "bot" not in c.get("/api/simulateur").json() and c.get("/api/exclusif").json()["pepites"]


def test_courbe_du_bitcoin():
    """La courbe du bitcoin accompagne celle du bot ; une vue d'avant, sans elle, passe encore."""
    assert "courbe_btc" not in ex.coupe_bot(BOT)["bot_valeur"]
    p = ex.coupe_bot({**BOT, "courbe_btc": [10000.0, 10200.0]})
    assert p["bot_valeur"]["courbe_btc"] == [10000.0, 10200.0]
    assert ex.recolle({"bot_valeur": p["bot_valeur"]}, "bot_")["courbe_btc"] == [10000.0, 10200.0]


def test_sigle_sans_logo(tmp_path):
    with TestClient(create_app(tmp_path / "a.db", lock=False)) as c:
        assert c.get("/api/logo/sigle/a-b").status_code == 204


def test_alertes_restent_ici(app, monkeypatch):
    """Le bot d'alertes se montre sur l'installation qui l'a, et aucun morceau n'en part."""
    monkeypatch.setattr(ex, "SOURCES", {"bot": lambda: BOT, "alertes": lambda: {"valeur": 9999.0}})
    c = entre(app)
    assert c.get("/api/simulateur").json()["alertes"] == {"valeur": 9999.0} and not [k for k in app.state.exclusif.morceaux() if not k.startswith("bot_")]
    app.plus = {"role": "admin", "admin": True}
    app.state.compte.relire()
    assert app.state.exclusif.tick() and "9999" not in str(app.vus)
    monkeypatch.setitem(ex.SOURCES, "alertes", lambda: None)
    assert "alertes" not in c.get("/api/simulateur").json()


PAGE = [{"cle": "essai", "onglet": "Essai", "cartes": [{"titre": "Carte", "faits": [["A", "1"]]}]}]


def absente():
    raise OSError


def test_pages_admin_seul(app, monkeypatch):
    """Une page propre à une installation part dans les données du compte de l'admin, jamais par le serveur de comptes ni depuis un autre compte."""
    monkeypatch.setattr(ex, "SOURCES", {"pages": lambda: PAGE})
    c, e = entre(app), app.state.exclusif
    assert c.get("/api/exclusif").json()["pages"] == PAGE and not e.morceaux()
    assert e.partage() == {}                                      # un compte sans droit d'admin ne la donne à personne
    app.plus = {"admin": True}
    app.state.compte.relire()
    assert json.loads(e.partage()["~pages"]) == PAGE
    monkeypatch.setitem(ex.SOURCES, "pages", absente)
    e._part = (0.0, e._part[1])
    assert json.loads(e.partage()["~pages"]) == PAGE and "pages" not in e.state()      # vue en cours d'écriture : la précédente reste


@pytest.mark.parametrize("plus,droits,voit", [({"admin": True}, [], True), ({}, [], False), ({}, ["bot_bilan", "pep_liste"], False)])
def test_pages_recues(app, plus, droits, voit):
    """Sur un autre appareil : l'admin la voit, un abonné et un utilisateur non, même si elle s'y trouvait déjà."""
    app.plus, app.droits = plus, droits
    c, e = entre(app), app.state.exclusif
    e.db.kv_set("sync_plus", {"~pages": json.dumps(PAGE)})
    relit(app)
    assert (c.get("/api/exclusif").json().get("pages") == PAGE) is voit and ("Carte" in c.get("/api/exclusif").text) is voit
    assert "pages" not in c.get("/api/simulateur").json()
