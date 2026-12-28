/* Finanza : la barre de recherche. Pages, réglages, comptes, opérations, titres et cryptos ; tout est cherché sur ce PC. Préfixe re. */
const RE = { n: 0 };
const rePlain = (s) => String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/’/g, "'");
/* Ce qui s'ouvre dans Finanza : les pages, les outils affichés et leurs onglets, les réglages */
function rePlaces() {
  const out = state.pages.map((p) => ({ t: p.name, i: p.icon, h: `#/p/${encodeURIComponent(p.id)}` })), sub = { budget: BU_TABS, analyse: AN_TABS, crypto: CY_TABS };
  ouList().filter(([k]) => ouShown(k)).forEach(([k, t]) => {
    out.push({ t: tr(t.title), a: t.was, i: t.icon, h: `#/${k}` });
    (sub[k] || []).forEach(([s, n, was]) => out.push({ t: tr(n), a: was, s: tr(t.title), i: t.icon, h: `#/${k}/${s}` }));
  });
  out.push({ t: tr("Alertes"), i: "bell", h: "#/alertes" }, { t: tr("Réglages"), i: "gear", h: "#/reglages" });
  Object.entries(RG).forEach(([k, [n]]) => out.push({ t: tr(n), s: tr("Réglages"), i: "gear", h: `#/reglages/${k}` }));
  return out;
}
function reFind(w, l) {
  const at = (x) => { const t = rePlain(x.t); return t === w ? 0 : t.startsWith(w) ? 1 : t.includes(` ${w}`) ? 2 : t.includes(w) ? 3 : rePlain(x.s).startsWith(w) || rePlain(x.a).startsWith(w) ? 4 : 9; };
  return l.map((x) => [at(x), x]).filter(([k]) => k < 9).sort((a, b) => a[0] - b[0]).map(([, x]) => x).slice(0, 7);
}
function reOpen() {
  if (document.querySelector(".gd-back, #lock") || !state.pages.length) return;
  shClose();
  const back = document.createElement("div"), from = document.activeElement, places = rePlaces();
  back.className = "gd-back re-back";
  back.innerHTML = `<div class="cd-cat re-box" role="dialog" aria-modal="true" aria-label="Rechercher"><div class="re-q">${shIcon("search")}<input type="search" placeholder="Rechercher" aria-label="Rechercher" maxlength="60" autocomplete="off" spellcheck="false" enterkeyhint="go">
    <button class="icon-btn" type="button" data-close aria-label="Fermer">${shIcon("close")}</button></div><div class="re-l" aria-live="polite"></div></div>`;
  document.body.appendChild(back);
  document.documentElement.classList.add("gd-on");
  const q = back.querySelector("input"), box = back.querySelector(".re-l");
  const close = () => { back.remove(); document.documentElement.classList.remove("gd-on"); if (from && from.isConnected) from.focus({ preventScroll: true }); };
  const row = (h, pic, t, s = "", r = "", raw = false, extra = "") => `<li><a href="${esc(h)}" ${extra}>${pic}<span class="t"><span${raw ? ` translate="no"` : ""}>${esc(t)}</span>${s ? `<small>${s}</small>` : ""}</span>${r}</a></li>`;
  const part = (n, l) => (l.length ? `<h3>${n}</h3><ul>${l.join("")}</ul>` : "");
  const draw = (w, d) => {
    const g = reFind(w, places).map((x) => row(x.h, shIcon(x.i), x.t, esc(x.s || ""), "", true));
    const more = d && d.nb > d.operations.length ? [row("#/budget/operations", shIcon("list"), tr("Toutes les opérations"), esc(d.nb), "", true, "data-ops")] : [];
    box.innerHTML = w.length < 2 ? "" : part("Pages", g) + (d ? part("Comptes", d.comptes.map((a) => row("#/reglages/comptes", shIcon("bank"), a.name, esc(a.institution && a.institution !== a.name ? a.institution : ""), "", true)))
      + part("Actions et ETF", d.titres.map((x) => row(`#/analyse/${encodeURIComponent(x.ticker)}`, lgIcon("stock", x.ticker, x.name), boEtf(x.name), esc(x.ticker), "", true)))
      + part("Cryptos", d.cryptos.map((c) => row(`#/crypto/${encodeURIComponent(c.id)}`, lgIcon("crypto", c.id, c.name), c.name, esc(c.symbol), "", true)))
      + part("Objectifs", d.objectifs.map((x) => row("#/objectifs", shIcon("flag"), x.name, "", "", true)))
      + part("Opérations", [...d.operations.map((o) => row("#/budget/operations", shIcon("receipt"), o.name, cdDate(o.date), `<b class="num">${cdMoney(o.amount, { sign: true })}</b>`, true, "data-ops")), ...more]) : "");
    if (d && !box.innerHTML) box.innerHTML = `<p class="empty">Aucun résultat.</p>`;
    const a = box.querySelector("a");
    if (a) a.classList.add("on");
  };
  const ask = async () => {
    const w = rePlain(q.value).trim(), n = ++RE.n;
    draw(w, null);
    if (w.length < 2) return;
    await new Promise((ok) => setTimeout(ok, 180));
    if (n !== RE.n || !back.isConnected) return;
    try { const d = await api(`/recherche?q=${encodeURIComponent(q.value.trim())}`); if (n === RE.n && back.isConnected) draw(w, d); } catch (e) { toast(e.message); }
  };
  q.addEventListener("input", ask);
  back.addEventListener("keydown", (e) => {
    const l = [...box.querySelectorAll("a")], i = l.findIndex((a) => a.classList.contains("on"));
    if (e.key === "Escape") { e.preventDefault(); close(); }
    else if (e.key === "Enter" && e.target === q && l[i]) { e.preventDefault(); l[i].click(); }
    else if (/^Arrow(Up|Down)$/.test(e.key) && l.length) {
      e.preventDefault();
      const k = (i + (e.key === "ArrowDown" ? 1 : -1) + l.length) % l.length;
      l.forEach((a, j) => a.classList.toggle("on", j === k)); l[k].scrollIntoView({ block: "nearest" });
    }
  });
  back.addEventListener("click", (e) => {
    const a = e.target.closest("a");
    if (a) {
      if (a.hasAttribute("data-ops")) BU.want = { month: "", cat: "", q: q.value.trim() };
      const same = location.hash === a.getAttribute("href");
      close();
      if (same) render(true);                                // déjà sur cette page : elle se redessine avec la recherche
    } else if (e.target === back || e.target.closest("[data-close]")) close();
  });
  q.focus();
}
document.addEventListener("click", (e) => { if (e.target.closest("[data-find]")) reOpen(); });
document.addEventListener("keydown", (e) => { if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === "k") { e.preventDefault(); reOpen(); } });
