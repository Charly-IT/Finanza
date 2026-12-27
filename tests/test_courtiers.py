"""Courtiers et banques à clé de lecture, et plateformes crypto ajoutées (réseau simulé, chiffres inventés)."""
import base64
import hashlib
import hmac
import json

import pytest

from finanza.courtiers import SERVICES
from finanza.exchanges import EXCHANGES, Exchanges, ExchangeError
from tests.test_sources import _c

T212 = {"/api/v0/equity/account/summary": {"id": 7, "currency": "EUR", "cash": {"availableToTrade": 40, "reservedForOrders": 5, "inPies": 5}},
        "/api/v0/equity/positions": [
            {"quantity": 2, "instrument": {"ticker": "AAPL_US_EQ", "name": "Apple", "isin": "US0378331005", "currency": "USD"}, "walletImpact": {"currency": "EUR", "currentValue": 160, "totalCost": 100}},
            {"quantity": 3, "instrument": {"ticker": "XXXl_EQ", "name": "Fonds irlandais", "isin": "IE0000000002", "currency": "GBX"}, "walletImpact": {"currency": "EUR", "currentValue": 90, "totalCost": 120}}]}


def server(replies, seen=None):
    def http(method, url, headers, body=None):
        host, _, path = url.removeprefix("https://").partition("/")
        if seen is not None:
            seen.append((method, host, "/" + path, headers, body))
        r = replies.get("/" + path.split("?")[0], (404, {}))
        r = r(path, headers) if callable(r) else r
        return r if isinstance(r, tuple) else (200, r)
    return http


def app(tmp_path, replies, seen=None):
    c = _c(tmp_path)
    c.post("/api/sources/frankfurter")
    c.app.state.courtiers.http = server(replies, seen)
    return c


def named(c):
    return {a["name"]: c.get(f"/api/accounts/{a['id']}").json() for a in c.get("/api/accounts").json()}


def test_trading212(tmp_path):
    seen: list = []
    c = app(tmp_path, dict(T212), seen)
    key = {"key": "CLE-A", "secret": "SECRET-B"}
    assert c.put("/api/courtiers/trading212", json=key).status_code == 422 and not seen                     # lecture seule à confirmer
    assert c.put("/api/courtiers/trading212", json={"key": "CLE-A", "readonly": True}).status_code == 422
    s = c.put("/api/courtiers/trading212", json={**key, "readonly": True})
    assert s.status_code == 200 and s.json()["on"] and len(s.json()["accounts"]) == 1
    a = named(c)["Trading 212"]
    assert a["type"] == "bourse" and a["feed"]["id"] == "trading212" and a["cash"] == {"EUR": 50}
    apple, fund = a["positions"]
    assert apple["kind"] == "bourse" and apple["symbol"] == "AAPL" and apple["pru"] == 50 and apple["pru_cur"] == "EUR"
    assert fund["kind"] == "fixe" and fund["worth"] == 90
    assert {(m, h) for m, h, *_ in seen} == {("GET", "live.trading212.com")}
    assert seen[0][3]["Authorization"] == "Basic " + base64.b64encode(b"CLE-A:SECRET-B").decode()
    assert "SECRET-B" not in json.dumps(c.get("/api/export").json()) + json.dumps(c.get("/api/courtiers").json())
    n = len(seen)
    c.app.state.courtiers.sync()
    assert len(seen) == n                                                                                 # une lecture par heure
    r = c.delete("/api/courtiers/trading212").json()
    assert not r["on"] and not r["accounts"] and "feed" not in named(c)["Trading 212"]                    # le compte reste


def test_cle_refusee(tmp_path):
    c = app(tmp_path, {"/api/v1/accounts": (401, {})})
    r = c.put("/api/courtiers/up", json={"key": "mauvaise"})
    assert r.status_code in (422, 502) and "Up refuse la clé" in r.json()["detail"]
    assert not next(x for x in c.get("/api/courtiers").json() if x["id"] == "up")["on"] and not c.get("/api/accounts").json()
    assert c.put("/api/courtiers/inconnu", json={}).status_code == 422 and c.delete("/api/courtiers/inconnu").status_code == 422


