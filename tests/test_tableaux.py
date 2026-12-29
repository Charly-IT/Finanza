"""Tableaux de bord : cartes connues des deux côtés, photo de fond, échéances qui concernent l'utilisateur."""
import base64
import re
from pathlib import Path

from fastapi.testclient import TestClient

from finanza import accounts, workspace
from finanza.api import create_app
from finanza.db import LOCAL

WEB = Path(accounts.__file__).parent / "web"
WEBP = b"RIFF\x24\x00\x00\x00WEBP" + b"\x01" * 40


def test_chaque_carte_de_l_interface_peut_s_ajouter():
    """Une carte proposée par « Ajouter une carte » mais inconnue du serveur ne pourrait pas être posée."""
    js = "\n".join(p.read_text(encoding="utf-8") for p in WEB.glob("*.js"))
    lists = re.findall(r"CD_ORDER(?:\.push\(|\.unshift\(|\s*=\s*\[)([^)\]]*)", js)
    offered = {t for l in lists for t in re.findall(r'"([a-z0-9-]+)"', l)}
    offered |= set(re.findall(r'^  "?([a-z0-9-]+)"?: \{', re.search(r"const SR_CARDS = \{(.*?)^\};", js, re.S | re.M)[1], re.M))
    assert len(offered) > 30 and offered <= set(accounts.CARD_TYPES), offered - set(accounts.CARD_TYPES)
    defaults = {t for _, _, _, cards in workspace.DASHBOARDS for t, _, _ in cards}
    assert defaults <= set(accounts.CARD_TYPES) and defaults <= offered, defaults - offered


def test_photo_de_fond(tmp_path):
    c = TestClient(create_app(str(tmp_path / "f.db"), lock=False))
    put = lambda raw, **k: c.put("/api/fond", json={"data": base64.b64encode(raw).decode(), **k})                # noqa: E731
    assert c.get("/api/health").json()["fond"] is None and c.get("/api/fond").status_code == 404
    f = put(WEBP, dim=30).json()
    assert f["d"] == 30 and c.get("/api/health").json()["fond"] == f
    r = c.get(f"/api/fond?v={f['v']}")
    assert r.content == WEBP and r.headers["content-type"] == "image/webp" and "immutable" in r.headers["cache-control"]
    assert c.get("/api/health").headers["cache-control"] == "no-store"
    g = put(b"\xff\xd8\xff" + b"0" * 30, dim=500).json()                                                          # une seule photo gardée ; assombrie à 85 % au plus
    assert g["d"] == 85 and c.get("/api/fond").headers["content-type"] == "image/jpeg" and len(list(tmp_path.glob("fond-*"))) == 1
    for bad in (b"", b"<svg onload=x>", b"GIF89a", b"MZ\x90"):
        assert put(bad).status_code == 422
    assert put(WEBP + b"0" * 1_500_001).status_code == 422 and c.put("/api/fond", json={"data": "%%"}).status_code == 422
    assert c.get("/api/health").json()["fond"] == g                                                                # un refus garde la photo en place
    assert "fond".startswith(LOCAL)                                                                                # reste sur ce PC : jamais synchronisée
    (tmp_path / f"fond-{g['v']}.jpg").unlink()
    assert c.get("/api/health").json()["fond"] is None                                                             # fichier disparu : fond d'origine
    put(WEBP)
    assert c.delete("/api/fond").status_code == 200 and not list(tmp_path.glob("fond-*")) and c.get("/api/health").json()["fond"] is None


def test_galerie_de_fonds(tmp_path):
    """Une image de la galerie se choisit sans perdre la photo gardée ; un nom inconnu ne mène à aucun fichier."""
    c = TestClient(create_app(str(tmp_path / "f.db"), lock=False))
    pick = lambda n: c.put("/api/fond", json={"choix": n})                                                         # noqa: E731
    js = (WEB / "app.js").read_text(encoding="utf-8")
    noms = re.findall(r'^  \["([a-z-]+)", "[^"]+", "([a-z]+)", \d+, \d+\],$', js, re.M)
    css = (WEB / "style.css").read_text(encoding="utf-8")
    assert len(noms) == 24 and {n for n, _ in noms} == {f.stem for f in (WEB / "fonds").glob("*.webp")} == {f.stem for f in (WEB / "fonds" / "p").glob("*.webp")}
    assert all(a == "bleu" or f'[data-accent="{a}"]' in css for _, a in noms)                                      # bleu : la couleur du thème
    assert pick("photo").status_code == 422                                                                        # aucune photo encore
    assert pick("lac").json() == {"g": "lac", "v": None, "d": 0} == c.get("/api/health").json()["fond"]
    assert c.get("/fonds/lac.webp").content[8:12] == b"WEBP"
    for bad in ("inconnu", "../style", "p/lac", "", "LAC"):
        assert pick(bad).status_code == 422
    v = c.put("/api/fond", json={"data": base64.b64encode(WEBP).decode(), "dim": 30}).json()
    assert v["g"] == "photo" and pick("dunes").json() == {**v, "g": "dunes"} and c.get("/api/fond").status_code == 200
    assert pick("sans").json()["g"] == "sans" and pick("photo").json() == v
    pick("dunes")
    assert c.delete("/api/fond").json() == {"g": "dunes", "v": None, "d": 0} and pick("sans").json() is None


