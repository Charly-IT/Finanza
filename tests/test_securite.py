"""Attaques rejouées à chaque version : plan des routes, demandes d'un autre site, codes devinés, corps trop gros, scripts glissés, traces."""
import json
import re
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import finanza
from finanza import api, security as sec, sources
from finanza.api import create_app

WEB = Path(finanza.__file__).parent / "web"
CODE, NEUF = "428915", "730264"
PC, TEL = "http://127.0.0.1:8780", "https://pc.exemple.ts.net"
JSON = {"Content-Type": "application/json"}
TOURS = sec.PIN_ITER
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X) Version/19.0 Mobile/15E148 Safari/604.1"


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(sec, "PIN_ITER", 2000)                # la vraie longueur est essayée à part : ici, elle ne ferait qu'attendre
    a = create_app(str(tmp_path / "s.db"))
    a.state.avis = []
    a.state.alerts.notify = lambda t, b: a.state.avis.append(t)

    class Tout_de_suite:                                     # les avis partent à part : ici, ils doivent être là quand on les cherche
        def __init__(self, target, args=(), **_):
            self.go = lambda: target(*args)

        def start(self):
            self.go()
    monkeypatch.setattr(api.threading, "Thread", Tout_de_suite)
    return a


def client(app, base=PC, ip="", **h):
    return TestClient(app, base_url=base, headers={**({"X-Forwarded-For": ip} if ip else {}), **h})


@pytest.fixture
def pc(app):
    c = client(app)
    assert c.post("/api/auth/setup", json={"pin": CODE}).status_code == 200
    return c


# --- portes d'entrée ------------------------------------------------------------------------------------
def test_le_plan_des_routes_ne_se_donne_pas(app, pc):
    for p in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
        assert pc.get(p).status_code == 404, p


def test_sans_le_code_aucune_route_ne_repond(app, pc):
    """Chaque route, une par une : seules celles du verrou, l'état de marche et les retours de banque répondent."""
    inconnu, ouvertes, vues = client(app), set(), 0
    for r in app.routes:
        for m in getattr(r, "methods", None) or ():
            if m == "HEAD" or not r.path.startswith("/api/"):
                continue
            vues += 1
            if inconnu.request(m, re.sub(r"\{\w+\}", "x", r.path), json={} if m != "GET" else None).status_code != 401:
                ouvertes.add(r.path)
    assert vues > 150
    assert {p for p in ouvertes if not p.startswith("/api/auth/")} == {"/api/health", "/api/bank/callback", "/api/eb/callback", "/api/finary/callback"}


def test_fichiers_du_serveur_hors_de_portee(app, pc):
    for p in ("/../api.py", "/..%2fapi.py", "/%2e%2e/api.py", "/..\\api.py", "/..%5capi.py", "/%2e%2e%5c%2e%2e%5cfinanza.db", "//etc/passwd", "/C:/Windows/win.ini", "/icons/..%2f..%2fapi.py",
              "/api/backups/..%2f..%2ffinanza.db/restore", "/api/paie/..%2f..%2fs.db/pdf"):
        assert pc.get(p).status_code in (400, 404, 405, 422), p