def test_etoro(tmp_path):
    pnl = {"clientPortfolio": {"credit": 25, "positions": [
        {"instrumentID": 1, "isBuy": True, "leverage": 1, "units": 1, "amount": 60, "unrealizedPnL": {"pnL": 40}},
        {"instrumentId": 1, "isBuy": True, "leverage": 1, "units": 1, "amount": 80, "pnL": 20},
        {"instrumentId": 1, "isBuy": False, "leverage": 5, "units": 3, "amount": 30, "pnL": -10},
        {"instrumentId": 2, "isBuy": True, "leverage": 1, "units": 0.5, "amount": 10, "pnL": 2}],
        "mirrors": [{"parentUsername": "copie", "availableAmount": 5, "positions": [{"amount": 10, "pnL": 5, "units": 1}]}]}}
    inst = {"instrumentDisplayDatas": [{"instrumentID": 1, "instrumentDisplayName": "Apple", "symbolFull": "AAPL", "instrumentTypeID": 5},
                                       {"instrumentID": 2, "instrumentDisplayName": "Pétrole", "symbolFull": "OIL", "instrumentTypeID": 2}]}
    seen: list = []
    c = app(tmp_path, {"/api/v1/trading/info/real/pnl": pnl, "/api/v1/market-data/instruments": inst}, seen)
    assert c.put("/api/courtiers/etoro", json={"key": "pub", "secret": "moi", "readonly": True}).status_code == 200
    a = named(c)["eToro"]
    by = {(p["kind"], p["name"]): p for p in a["positions"]}
    rate = c.app.state.sources.convert(1, "USD", "EUR")
    assert by["bourse", "Apple"]["qty"] == 2 and by["bourse", "Apple"]["symbol"] == "AAPL" and by["bourse", "Apple"]["pru"] == 70
    assert by["fixe", "Apple"]["worth"] == round(20 * rate, 2)                                             # à découvert : la valeur donnée par eToro
    assert by["fixe", "Pétrole"]["worth"] == round(12 * rate, 2) and by["fixe", "copie"]["worth"] == round(20 * rate, 2)
    assert a["cash"] == {"USD": 25} and all(m == "GET" for m, *_ in seen) and seen[0][3]["x-api-key"] == "pub"


def test_banques(tmp_path):
    uid = "11111111-2222-3333-4444-555555555555"
    more = "https://api.up.com.au/api/v1/accounts?page[after]=x"
    up = lambda path, h: {"data": [{"id": "b", "attributes": {"displayName": "Vacances", "accountType": "SAVER", "balance": {"currencyCode": "EUR", "value": "20.50"}}}], "links": {"next": "https://ailleurs.example/api"}} if "after" in path else \
        {"data": [{"id": "a", "attributes": {"displayName": "Courant", "accountType": "TRANSACTIONAL", "balance": {"currencyCode": "EUR", "value": "100.00"}}}], "links": {"next": more}}      # noqa: E731
    c = app(tmp_path, {"/api/v1/accounts": up, "/api/v2/accounts": {"accounts": [{"accountUid": uid, "name": "Personal", "currency": "GBP", "accountType": "PRIMARY"}]},
                       f"/api/v2/accounts/{uid}/balance": {"effectiveBalance": {"currency": "EUR", "minorUnits": 1234}},
                       "/v1/accounts": {"items": [{"_id": "acc_1", "name": "Carte", "type": "CREDITCARD", "status": "ACTIVE", "connection": {"name": "Banque Exemple"}, "balance": {"current": -30, "currency": "EUR"}},
                                                  {"_id": "acc_2", "name": "Points", "type": "REWARDS", "status": "ACTIVE", "balance": {"current": 900, "currency": "PTS"}}]}})
    assert c.put("/api/courtiers/up", json={"key": "x"}).status_code == 200
    assert c.put("/api/courtiers/starling", json={"key": "x", "readonly": True}).status_code == 200
    assert c.put("/api/courtiers/akahu", json={"key": "app", "secret": "user"}).status_code == 200
    a = named(c)
    assert {n: (x["type"], x["balance"]) for n, x in a.items()} == {"Courant": ("courant", 100), "Vacances": ("livret", 20.5), "Personal": ("courant", 12.34), "Carte": ("emprunt", 30)}
    assert a["Carte"]["institution"] == "Banque Exemple"
    assert c.get("/api/reglages").json()["feeds"]["up"] in ("on", "check")
    # supprimé ici, un compte n'est pas recréé à la lecture suivante
    c.delete(f"/api/accounts/{a['Vacances']['id']}")
    c.post("/api/courtiers/up/sync")
    assert "Vacances" not in named(c)


def test_panne_passagere(tmp_path):
    c = app(tmp_path, dict(T212))
    c.put("/api/courtiers/trading212", json={"key": "a", "secret": "b", "readonly": True})
    k = c.app.state.courtiers
    k.http = server({p: (503, {}) for p in T212})
    k._up("trading212", tried=0, at=k._st("trading212")["at"] - 4000)
    assert k.read("trading212")["error"] is None and named(c)["Trading 212"]["positions"]
    k._up("trading212", tried=0, at=k._st("trading212")["at"] - 20000)
    assert "ne répond pas" in k.read("trading212")["error"]