def test_fonds_propres_a_une_installation(tmp_path, monkeypatch):
    """Un fond privé n'existe que là où son dossier est branché, derrière le verrou ; ailleurs, rien n'en paraît."""
    from finanza import fond
    c = TestClient(create_app(str(tmp_path / "f.db"), lock=False))
    pick = lambda n: c.put("/api/fond", json={"choix": n})                                                         # noqa: E731
    assert c.get("/api/fonds").json() == {} and pick("prive-essai").status_code == 422 and c.get("/api/fond/prive-essai").status_code == 404
    d = tmp_path / "prives"
    d.mkdir()
    (d / "essai.webp").write_bytes(WEBP)
    (d / "liste.json").write_text('[{"nom": "essai", "titre": "Essai", "accent": "or", "x": 70, "noir": 20}, {"nom": "../f", "titre": "", "accent": "or", "x": 1, "noir": 0}]', "utf-8")
    monkeypatch.setattr(fond, "PRIVES", d)
    assert list(c.get("/api/fonds").json()) == ["prive-essai"]
    f = pick("prive-essai").json()
    assert (f["p"]["a"], f["p"]["x"], f["p"]["d"]) == ("or", 70, 20) and c.get("/api/health").json()["fond"] == f
    r = c.get("/api/fond/prive-essai")
    assert r.content == WEBP and "immutable" in r.headers["cache-control"]
    for bad in ("prive-autre", "prive-..%2Ff", "lac"):
        assert c.get(f"/api/fond/{bad}").status_code == 404
    ferme = TestClient(create_app(str(tmp_path / "g.db"), lock=True))
    assert ferme.get("/api/fonds").status_code == ferme.get("/api/fond/prive-essai").status_code == 401
    monkeypatch.setattr(fond, "PRIVES", None)
    assert c.get("/api/health").json()["fond"] is None                                                             # dossier retiré : fond d'origine


def test_echeances_qui_concernent_l_utilisateur(tmp_path):
    c = TestClient(create_app(str(tmp_path / "f.db"), lock=False))
    per = lambda: next(x for x in c.get("/api/impots").json()["items"] if x["key"].endswith(":per"))                 # noqa: E731
    assert not per()["mine"]                                                                                         # aucun plan de retraite : la date reste au calendrier, sans rappel
    c.post("/api/accounts", json={"name": "PER", "type": "retraite", "balance": 100})
    assert per()["mine"]


def test_retirer_une_carte_en_disposition():
    """En disposition, le contenu des cartes ne réagit plus aux clics : la croix doit garder les siens."""
    css = (WEB / "style.css").read_text(encoding="utf-8")
    assert re.search(r"\.fzg-edit \.fzg > \[data-fzk\] > [^{]*\{[^}]*pointer-events: none", css)
    assert re.search(r"body\.fzg-edit \.cd-x \{[^}]*pointer-events: auto", css)


def test_modeles_de_page(tmp_path):
    c = TestClient(create_app(str(tmp_path / "f.db"), lock=False))
    def new(name):
        c.post("/api/pages", json={"name": name, "icon": "grid"})
        return c.get("/api/pages").json()[-1]["id"]
    for name, first in (("Épargne", "epargne"), ("CRYPTOS", "crypto"), ("Échéances", "echeances"), ("Vacances", "accueil")):
        pid = new(name)
        l = c.get(f"/api/pages/{pid}/modeles").json()                                                              # noqa: E741
        assert l[0]["id"] == first and l[0]["mine"] == (name != "Vacances") and len(l) == len(workspace.MODELES)
        assert c.get(f"/api/cards/{pid}").json() == []                                                              # rien n'est posé sans choix
        c.delete(f"/api/pages/{pid}")
    for mid, _n, _i, spec in workspace.MODELES:
        pid = new("Vide")
        cards = c.post(f"/api/pages/{pid}/modele", json={"modele": mid}).json()
        assert [x["type"] for x in cards] == [t for t, _w, _h in spec] and {x["type"] for x in cards} <= set(accounts.CARD_TYPES)
        assert sum(x["w"] * x["h"] for x in cards) % 12 == 0
        assert c.post(f"/api/pages/{pid}/modele", json={"modele": mid}).status_code == 422                          # une page remplie n'est jamais modifiée
        assert c.get(f"/api/cards/{pid}").json() == cards
        c.delete(f"/api/pages/{pid}")
    pid = new("Vide")
    assert c.post(f"/api/pages/{pid}/modele", json={"modele": "x"}).status_code == 422
    assert c.get("/api/pages/zzz/modeles").status_code == 404 and c.post("/api/pages/zzz/modele", json={"modele": "bourse"}).status_code == 404


def test_themes_connus_partout():
    """Un thème proposé dans Réglages existe côté serveur, au premier affichage et dans la feuille de style."""
    app, first, css = ((WEB / n).read_text(encoding="utf-8") for n in ("app.js", "theme.js", "style.css"))
    ids = re.findall(r'\{ id: "(\w+)", name: "[^"]+", light', app)
    assert set(ids) == set(workspace.THEMES) == set(re.findall(r'"(\w+)"', re.search(r"\[([^\]]+)\]\.includes\(t\)", first)[1]))
    assert all(f'[data-theme="{t}"]' in css for t in ids if t != "dark")


def test_tuiles_a_la_taille_du_texte():
    """Sur un grand écran le texte grossit : une case fixée en pixels laissait dépasser les badges."""
    css = (WEB / "style.css").read_text(encoding="utf-8")
    assert re.search(r"\.an-tiles \{[^}]*minmax\(min\([\d.]+rem, 100%\), 1fr\)", css)
    assert re.search(r"\.an-tile \{[^}]*grid-template-columns: minmax\(0, 1fr\)", css)
