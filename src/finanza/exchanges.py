"""Plateformes d'échange crypto, en lecture seule : Binance, Coinbase, Kraken, Bitpanda, OKX, KuCoin, Bitstamp, Bitvavo, Bybit,
Bitget, Gate, Gemini, Bitfinex et MEXC.

L'utilisateur crée sur la plateforme une clé d'API qui n'a que le droit de consulter. Finanza lit les soldes, rien d'autre :
aucun ordre, aucun retrait, aucun virement. Quand la plateforme permet de lire les droits d'une clé (Binance, Coinbase, Bybit,
Gemini, Bitfinex), une clé qui permet d'acheter, de vendre ou de retirer est refusée. Les clés sont gardées chiffrées (voir vault.py)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable, Optional

from .security import _G, _N, _affine, _inv, _jmul
from .sources import MAX_REPLY, SourceError, TIMEOUT, UA, Unreachable

EXCHANGES = {
    "binance": {"name": "Binance", "check": True, "fields": ["key", "secret"],
                "help": "Profil › Gestion des API › Créer une API (clé générée par le système). Ne coche que « Activer la lecture »."},
    "coinbase": {"name": "Coinbase", "check": True, "fields": ["key", "secret"],
                 "help": "coinbase.com/settings/api › Créer une clé d'API, type ECDSA, droit « View » seulement. Colle le nom de la clé "
                         "(organizations/…/apiKeys/…) et la clé privée (le texte qui commence par « BEGIN EC PRIVATE KEY »)."},
    "kraken": {"name": "Kraken", "check": False, "fields": ["key", "secret"],
               "help": "Paramètres › API › Créer une clé. Ne coche que « Query Funds » (consulter les fonds)."},
    "bitpanda": {"name": "Bitpanda", "check": False, "fields": ["key"],
                 "help": "Profil › Clé API › Nouvelle clé. Ne coche que « Lecture »."},
    "okx": {"name": "OKX", "check": False, "fields": ["key", "secret", "passphrase"],
            "help": "Profil › API › Créer une clé d'API. Droit « Lecture » seulement ; note la phrase secrète (passphrase) que tu choisis."},
    "kucoin": {"name": "KuCoin", "check": False, "fields": ["key", "secret", "passphrase"],
               "help": "Gestion des API › Créer une API. Ne coche que « Général » (lecture) ; note la phrase secrète (passphrase) que tu choisis."},
    "bitstamp": {"name": "Bitstamp", "check": False, "fields": ["key", "secret"],
                 "help": "Paramètres › API Access › Nouvelle clé. Ne coche que « Account balance », puis active la clé."},
    "bitvavo": {"name": "Bitvavo", "check": False, "fields": ["key", "secret"],
                "help": "Paramètres › API › Demander une nouvelle clé d'API. Ne coche que le droit de consulter (« View »), puis valide par e-mail."},
    "bybit": {"name": "Bybit", "check": True, "fields": ["key", "secret"],
              "help": "Profil › API › Créer une nouvelle clé, générée par le système. Choisis « Read-Only » (lecture seule)."},
    "bitget": {"name": "Bitget", "check": False, "fields": ["key", "secret", "passphrase"],
               "help": "Profil › Clés API › Créer une clé. Droit « Read-only » seulement ; note la phrase secrète (passphrase) que tu choisis."},
    "gateio": {"name": "Gate", "check": False, "fields": ["key", "secret"],
               "help": "Profil › Gestion des clés API › Créer une clé (API v4). Coche « Spot », en « Read Only »."},
    "gemini": {"name": "Gemini", "check": True, "fields": ["key", "secret"],
               "help": "Account › Settings › API › Create a new API key, portée « Primary ». Choisis le seul rôle « Auditor »."},
    "bitfinex": {"name": "Bitfinex", "check": True, "fields": ["key", "secret"],
                 "help": "Compte › API Keys › Create New Key. Garde les droits de lecture (« Get… ») et retire chaque droit d'écriture."},
    "mexc": {"name": "MEXC", "check": False, "fields": ["key", "secret"],
             "help": "Profil › Gestion des API › Créer une API. Ne coche que la lecture du compte spot (« View Account Details »)."},
}

FIATS = {"EUR", "USD", "GBP", "CHF", "JPY", "CAD", "AUD", "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "TRY", "BRL"}
COIN_IDS = {
    "BTC": "bitcoin", "XBT": "bitcoin", "ETH": "ethereum", "SOL": "solana", "BNB": "binancecoin", "XRP": "ripple",
    "ADA": "cardano", "DOGE": "dogecoin", "XDG": "dogecoin", "DOT": "polkadot", "POL": "polygon-ecosystem-token",
    "MATIC": "matic-network", "LTC": "litecoin", "LINK": "chainlink", "AVAX": "avalanche-2", "TRX": "tron", "ATOM": "cosmos",
    "XLM": "stellar", "USDT": "tether", "USDC": "usd-coin", "DAI": "dai", "EURC": "euro-coin", "SHIB": "shiba-inu",
    "UNI": "uniswap", "BCH": "bitcoin-cash", "ETC": "ethereum-classic", "NEAR": "near", "APT": "aptos", "ARB": "arbitrum",
    "OP": "optimism", "SUI": "sui", "TON": "the-open-network", "PEPE": "pepe", "XMR": "monero", "ALGO": "algorand",
    "FIL": "filecoin", "AAVE": "aave", "INJ": "injective-protocol", "HBAR": "hedera-hashgraph", "ICP": "internet-computer",
    "BEST": "bitpanda-ecosystem-token", "XTZ": "tezos", "EGLD": "elrond-erd-2", "KAS": "kaspa", "RNDR": "render-token",
    "RENDER": "render-token", "FET": "fetch-ai", "GRT": "the-graph", "SAND": "the-sandbox", "MANA": "decentraland",
}


class ExchangeError(SourceError):
    pass


def _http(method: str, url: str, headers: dict, body: Optional[bytes] = None):
    req = urllib.request.Request(url, data=body, method=method, headers={"User-Agent": UA, "Accept": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status, json.loads(r.read(MAX_REPLY).decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read(MAX_REPLY).decode("utf-8") or "{}")
        except ValueError:
            return e.code, {}
    except (urllib.error.URLError, TimeoutError, OSError):
        raise Unreachable("Plateforme injoignable. Réessaie plus tard.")      # le compte garde son dernier solde
    except ValueError:
        raise ExchangeError("Réponse illisible de la plateforme.")


# --- signature ES256 (Coinbase), sans bibliothèque ------------------------------------------------
def _ec_scalar(pem: str) -> int:
    pem = pem.replace("\\n", "\n").strip()
    m = re.search(r"-----BEGIN (?:EC )?PRIVATE KEY-----(.+?)-----END (?:EC )?PRIVATE KEY-----", pem, re.S)
    if not m:
        raise ValueError("Clé privée Coinbase attendue (le texte qui commence par « BEGIN EC PRIVATE KEY »).")
    der = base64.b64decode("".join(m.group(1).split()))
    i = der.find(b"\x02\x01\x01\x04\x20")               # version 1, puis la clé de 32 octets (SEC1, aussi dans PKCS#8)
    if i < 0:
        raise ValueError("Clé Coinbase non reconnue : choisis le type ECDSA en créant la clé.")
    return int.from_bytes(der[i + 5:i + 37], "big")


def es256_sign(d: int, msg: bytes) -> bytes:
    z = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    while True:
        k = secrets.randbelow(_N - 1) + 1
        r = _affine(_jmul(_G, k))[0] % _N
        s = _inv(k, _N) * (z + r * d) % _N
        if r and s:
            return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def _b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def coinbase_jwt(key: str, pem: str, method: str, host: str, path: str) -> str:
    now = int(time.time())
    head = {"alg": "ES256", "kid": key, "nonce": secrets.token_hex(16), "typ": "JWT"}
    body = {"sub": key, "iss": "cdp", "nbf": now, "exp": now + 120, "uri": f"{method} {host}{path}"}
    signing = f"{_b64u(json.dumps(head).encode())}.{_b64u(json.dumps(body).encode())}"
    return f"{signing}.{_b64u(es256_sign(_ec_scalar(pem), signing.encode()))}"


# --- lecture des soldes ---------------------------------------------------------------------------
class Exchanges:
    def __init__(self, http: Optional[Callable] = None):
        self.http = http or _http

    def _fail(self, ex: str, status: int, d) -> None:
        name = EXCHANGES[ex]["name"]
        if status in (401, 403) or (isinstance(d, dict) and d.get("code") in (-2008, -2014, -2015, -1022)):
            what = "la clé, le secret" if "secret" in EXCHANGES[ex]["fields"] else "la clé"
            raise ExchangeError(f"{name} refuse la clé : vérifie {what} et le droit de lecture.")
        if status == 429:
            raise ExchangeError(f"{name} : trop de demandes, réessaie dans quelques minutes.")
        raise ExchangeError(f"{name} a répondu {status}.")

    # Binance
    def _binance(self, c: dict, method: str, path: str, params: Optional[dict] = None):
        q = urllib.parse.urlencode({**(params or {}), "recvWindow": 10000, "timestamp": int(time.time() * 1000)})
        sig = hmac.new(c["secret"].encode(), q.encode(), hashlib.sha256).hexdigest()
        st, d = self.http(method, f"https://api.binance.com{path}?{q}&signature={sig}", {"X-MBX-APIKEY": c["key"]})
        if st != 200:
            self._fail("binance", st, d)
        return d

    def binance(self, c: dict) -> list[tuple[str, float]]:
        r = self._binance(c, "GET", "/sapi/v1/account/apiRestrictions")
        risky = [k for k in ("enableWithdrawals", "enableSpotAndMarginTrading", "enableMargin", "enableFutures", "enableInternalTransfer",
                             "permitsUniversalTransfer", "enableVanillaOptions", "enablePortfolioMarginTrading") if r.get(k)]
        if risky:
            raise ExchangeError("Cette clé Binance permet d'acheter, de vendre ou de retirer. Crée une clé avec « Activer la lecture » seulement.")
        out = [(b["asset"], float(b["free"]) + float(b["locked"])) for b in self._binance(c, "GET", "/api/v3/account", {"omitZeroBalances": "true"}).get("balances", [])]
        try:
            out += [(b["asset"], float(b["free"]) + float(b.get("locked") or 0) + float(b.get("freeze") or 0))
                    for b in self._binance(c, "POST", "/sapi/v1/asset/get-funding-asset")]
            earn = self._binance(c, "GET", "/sapi/v1/simple-earn/flexible/position", {"size": 100})
            out += [(r["asset"], float(r["totalAmount"])) for r in earn.get("rows", [])]
        except ExchangeError:
            pass                                          # portefeuille Financement ou Earn indisponible : le Spot suffit
        return out

    # Coinbase
    def _coinbase(self, c: dict, path: str):
        host = "api.coinbase.com"
        tok = coinbase_jwt(c["key"], c["secret"], "GET", host, path.split("?")[0])
        st, d = self.http("GET", f"https://{host}{path}", {"Authorization": f"Bearer {tok}"})
        if st != 200:
            self._fail("coinbase", st, d)
        return d

    def coinbase(self, c: dict) -> list[tuple[str, float]]:
        p = self._coinbase(c, "/api/v3/brokerage/key_permissions")
        if p.get("can_trade") or p.get("can_transfer"):
            raise ExchangeError("Cette clé Coinbase permet d'échanger ou de transférer. Crée une clé avec le droit « View » seulement.")
        out, cursor = [], ""
        for _ in range(10):
            d = self._coinbase(c, "/api/v3/brokerage/accounts?limit=250" + (f"&cursor={urllib.parse.quote(cursor)}" if cursor else ""))
            for a in d.get("accounts", []):
                q = float((a.get("available_balance") or {}).get("value") or 0) + float((a.get("hold") or {}).get("value") or 0)
                out.append((a.get("currency", ""), q))
            cursor = d.get("cursor") or ""
            if not d.get("has_next"):
                break
        return out

    # Kraken
    def kraken(self, c: dict) -> list[tuple[str, float]]:
        path, nonce = "/0/private/Balance", str(int(time.time() * 1000))
        post = urllib.parse.urlencode({"nonce": nonce})
        try:
            secret = base64.b64decode(c["secret"])
        except Exception:                                 # noqa: BLE001
            raise ValueError("Secret Kraken illisible : copie-le en entier.")
        sig = hmac.new(secret, path.encode() + hashlib.sha256((nonce + post).encode()).digest(), hashlib.sha512)
        st, d = self.http("POST", "https://api.kraken.com" + path, {"API-Key": c["key"], "API-Sign": base64.b64encode(sig.digest()).decode(),
                                                                     "Content-Type": "application/x-www-form-urlencoded"}, post.encode())
        if st != 200 or d.get("error"):
            err = " ".join(d.get("error") or [])
            if "Permission" in err or "Invalid key" in err or "Invalid signature" in err:
                raise ExchangeError("Kraken refuse la clé : vérifie la clé, le secret et le droit « Query Funds ».")
            self._fail("kraken", st, d)
        return [(k, float(v)) for k, v in (d.get("result") or {}).items()]

    # OKX
    def okx(self, c: dict) -> list[tuple[str, float]]:
        path = "/api/v5/account/balance"
        ts = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + ".000Z"
        sig = base64.b64encode(hmac.new(c["secret"].encode(), (ts + "GET" + path).encode(), hashlib.sha256).digest()).decode()
        st, d = self.http("GET", "https://www.okx.com" + path, {"OK-ACCESS-KEY": c["key"], "OK-ACCESS-SIGN": sig,
                                                                "OK-ACCESS-TIMESTAMP": ts, "OK-ACCESS-PASSPHRASE": c.get("passphrase", "")})
        if st != 200 or str(d.get("code", "0")) != "0":
            if str(d.get("code")) in ("50111", "50113", "50105", "50103"):
                raise ExchangeError("OKX refuse la clé : vérifie la clé, le secret, la phrase secrète et le droit de lecture.")
            self._fail("okx", st, d)
        return [(x.get("ccy"), float(x.get("cashBal") or x.get("eq") or 0)) for acc in d.get("data") or [] for x in acc.get("details") or []]

    # KuCoin
    def kucoin(self, c: dict) -> list[tuple[str, float]]:
        path, ts = "/api/v1/accounts", str(int(time.time() * 1000))
        sign = lambda m: base64.b64encode(hmac.new(c["secret"].encode(), m.encode(), hashlib.sha256).digest()).decode()  # noqa: E731
        st, d = self.http("GET", "https://api.kucoin.com" + path, {"KC-API-KEY": c["key"], "KC-API-SIGN": sign(ts + "GET" + path),
                                                                   "KC-API-TIMESTAMP": ts, "KC-API-PASSPHRASE": sign(c.get("passphrase", "")),
                                                                   "KC-API-KEY-VERSION": "2"})
        if st != 200 or str(d.get("code", "200000")) != "200000":
            if str(d.get("code")) in ("400003", "400004", "400005", "400006", "400007"):
                raise ExchangeError("KuCoin refuse la clé : vérifie la clé, le secret, la phrase secrète et le droit de lecture.")
            self._fail("kucoin", st, d)
        return [(x.get("currency"), float(x.get("balance") or 0)) for x in d.get("data") or []]

    # Bitstamp
    def bitstamp(self, c: dict) -> list[tuple[str, float]]:
        path, nonce, ts = "/api/v2/account_balances/", secrets.token_hex(18), str(int(time.time() * 1000))
        msg = f"BITSTAMP {c['key']}POSTwww.bitstamp.net{path}{nonce}{ts}v2"
        sig = hmac.new(c["secret"].encode(), msg.encode(), hashlib.sha256).hexdigest().upper()
        st, d = self.http("POST", "https://www.bitstamp.net" + path, {"X-Auth": f"BITSTAMP {c['key']}", "X-Auth-Signature": sig,
                                                                       "X-Auth-Nonce": nonce, "X-Auth-Timestamp": ts, "X-Auth-Version": "v2"})
        if st != 200 or not isinstance(d, list):
            self._fail("bitstamp", st, d)
        return [(x.get("currency"), float(x.get("total") or 0)) for x in d]

    # Bitpanda
    def bitpanda(self, c: dict) -> list[tuple[str, float]]:
        out = []
        for path, sym in (("/v1/wallets", "cryptocoin_symbol"), ("/v1/fiatwallets", "fiat_symbol")):
            st, d = self.http("GET", "https://api.bitpanda.com" + path, {"X-Api-Key": c["key"]})
            if st != 200:
                self._fail("bitpanda", st, d)
            for w in d.get("data", []):
                at = w.get("attributes") or {}
                if not at.get("deleted"):
                    out.append((at.get(sym, ""), float(at.get("balance") or 0)))
        return out

    # Bitvavo
    def bitvavo(self, c: dict) -> list[tuple[str, float]]:
        path, ts = "/v2/balance", str(int(time.time() * 1000))
        sig = hmac.new(c["secret"].encode(), (ts + "GET" + path).encode(), hashlib.sha256).hexdigest()
        st, d = self.http("GET", "https://api.bitvavo.com" + path, {"Bitvavo-Access-Key": c["key"], "Bitvavo-Access-Signature": sig,
                                                                    "Bitvavo-Access-Timestamp": ts, "Bitvavo-Access-Window": "10000"})
        if st != 200 or not isinstance(d, list):
            self._fail("bitvavo", st, d)
        return [(x.get("symbol"), float(x.get("available") or 0) + float(x.get("inOrder") or 0)) for x in d]

    # Bybit
    def _bybit(self, c: dict, path: str, q: str = "") -> dict:
        ts, win = str(int(time.time() * 1000)), "10000"
        sig = hmac.new(c["secret"].encode(), (ts + c["key"] + win + q).encode(), hashlib.sha256).hexdigest()
        st, d = self.http("GET", f"https://api.bybit.com{path}" + (f"?{q}" if q else ""), {"X-BAPI-API-KEY": c["key"], "X-BAPI-SIGN": sig,
                                                                                         "X-BAPI-TIMESTAMP": ts, "X-BAPI-RECV-WINDOW": win})
        if st != 200 or d.get("retCode"):
            if d.get("retCode") in (10003, 10004, 10005, 10010, 33004):
                raise ExchangeError("Bybit refuse la clé : vérifie la clé, le secret et le droit de lecture.")
            self._fail("bybit", st, d)
        return d.get("result") or {}

    def bybit(self, c: dict) -> list[tuple[str, float]]:
        if self._bybit(c, "/v5/user/query-api").get("readOnly") != 1:
            raise ExchangeError("Cette clé Bybit ne se limite pas à la lecture. Crée une clé « Read-Only ».")
        out = [(x.get("coin"), float(x.get("walletBalance") or 0)) for a in self._bybit(c, "/v5/account/wallet-balance", "accountType=UNIFIED").get("list") or [] for x in a.get("coin") or []]
        try:
            fund = self._bybit(c, "/v5/asset/transfer/query-account-coins-balance", "accountType=FUND")
            out += [(x.get("coin"), float(x.get("walletBalance") or 0)) for x in fund.get("balance") or []]
        except ExchangeError:
            pass                                          # compte de financement fermé à cette clé : le compte principal suffit
        return out

    # Bitget
    def bitget(self, c: dict) -> list[tuple[str, float]]:
        path, ts = "/api/v2/spot/account/assets", str(int(time.time() * 1000))
        sig = base64.b64encode(hmac.new(c["secret"].encode(), (ts + "GET" + path).encode(), hashlib.sha256).digest()).decode()
        st, d = self.http("GET", "https://api.bitget.com" + path, {"ACCESS-KEY": c["key"], "ACCESS-SIGN": sig, "ACCESS-TIMESTAMP": ts,
                                                                   "ACCESS-PASSPHRASE": c.get("passphrase", ""), "locale": "en-US"})
        if st != 200 or str(d.get("code", "00000")) != "00000":
            if str(d.get("code")) in ("40006", "40009", "40011", "40012", "40014", "40018", "40037"):
                raise ExchangeError("Bitget refuse la clé : vérifie la clé, le secret, la phrase secrète et le droit de lecture.")
            self._fail("bitget", st, d)
        return [(x.get("coin"), sum(float(x.get(k) or 0) for k in ("available", "frozen", "locked"))) for x in d.get("data") or []]

    # Gate
    def gateio(self, c: dict) -> list[tuple[str, float]]:
        path, ts = "/api/v4/spot/accounts", str(int(time.time()))
        msg = f"GET\n{path}\n\n{hashlib.sha512(b'').hexdigest()}\n{ts}"
        sig = hmac.new(c["secret"].encode(), msg.encode(), hashlib.sha512).hexdigest()
        st, d = self.http("GET", "https://api.gateio.ws" + path, {"KEY": c["key"], "Timestamp": ts, "SIGN": sig})
        if st != 200 or not isinstance(d, list):
            self._fail("gateio", st, d)
        return [(x.get("currency"), float(x.get("available") or 0) + float(x.get("locked") or 0)) for x in d]

    # Gemini
    def _gemini(self, c: dict, path: str):
        body = base64.b64encode(json.dumps({"request": path, "nonce": str(time.time_ns() // 1_000_000)}).encode())
        sig = hmac.new(c["secret"].encode(), body, hashlib.sha384).hexdigest()
        st, d = self.http("POST", "https://api.gemini.com" + path, {"X-GEMINI-APIKEY": c["key"], "X-GEMINI-PAYLOAD": body.decode(), "X-GEMINI-SIGNATURE": sig,
                                                                    "Content-Type": "text/plain", "Cache-Control": "no-cache"}, b"")
        if st != 200:
            if isinstance(d, dict) and d.get("reason") in ("InvalidSignature", "MissingRole", "InvalidApiKey"):
                raise ExchangeError("Gemini refuse la clé : vérifie la clé, le secret et le rôle « Auditor ».")
            self._fail("gemini", st, d)
        return d

    def gemini(self, c: dict) -> list[tuple[str, float]]:
        r = self._gemini(c, "/v1/roles")
        if not r.get("isAuditor") or r.get("isTrader") or r.get("isFundManager"):
            raise ExchangeError("Cette clé Gemini ne se limite pas à la lecture. Crée une clé avec le seul rôle « Auditor ».")
        time.sleep(0.01)                                  # chaque demande porte un numéro plus grand que la précédente
        return [(x.get("currency"), float(x.get("amount") or 0)) for x in self._gemini(c, "/v1/balances")]

    # Bitfinex
    def _bitfinex(self, c: dict, path: str) -> list:
        nonce = str(time.time_ns() // 1000)
        sig = hmac.new(c["secret"].encode(), f"/api/v2/{path}{nonce}{{}}".encode(), hashlib.sha384).hexdigest()
        st, d = self.http("POST", "https://api.bitfinex.com/v2/" + path, {"bfx-apikey": c["key"], "bfx-nonce": nonce, "bfx-signature": sig, "Content-Type": "application/json"}, b"{}")
        if st != 200 or not isinstance(d, list):
            if isinstance(d, list) and len(d) > 1 and d[1] in (10100, 10111, 10112, 10113, 10114):
                raise ExchangeError("Bitfinex refuse la clé : vérifie la clé, le secret et le droit de lecture.")
            self._fail("bitfinex", st, d)
        return d

    def bitfinex(self, c: dict) -> list[tuple[str, float]]:
        write = [p[0] for p in self._bitfinex(c, "auth/r/permissions") if isinstance(p, list) and len(p) > 2 and p[2]]
        if any(p in ("orders", "positions", "funding", "wallets", "withdraw", "ui_withdraw", "bfxpay", "account", "settings") for p in write):
            raise ExchangeError("Cette clé Bitfinex permet d'acheter, de vendre ou de retirer. Crée une clé avec les droits de lecture seulement.")
        return [(w[1], float(w[2] or 0)) for w in self._bitfinex(c, "auth/r/wallets")]

    # MEXC
    def mexc(self, c: dict) -> list[tuple[str, float]]:
        q = urllib.parse.urlencode({"recvWindow": 10000, "timestamp": int(time.time() * 1000)})
        sig = hmac.new(c["secret"].encode(), q.encode(), hashlib.sha256).hexdigest()
        st, d = self.http("GET", f"https://api.mexc.com/api/v3/account?{q}&signature={sig}", {"X-MEXC-APIKEY": c["key"]})
        if st != 200:
            if isinstance(d, dict) and d.get("code") in (10072, 700002, 700007):
                raise ExchangeError("MEXC refuse la clé : vérifie la clé, le secret et le droit de lecture.")
            self._fail("mexc", st, d)
        return [(b.get("asset"), float(b.get("free") or 0) + float(b.get("locked") or 0)) for b in d.get("balances") or []]

    def balances(self, ex: str, creds: dict) -> list[tuple[str, float]]:
        if ex not in EXCHANGES:
            raise ValueError("Plateforme inconnue.")
        raw = getattr(self, ex)(creds)
        total: dict[str, float] = {}
        for asset, q in raw:
            sym = normalize(ex, asset)
            if sym and q > 0:
                total[sym] = total.get(sym, 0) + q
        return sorted(total.items())


def normalize(ex: str, asset: str) -> str:
    a = (asset or "").upper().strip()
    if ex == "kraken":
        a = a.split(".")[0]                               # XBT.F, ETH2.S, DOT.S : avoirs en récompense ou en staking
        if a == "ETH2":
            a = "ETH"
        if len(a) == 4 and a[0] in "XZ" and (a[1:] in COIN_IDS or a[1:] in FIATS):
            a = a[1:]
    if ex == "binance" and a.startswith("LD") and len(a) > 3 and a[2:] in COIN_IDS and a not in COIN_IDS:
        a = a[2:]                                         # anciens produits Earn (LDBTC)
    if ex == "bitfinex":
        a = {"UST": "USDT", "UDC": "USDC", "IOT": "IOTA", "DSH": "DASH"}.get(a, a)
    return "BTC" if a == "XBT" else a