def test_plateformes_ajoutees():
    seen: list = []
    ex = Exchanges(server({
        "/v2/balance": [{"symbol": "BTC", "available": "1", "inOrder": "0.5"}],
        "/v5/user/query-api": {"retCode": 0, "result": {"readOnly": 1}},
        "/v5/account/wallet-balance": {"retCode": 0, "result": {"list": [{"coin": [{"coin": "ETH", "walletBalance": "2"}]}]}},
        "/v5/asset/transfer/query-account-coins-balance": {"retCode": 0, "result": {"balance": [{"coin": "ETH", "walletBalance": "1"}]}},
        "/api/v2/spot/account/assets": {"code": "00000", "data": [{"coin": "SOL", "available": "3", "frozen": "1", "locked": "0"}]},
        "/api/v4/spot/accounts": [{"currency": "XRP", "available": "5", "locked": "1"}],
        "/v1/roles": {"isAuditor": True, "isTrader": False, "isFundManager": False}, "/v1/balances": [{"currency": "BTC", "amount": "0.2"}],
        "/v2/auth/r/permissions": [["wallets", 1, 0], ["orders", 1, 0]], "/v2/auth/r/wallets": [["exchange", "UST", 10, 0, 10], ["funding", "BTC", 1, 0, 1]],
        "/api/v3/account": {"balances": [{"asset": "ADA", "free": "7", "locked": "0"}]}}, seen))
    c = {"key": "k", "secret": "s", "passphrase": "p"}
    want = {"bitvavo": [("BTC", 1.5)], "bybit": [("ETH", 3.0)], "bitget": [("SOL", 4.0)], "gateio": [("XRP", 6.0)], "gemini": [("BTC", 0.2)],
            "bitfinex": [("BTC", 1.0), ("USDT", 10.0)], "mexc": [("ADA", 7.0)]}
    assert {n: ex.balances(n, c) for n in want} == want
    _, _, path, h, _ = next(x for x in seen if x[1] == "api.gateio.ws")
    msg = f"GET\n{path}\n\n{hashlib.sha512(b'').hexdigest()}\n{h['Timestamp']}"
    assert h["SIGN"] == hmac.new(b"s", msg.encode(), hashlib.sha512).hexdigest()
    assert not any("s" == v or "p" == v for x in seen if x[1] != "api.bitget.com" for v in x[3].values())              # le secret signe, il ne part jamais


@pytest.mark.parametrize("name,replies", [("bybit", {"/v5/user/query-api": {"retCode": 0, "result": {"readOnly": 0}}}),
                                          ("gemini", {"/v1/roles": {"isAuditor": False, "isTrader": True, "isFundManager": False}}),
                                          ("bitfinex", {"/v2/auth/r/permissions": [["orders", 1, 1]]})])
def test_cle_trop_large_refusee(name, replies):
    with pytest.raises(ExchangeError, match="Cette clé"):
        Exchanges(server(replies)).balances(name, {"key": "k", "secret": "s"})


def test_plateforme_sans_compte(tmp_path):
    c = _c(tmp_path)
    c.post("/api/sources/coingecko")
    c.app.state.sources.exchanges.http = server({"/v2/balance": (401, {})})
    body = {"key": "k", "secret": "s", "readonly": True}
    assert c.post("/api/exchanges/bitvavo", json=body).status_code == 422 and not c.get("/api/accounts").json()        # clé refusée : aucun compte vide
    c.app.state.sources.exchanges.http = server({"/v2/balance": [{"symbol": "BTC", "available": "0.1", "inOrder": "0"}]})
    a = c.post("/api/exchanges/bitvavo", json=body).json()
    assert a["name"] == "Bitvavo" and a["type"] == "crypto" and a["exchange"]["id"] == "bitvavo" and a["balance"] == 5000


def test_que_de_la_lecture():
    """Le code n'appelle aucune adresse qui passe un ordre ou déplace de l'argent."""
    from pathlib import Path
    src = "".join((Path(__file__).parents[1] / "src/finanza" / f).read_text(encoding="utf-8") for f in ("courtiers.py", "exchanges.py"))
    for bad in ("/orders", "/order/", "/withdraw", "/transfers/", "auth/w/", "market-open-orders", '"PUT"', '"DELETE"'):
        assert bad not in src, bad
    assert all(x["host"] for x in SERVICES.values()) and len(EXCHANGES) == 14
