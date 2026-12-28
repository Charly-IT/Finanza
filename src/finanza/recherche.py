"""Barre de recherche : comptes, opérations, objectifs et titres. Tout est cherché sur ce PC, rien de ce qui est tapé n'en sort."""
from .analyse import tendances as td
from .analyse.idees import companies
from .budget import nice, norm

MAX = 6


def cherche(q: str, db, comptes: list[dict], cryptos: list[dict]) -> dict:
    """Ce qui commence par le texte passe avant ce qui le contient."""
    n = norm(q or "").strip()
    if len(n) < 2:
        return {"comptes": [], "operations": [], "objectifs": [], "titres": [], "cryptos": []}

    def tri(rows, *noms):
        def rang(r):
            mots = [norm(str(r.get(k) or "")) for k in noms]
            return 0 if any(m == n for m in mots) else 1 if any(m.startswith(n) for m in mots) else 2 if any(f" {n}" in m for m in mots) else 3 if any(n in m for m in mots) else 9
        return [r for k, r in sorted(((rang(r), r) for r in rows), key=lambda x: x[0]) if k < 9][:MAX]
    noms = {t: x for t, (x, _) in companies().items()}
    for r in (db.kv_get(td.KEY, None) or {}).get("etf") or []:
        noms.setdefault(r["ticker"], r.get("name") or r["ticker"])
    for r in db.kv_get("suivi", None) or []:
        if r.get("ticker"):
            noms.setdefault(r["ticker"], r.get("name") or r["ticker"])
    ops = [{"id": t.get("id"), "date": t["date"], "amount": t["amount"], "name": nice(t["label"]), "label": t["label"]} for t in db.kv_get("tx", None) or []]
    ops = sorted((o for o in ops if n in norm(o["label"]) or n in norm(o["name"])), key=lambda o: o["date"], reverse=True)
    return {"comptes": [{k: a.get(k) for k in ("id", "name", "institution", "type")} for a in tri(comptes, "name", "institution")],
            "operations": [{k: o[k] for k in ("date", "amount", "name")} for o in ops[:MAX]], "nb": len(ops),
            "objectifs": [{"name": g.get("name")} for g in tri(db.kv_get("goals", None) or [], "name")],
            "titres": tri([{"ticker": t, "name": x} for t, x in noms.items()], "ticker", "name"),
            "cryptos": tri([{k: c.get(k) for k in ("id", "symbol", "name")} for c in cryptos], "symbol", "name")}