# --- demandes d'un autre site ---------------------------------------------------------------------------
def test_un_autre_site_ne_peut_rien_demander(app, pc):
    corps = {"name": "Pris"}
    for h in ({"Origin": "https://exemple.org"}, {"Origin": "null"}, {"Origin": "http://127.0.0.1:3000"}, {"Origin": PC.replace("http:", "https:")}, {"Origin": "http://localhost:8780"},
              {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}, {"Sec-Fetch-Site": "none"}, {"Origin": "http://127.0.0.1:8780.exemple.org"}):
        assert pc.put("/api/profile", json=corps, headers=h).status_code == 403, h
    for h in ({"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}):
        assert pc.get("/api/export", headers=h).status_code == 403, h                     # pas de téléchargement déclenché d'ailleurs
        assert pc.post("/api/auth/pin", json={"pin": CODE}, headers=h).status_code == 403, h
    assert pc.get("/api/profile").json()["name"] != "Pris"
    for h in ({"Origin": PC}, {"Origin": PC, "Sec-Fetch-Site": "same-origin"}, {"Sec-Fetch-Site": "same-origin"}, {}):
        assert pc.put("/api/profile", json={"name": "Zoé"}, headers=h).status_code == 200, h
    assert pc.get("/api/bank/callback?code=x&state=y", headers={"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"}).status_code == 200
    vus = [x for x in pc.get("/api/sec").json()["log"] if x["kind"] == "demande d'un autre site"]
    assert len(vus) == 1 and vus[0]["n"] > 5 and not vus[0]["ok"]


def test_adresse_inconnue(app, pc):
    assert client(app, "http://exemple.org").get("/").status_code == 421
    assert client(app, "http://127.0.0.1.exemple.org:8780").get("/api/health").status_code == 421
    assert next(x for x in pc.get("/api/sec").json()["log"] if x["kind"] == "adresse inconnue")["note"].startswith("127.0.0.1.exemple.org")
    for h in ("127.0.0.1:8780@example.org", "[::1", "127.0.0.1:x", "example.org/127.0.0.1", "127.0.0.1 example.org", ""):
        assert client(app).get("/api/health", headers={"Host": h}).status_code == 421, h


# --- codes devinés --------------------------------------------------------------------------------------
def test_le_code_ne_se_devine_pas_avec_une_session_ouverte(app, pc):
    for i in range(5):
        assert pc.put("/api/sec/pin", json={"current": f"00000{i}", "pin": NEUF}).status_code == 422
    r = pc.put("/api/sec/pin", json={"current": CODE, "pin": NEUF})
    assert r.status_code == 422 and "réessaie dans" in r.json()["detail"]                    # même le bon attend
    assert "réessaie dans" in client(app).post("/api/auth/pin", json={"pin": CODE}).json()["detail"]
    assert app.state.avis == ["Codes faux répétés"]                                          # prévenu une fois, au moment du blocage
    l = [x for x in pc.get("/api/sec").json()["log"] if x["kind"] == "changement du code"]
    assert len(l) == 1 and l[0]["n"] == 6 and not l[0]["ok"]


def test_changer_de_code_deconnecte_les_autres(app, pc):
    t = client(app, TEL, "100.64.0.2")
    assert t.post("/api/auth/pin", json={"pin": CODE}).status_code == 200
    assert pc.put("/api/sec/pin", json={"current": CODE, "pin": NEUF}).status_code == 200
    assert pc.get("/api/profile").status_code == 200 and t.get("/api/profile").status_code == 401
    assert t.post("/api/auth/pin", json={"pin": CODE}).status_code == 401 and t.post("/api/auth/pin", json={"pin": NEUF}).status_code == 200


def test_codes_bizarres(app, pc):
    for x in ("", " 428915", "428915 ", "٤٢٨٩١٥", "4" * 5000, "428915\n", None, 428915.0, ["428915"], {"a": 1}):
        app.state.guard._ok()
        assert client(app).post("/api/auth/pin", json={"pin": x}).status_code == 401, x
    assert not sec.valid_pin("٤٢٨٩١٥")


def test_empreinte_ancienne_refaite(app, pc, monkeypatch):
    db = app.state.guard.db
    monkeypatch.setattr(sec, "PIN_ITER", TOURS)
    assert db.kv_get("sec_pin")["iter"] < TOURS and TOURS >= 600_000
    assert client(app).post("/api/auth/pin", json={"pin": CODE}).status_code == 200
    assert db.kv_get("sec_pin")["iter"] == TOURS and sec.pin_check(CODE, db.kv_get("sec_pin"))


# --- traces ---------------------------------------------------------------------------------------------
def test_nouvel_appareil_signale_une_seule_fois(app, pc):
    for ip, dit in (("100.64.0.2", 1), ("100.64.0.2", 1), ("100.64.0.9", 2)):
        assert client(app, TEL, ip, **{"User-Agent": IPHONE}).post("/api/auth/pin", json={"pin": CODE}).status_code == 200
        assert app.state.avis == ["Nouvel appareil connecté"] * dit
    client(app).post("/api/auth/pin", json={"pin": CODE})
    assert len(app.state.avis) == 2                                                          # sur ce PC, rien à signaler


def test_les_refus_ne_chassent_pas_les_connexions(app, pc):
    g = app.state.guard
    for i in range(300):
        g.now = lambda t=g.now() + 10: t
        g.log(f"essai {i}", False, "", f"10.0.0.{i % 250}", "<img src=x onerror=alert(1)>")
    pc.post("/api/auth/pin", json={"pin": CODE})              # l'heure a tourné : la session dormait
    log = pc.get("/api/sec").json()["log"]
    assert any(x["kind"] == "création du code" and x["ok"] for x in log) and sum(not x["ok"] for x in log) <= sec.REFUS_MAX
    assert not re.search("[<>]", json.dumps(log))
    n = len(g._refus)
    for _ in range(500):
        g.log("rafale", False)
    assert len(g._refus) - n <= 20                                                           # une rafale ne fait pas travailler le disque


def test_l_adresse_annoncee_par_un_inconnu_ne_compte_pas(app, pc, monkeypatch):
    monkeypatch.setenv("FINANZA_LAN", "1")
    t = TestClient(app, base_url=PC, client=("192.168.1.66", 5000), headers={"X-Forwarded-For": "127.0.0.1", "X-Forwarded-Proto": "https"})
    t.post("/api/auth/pin", json={"pin": "000001"})
    assert pc.get("/api/sec").json()["log"][0]["ip"] == "192.168.1.66"
    assert client(app, TEL, "1.2.3.4, 100.64.0.2").post("/api/auth/pin", json={"pin": "000001"}).status_code == 401
    assert pc.get("/api/sec").json()["log"][0]["ip"] == "100.64.0.2"


def test_demandes_en_attente_limitees(app, pc):
    for _ in range(sec.CHALLENGE_MAX + 200):
        app.state.guard.challenge("dev")
    assert len(app.state.guard._chal) <= sec.CHALLENGE_MAX


def test_emoji_coupe_en_deux(app, pc):
    """Un texte coupé au milieu d'un emoji ne doit pas empêcher la page de se rouvrir."""
    r = pc.post("/api/afaire", content=b'{"text":"Payer \\ud83d"}', headers={"Content-Type": "application/json"})
    assert r.status_code == 200 and "Payer" in r.text
    assert [x["text"] for x in pc.get("/api/afaire").json()["items"]] == ["Payer \ufffd"]
    assert pc.get("/api/export").status_code == 200
    app.state.guard.db.kv_set("essai", {"a": "\ud83d\ude00", "b": "🙂", "c": "\\ud83d"})
    assert app.state.guard.db.kv_get("essai") == {"a": "😀", "b": "🙂", "c": "\\ud83d"}                       # un emoji entier, et ce texte écrit tel quel, ne changent pas


# --- demandes trop grosses ------------------------------------------------------------------------------
def test_corps_trop_gros(app, pc):
    gros = "9" * (api.PETITE + 10)
    assert client(app).post("/api/auth/pin", json={"pin": gros}).status_code == 413
    assert client(app).post("/api/auth/pin", content=iter([b'{"pin":"', gros.encode(), b'"}']), headers={"Content-Type": "application/json"}).status_code == 413     # sans taille annoncée
    for faux in ("-1", "abc", "9" * 40):
        assert client(app).post("/api/auth/pin", content=b"{}", headers={"Content-Length": faux}).status_code == 413, faux
    assert pc.post("/api/budget/lire", json={"data": "A" * 200_000}).status_code != 413        # un fichier passe


# --- scripts glissés ------------------------------------------------------------------------------------
def test_aucun_script_hors_de_nos_fichiers(app, pc):
    for p in ("/", "/index.html", "/api/health", "/api/profile", "/nulle-part", "/api/nulle-part", "/api/bank/callback?code=x&state=é"):
        h = pc.get(p).headers
        csp = {k: v for k, _, v in (r.strip().partition(" ") for r in h["content-security-policy"].split(";"))}
        assert csp["script-src"] == "'self'" and csp["default-src"] == "'self'" and csp["object-src"] == csp["base-uri"] == csp["frame-ancestors"] == "'none'", p
        assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY" and h["cross-origin-resource-policy"] == "same-origin" and "access-control-allow-origin" not in h, p
    refus = client(app).get("/api/profile")
    assert refus.status_code == 401 and "script-src 'self'" in refus.headers["content-security-policy"]


def test_l_interface_n_ecrit_aucun_script_dans_ses_pages():
    """Le navigateur les refuserait tous : un bouton écrit ainsi ne répondrait pas."""
    for f in (*WEB.glob("*.js"), *WEB.glob("*.html"), *Path(finanza.__file__).parent.glob("*.py")):
        t = f.read_text(encoding="utf-8")
        assert not re.search(r"<script(?![^>]*\ssrc=)[^>]*>", t), f.name
        assert not re.search(r"""[<\s]on(?:load|error|click|change|input|submit|focus|blur|key\w+|mouse\w+|pointer\w+|toggle)=\\?["'`]""", t), f.name
        assert not re.search(r"href=\\?[\"']javascript:|\beval\(|new Function\(|document\.write\(", t), f.name


def test_chaque_champ_ecrit_dans_une_balise_est_protege():
    """Un champ vient d'une sauvegarde, d'une banque ou d'un autre appareil : écrit tel quel dans une balise, il pourrait en ouvrir une autre."""
    nus, champ = [], re.compile(r"""\$\{([a-z]\w*(?:\.\w+|\[\w+\])+(?:\.slice\([\d, ]+\))?(?: (?:\?\?|\|\|) (?:""|\d+))?)\}""")
    for f in sorted((Path(finanza.__file__).parent / "web").glob("*.js")):
        t = f.read_text(encoding="utf-8")
        for m in champ.finditer(t):
            avant = t[max(0, m.start() - 200):m.start()]
            attribut = re.search(r"""=(["'])[^"'<>`]*$""", avant)
            adresse = re.search(r"""(?:api|fetch|querySelector(?:All)?|hash|send|\$)\s*[=(]\s*[`"'][^`]*$""", avant[-90:])      # une adresse n'est pas une balise
            if attribut and not adresse and not re.search(r"\.(length|w|h)$", m[1]):
                nus.append(f"{f.name}:{t.count(chr(10), 0, m.start()) + 1} {m[0]}")
    assert not nus, nus


def test_un_export_abime_ne_remplace_rien(tmp_path):
    """Un fichier reçu qui empêcherait une page de s'ouvrir est refusé, et tout reste en place. Un bon export passe."""
    a = create_app(str(tmp_path / "s.db"), lock=False)
    pc, db = TestClient(a), a.state.backups.db
    db.kv_set("sec_pin", {"hash": "celui de ce PC"})
    pc.post("/api/accounts", json={"name": "Livret", "type": "livret", "balance": 100})
    bon, avant = pc.get("/api/export").json(), db.kv_get("accounts")
    n = avant[0]["id"]
    for mal in ({"onboarding": True}, {"alerts": True}, {"cards": ["x"]}, {"plan": "x"}, {"past": -1.5}, {"accounts": "x"}, {"pages": 5}, {"sources": "x"},
                {"balances": {n: [{}]}}, {"tx": {"a": {"date": [{}]}}}, {"goals": [[1]]}, {"balances": {n: {"2026-01-01": float("nan")}}}):
        r = pc.post("/api/import", content=json.dumps({**bon, "data": {**bon["data"], **mal}}), headers=JSON)
        assert r.status_code == 422 and "abîmé" in r.json()["detail"], (mal, r.status_code)
    assert db.kv_get("accounts") == avant and not list(tmp_path.glob("essai-*"))
    r = pc.post("/api/import", content=json.dumps({**bon, "data": {**bon["data"], "sec_pin": {"hash": "x"}, "sec_vault": "x", "note": "\ud83d"}}), headers=JSON)
    assert r.status_code == 200 and db.kv_get("sec_pin") == {"hash": "celui de ce PC"} and db.kv_get("sec_vault") is None
    assert pc.get("/api/accounts").json()[0]["name"] == "Livret" and pc.get("/api/reglages").status_code == 200


def test_une_image_ouverte_seule_n_execute_rien(app, pc, monkeypatch):
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    pc.post("/api/sources/logos/install")
    app.state.sources.db.cache_set("logo:stock:PIEGE", {"b": __import__("base64").b64encode(svg).decode(), "t": "image/svg+xml"})
    r = pc.get("/api/logo/stock/PIEGE")
    if r.status_code == 200:
        assert r.headers["content-security-policy"].startswith("default-src 'none'") and "sandbox" in r.headers["content-security-policy"]


def test_cookie_de_session(app):
    for base, ip, sur in ((PC, "", False), (TEL, "100.64.0.2", True)):
        c = client(app, base, ip)
        r = c.post("/api/auth/pin", json={"pin": CODE}) if app.state.guard.configured() else c.post("/api/auth/setup", json={"pin": CODE})
        k = r.headers["set-cookie"].lower()
        assert "httponly" in k and "samesite=strict" in k and ("secure" in k) == sur


# --- connexions sortantes -------------------------------------------------------------------------------
def test_les_cles_ne_suivent_pas_un_renvoi_ailleurs():
    r = sources.Renvois()
    req = urllib.request.Request("https://api.exemple.org/v1", headers={"Authorization": "Bearer secret", "X-Cle": "secret", "User-Agent": "Finanza"})
    ailleurs = r.redirect_request(req, None, 302, "", Message(), "https://exemple.net/v1")
    assert ailleurs.headers == {"User-agent": "Finanza"}
    assert r.redirect_request(req, None, 302, "", Message(), "https://api.exemple.org/v2").headers["Authorization"] == "Bearer secret"
    for adresse in ("http://api.exemple.org/v1", "http://127.0.0.1:8765/api/export", "file:///C:/Windows/win.ini", "ftp://exemple.org/x"):
        with pytest.raises(urllib.error.HTTPError):
            r.redirect_request(req, None, 302, "", Message(), adresse)
    assert any(isinstance(h, sources.Renvois) for h in urllib.request._opener.handlers)
