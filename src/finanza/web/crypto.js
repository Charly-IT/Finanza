/* Finanza : crypto. Portefeuille et prix moyen, marché, fiche d'une crypto, simulateur en argent fictif. Préfixe cy.
   Finanza lit et calcule ; il n'achète, ne vend et n'envoie jamais rien. */

const CY = { form: false, coin: "", t: 0, all: true, bh: 0, ball: false, vue: "" };
const CY_TABS = [["portefeuille", "Portefeuille"], ["marche", "Marché"], ["analyse", "Analyse"], ["simulateur", "Simulateur"]];
const CY_LONG = { "1m": 1, "3m": 1, "1a": 1 };                                       // périodes où un point vaut un jour
const CY_RANGES = [["1j", "24 h"], ["7j", "7 j"], ["1m", "1 mois"], ["3m", "3 mois"], ["1a", "1 an"], ["5a", "5 ans"]];
const cyPx = (v) => (v == null ? "—" : cdMoney(v, v < 1 ? { dec: cdPxDec(v) } : {}));
const cyQty = (v) => (+v).toLocaleString("fr-FR", { maximumFractionDigits: 8 });
const cyCls = (v, d = 2) => (v == null || anZero(v, d) ? "" : v >= 0 ? "pos" : "neg");
const cyGain = (v) => `<b class="${cyCls(v)}">${v == null ? "—" : cdMoney(v, { sign: true })}</b>`;
const cyHead = (h = "") => `<div class="topline"><h1>Crypto</h1>${h}</div>`;

async function cyRender(app, r) {
  clearTimeout(CY.t);
  const tab = decodeURIComponent(r.tab || "") || "portefeuille";
  await cdProfile();
  if (!CY_TABS.some(([k]) => k === tab)) return cyCoin(app, tab);
  ouTitle("Crypto");
  const pane = toolFrame(app, "cy_pane", `${cyHead()}<nav class="seg" role="tablist">${CY_TABS.map(([k, l]) => `<a href="#/crypto/${k}" role="tab" aria-selected="${k === tab}">${l}</a>`).join("")}</nav>
    <div id="cy_pane"><p class="loading">Chargement…</p></div>`);
  try { await { portefeuille: cyWallet, marche: cyMarket, analyse: cyRisks, simulateur: cySimu }[tab](pane); }
  catch (e) { if (!pane.isConnected) return; pane.innerHTML = `<section class="card" id="ou_e"></section>`; ouErr($("#ou_e"), e); }
}

/* ================= Portefeuille ================= */
async function cyWallet(pane) {
  const [w, all] = await Promise.all([api("/crypto"), api("/wealth").catch(() => null)]);
  if (!pane.isConnected) return;
  if (!w.rows.length) {
    const a = w.accounts[0];
    pane.innerHTML = `<section class="card"><div class="cd-empty"><p>${w.reading ? "Lecture du portefeuille en cours." : a ? "Indique une adresse publique, une plateforme ou tes quantités dans la fiche du compte : le solde et le prix moyen se tiennent ensuite tout seuls."
      : "Ajoute un compte crypto, puis une adresse publique ou une plateforme : le solde et le prix moyen se tiennent ensuite tout seuls."}</p>
      <a class="btn" href="#/reglages/comptes">${shIcon("plus")}<span>${a ? "Ouvrir mes comptes" : "Ajouter un compte"}</span></a></div></section>`;
    return;
  }
  const past = ((all || {}).series_by || {}).crypto || [];
  const day = w.rows.reduce((s, x) => s + (x.change_pct == null ? 0 : x.value - x.value / (1 + x.change_pct / 100)), 0), bad = w.accounts.filter((a) => a.error);
  pane.innerHTML = `<div class="dash" id="ou_grid">
    <section class="card" data-k="cy-valeur" data-w="4"><div class="card-h"><h2>Valeur</h2>${w.at ? `<span class="muted small">${srAgo(w.at)}</span>` : ""}</div>
      <div class="cd-big" data-lvt="${esc(w.total)}">${cdMoney(w.total)}</div>
      <div class="dm-facts">${ouFact("Plus-value", w.gain == null ? "—" : `${cdMoney(w.gain, { sign: true })}<small> ${anPct(w.gain_pct)}</small>`, cyCls(w.gain))}${ouFact("Sur 24 h", cdMoney(day, { sign: true }), cyCls(day))}${ouFact("Investi", w.cost == null ? "—" : cdMoney(w.cost))}</div>
      ${w.gain == null ? `<p class="muted small">Le prix payé manque : ouvre une crypto pour l'indiquer.</p>` : ""}${bad.map((a) => `<p class="neg small">${esc(a.name)} : ${esc(a.error)}</p>`).join("")}</section>
    ${past.length > 1 ? `<section class="card" data-k="cy-evolution" data-w="8"><div class="card-h"><h2>Évolution</h2></div><div id="cy_ev"></div></section>` : ""}
    <section class="card" data-k="cy-lignes" data-w="${past.length > 1 ? 8 : 4}"><div class="card-h"><h2>Mes cryptos</h2></div><ul class="list cy-l">${w.rows.map((x) => cyRow(x.id, x.name, `${cyQty(x.qty)} · ${esc(x.where)}${x.pru != null ? ` · prix moyen ${cyPx(x.pru)}` : ""}`,
    `<span${lvAt(lvCoin(x.symbol), "sum", x.price, x.value)}>${cdMoney(x.value)}</span><small class="${cyCls(x.gain_pct, 1)}"${lvAt(lvCoin(x.symbol), "pct1", x.price, x.gain_pct)}>${x.gain_pct == null ? "" : anPct(x.gain_pct)}</small>`, x.confirm ? ` <span class="pill gd-sk">Prix à confirmer</span>` : "")).join("")}</ul></section>
    <section class="card" data-k="cy-suivies" data-w="4" data-pub><div class="card-h"><h2>Suivies</h2><a class="more" href="#/crypto/marche">Marché</a></div><div id="cy_su"><p class="loading small">Chargement…</p></div></section></div>`;
  if (past.length > 1) fzChart($("#cy_ev"), { key: "cy-evolution", height: 170, money: true, candles: false, fmt: (v) => cdMoney(v), points: past.map((p) => ({ t: p.date, c: p.value })) });
  ouGrid(pane);
  const su = $("#cy_su"), mine = new Set(w.rows.map((x) => x.id));
  try {
    const l = (await api("/crypto/marche")).coins.filter((c) => c.on && !mine.has(c.id));
    if (!su.isConnected) return;
    su.innerHTML = l.length ? `<ul class="list cy-l">${l.map((c) => cyRow(c.id, c.name, esc(c.symbol), `${cyLive(c.symbol, c.price)}<small class="${cyCls(c.d1, 1)}">${anPct(c.d1, 1)}</small>`)).join("")}</ul>` : `<p class="empty">Ouvre la fiche d'une crypto pour la suivre.</p>`;
  } catch (e) { if (su.isConnected) su.innerHTML = `<p class="muted small">${esc(e.message)}</p>`; }
  ouGrid(pane);
}
/* Un cours de crypto qui se tient à jour ; la même chose pour la valeur d'une ligne et sa plus-value */
const cyLive = (sym, px) => `<span${lvAt(lvCoin(sym), "cx", px)}>${cyPx(px)}</span>`;
const cyRow = (id, name, sub, right, tag = "") => `<li><a class="cy-a" href="#/crypto/${encodeURIComponent(id)}">${lgIcon("crypto", id, name)}<span class="t">${esc(name)}${tag}<small>${sub}</small></span><span class="r">${right}</span></a></li>`;

/* ================= Marché ================= */
async function cyMarket(pane) {
  const [m, f] = await Promise.all([api("/crypto/marche"), api("/data/sentiment").catch(() => null)]);
  if (!pane.isConnected) return;
  const fv = f && (f.value ?? (f.last || {}).value), fl = f && (f.label || (f.last || {}).label), ch = (v) => `<td class="${cyCls(v, 1)}">${anPct(v, 1)}</td>`;
  pane.innerHTML = `<div class="dash" id="ou_grid" data-pub>
    <section class="card" data-k="ou-cg" data-w="12"><div class="dm-facts">${ouFact("Valeur totale", m.cap ? cdMoney(m.cap / 1e9, { dec: 0 }).replace(/([€$£]|[A-Z]{3})/, "Md$1") : "—")}${ouFact("Sur 24 h", anPct(m.change), m.change >= 0 ? "pos" : "neg")}
      ${ouFact("Part du bitcoin", m.btc_share != null ? `${anNum(m.btc_share, 0)} %` : "—")}${ouFact("Part d'ethereum", m.eth_share != null ? `${anNum(m.eth_share, 0)} %` : "—")}${fv != null ? ouFact("Sentiment", `${fv} · ${esc(fl || "")}`) : ""}</div></section>
    </div><section class="card ou-big" data-pub><div class="card-h"><div class="seg" role="group" aria-label="Cryptos affichées"><button type="button" data-all="1" aria-pressed="${CY.all}">Toutes</button><button type="button" data-all="" aria-pressed="${!CY.all}">Suivies</button></div>
      <span class="spacer"></span><input id="ou_cq" type="search" placeholder="Filtrer" aria-label="Filtrer les cryptos"></div>
      <div class="ou-tw"><table class="ou-tab ou-coins"><thead><tr><th>Crypto</th><th>Cours</th><th>24 h</th><th>7 j</th><th>30 j</th><th>Sous son record</th><th>7 jours</th></tr></thead><tbody>${m.coins.map((c) => `<tr data-n="${esc(`${c.name} ${c.symbol}`.toLowerCase())}" ${c.on ? "data-on" : ""}>
        <td><a class="ou-coin" href="#/crypto/${encodeURIComponent(c.id)}">${lgIcon("crypto", c.id, c.name)}<span><b>${esc(c.name)}</b><small>${esc(c.symbol)}</small></span></a></td><td>${cyLive(c.symbol, c.price)}</td>${ch(c.d1)}${ch(c.d7)}${ch(c.d30)}<td>${anPct(c.ath, 0)}</td><td class="ou-sp">${c.spark.length > 2 ? anSpark(c.spark, c.d7 >= 0) : ""}</td></tr>`).join("")}</tbody></table></div>
      <p class="muted small" id="cy_no" hidden>Aucune crypto suivie. Ouvre sa fiche pour la suivre.</p>
      <p class="muted small">Source : CoinGecko.</p></section>`;
  const show = () => {
    const q = $("#ou_cq").value.trim().toLowerCase();
    let n = 0;
    pane.querySelectorAll(".ou-coins tbody tr").forEach((r) => { r.hidden = (!!q && !r.dataset.n.includes(q)) || (!CY.all && r.dataset.on == null); n += r.hidden ? 0 : 1; });
    $("#cy_no").hidden = n > 0 || CY.all;
  };
  $("#ou_cq").addEventListener("input", show);
  pane.querySelectorAll("[data-all]").forEach((b) => b.addEventListener("click", () => { CY.all = !!b.dataset.all; pane.querySelectorAll("[data-all]").forEach((x) => x.setAttribute("aria-pressed", String(x === b))); show(); }));
  show();
  ouGrid(pane);
}

/* ================= Analyse : le risque d'abord, seule mesure vérifiée sur le passé ================= */
const CY_RISK = { modere: ["Modéré", "good"], eleve: ["Élevé", "mid"], fort: ["Très élevé", "bad"] };
async function cyRisks(pane) {
  const d = await api("/crypto/analyse");
  if (!pane.isConnected) return;
  clearTimeout(CY.t);
  if (d.job) CY.t = setTimeout(() => { if (pane.isConnected) cyRisks(pane).catch((e) => toast(e.message)); }, 4000);
  if (!d.at) { pane.innerHTML = `<section class="card">${d.job ? `<p class="loading">Lecture des cours en cours…</p>` : `<p class="empty">${esc(d.error || "La source CoinGecko est désactivée.")}</p>`}</section>`; return; }
  const b = d.btc || {}, t = CY_TREND[b.state], p = d.passe, pill = (s) => (CY_TREND[s] ? `<span class="pill cy-${CY_TREND[s][1]}">${CY_TREND[s][0]}</span>` : "");
  const row = (c) => `<tr><td><a class="ou-coin" href="#/crypto/${encodeURIComponent(c.id)}">${lgIcon("crypto", c.id, c.name)}<span><b>${esc(c.name)}</b><small>${esc(c.symbol)}</small></span></a></td><td>${pill(c.state)}</td>
    <td class="${cyCls(c.btc90, 0)}">${c.btc90 == null ? "—" : anPct(c.btc90, 0)}</td><td>${c.worst == null ? "—" : anPct(c.worst, 0)}</td><td>${c.emis == null ? "—" : `${anNum(c.emis, 0)} %`}</td></tr>`;
  const card = (k) => {
    const l = d.rows.filter((r) => r.risk === k).sort((x, y) => (x.rank || 999) - (y.rank || 999));
    return l.length ? `<section class="card" data-k="cy-risque-${k}" data-w="12" data-pub><div class="card-h"><h2>Risque ${CY_RISK[k][0].toLowerCase()}</h2><span class="pill cy-${CY_RISK[k][1]}">${l.length}</span></div>
      <div class="ou-tw"><table class="ou-tab ou-coins cy-rk"><thead><tr><th>Crypto</th><th>Tendance</th><th>Face au bitcoin, 3 mois</th><th>Pire baisse sur un an</th><th>Déjà émis</th></tr></thead><tbody>${l.map(row).join("")}</tbody></table></div></section>` : "";
  };
  pane.innerHTML = `<div class="dash" id="ou_grid">
    <section class="card" data-k="cy-phase" data-w="5" data-pub><div class="card-h"><h2>Marché</h2><span class="muted small">${srAgo(d.at)}</span></div>
      <div class="dm-facts cy-ph">${ouFact("Bitcoin", t ? t[0] : "—", t ? { good: "pos", bad: "neg" }[t[1]] || "" : "")}${ouFact("Sous son plus haut d'un an", b.from_high == null ? "—" : anPct(b.from_high, 0))}${ouFact("Cryptos en hausse", `${esc(d.hausse[0])} / ${esc(d.hausse[1])}`)}${ouFact("Font mieux que le bitcoin", `${esc(d.mieux[0])} / ${esc(d.mieux[1])}`)}</div></section>
    <section class="card" data-k="cy-preuve" data-w="7" data-pub><div class="card-h"><h2>Essai sur le passé</h2><span class="muted small">${esc(p.de)}-${esc(p.a)}</span></div>
      <p class="small">Cryptos qui ont perdu 30 % ou plus dans le mois</p>
      <div class="bo-past bo-p3">${Object.entries(CY_RISK).map(([k, [n, c]]) => `<div><span>Risque ${n.toLowerCase()}</span><span class="cy-tr"><i class="cy-${c}" style="width:${(p.perte[k] / 30 * 100).toFixed(0)}%"></i></span><b>${anNum(p.perte[k], 0)} %</b></div>`).join("")}</div>
      <p class="muted small">Une tendance haussière n'annonce pas la suite : un mois plus tard, moins d'une crypto sur deux avait monté.</p></section>
    ${Object.keys(CY_RISK).map(card).join("")}</div>`;
  ouGrid(pane);
}

/* ================= Fiche d'une crypto ================= */
const CY_TREND = { hausse: ["Haussière", "good"], baisse: ["Baissière", "bad"], mixte: ["Indécise", "mid"] };
async function cyCoin(app, id) {
  ouTitle("Crypto");
  if (!FX.calm || !app.querySelector("#cy_hd")) app.innerHTML = `<section id="cy_hd" class="card an-hd"><p class="loading">Chargement…</p></section>`;
  let d;
  try { d = await api(`/crypto/fiche/${encodeURIComponent(id)}`); }
  catch (e) { if (!app.isConnected) return; app.innerHTML = `${cyHead()}<section class="card" id="ou_e"></section>`; ouErr($("#ou_e"), e); return; }
  if (!app.isConnected) return;
  document.title = `${d.name} · Finanza`;
  const t = d.trend || {}, tr = CY_TREND[t.state], row = (k, v, cls = "") => `<div class="an-f"><span>${k}</span><b class="${cls}">${v}</b></div>`, rng = () => state.cyRng || "1j", code = lvCoin(d.symbol);
  const gap = (m) => (m && d.price ? `${cyPx(m)} <small class="${cyCls(d.price / m - 1, 3)}">${anPct((d.price / m - 1) * 100, 0)}</small>` : "—");
  app.innerHTML = `<section id="cy_hd" class="card an-hd"></section><div class="dash" id="ou_grid">
    <section class="card" data-k="cy-cours" data-w="8" data-h="5" data-pub><div class="card-h"><h2>Cours</h2><span class="spacer"></span>
      <div class="seg cy-rng" role="group" aria-label="Période">${CY_RANGES.map(([k, l]) => `<button type="button" data-rng="${k}" aria-pressed="${k === rng()}">${l}</button>`).join("")}</div></div><div class="an-chart" id="cy_ch"></div></section>
    <section class="card" data-k="cy-reperes" data-w="4" data-h="5" data-pub><div class="card-h"><h2>Repères</h2>${tr ? `<span class="pill cy-${esc(tr[1])}">${tr[0]}</span>` : ""}</div><div class="an-figs">
      ${[["7 jours", d.d7], ["30 jours", d.d30], ["1 an", d.y1]].map(([l, v]) => (v == null ? "" : row(l, anPct(v), cyCls(v, 1)))).join("")}
      ${row("Moyenne 50 jours", gap(t.ma50))}${row("Moyenne 200 jours", gap(t.ma200))}${row("Sous son plus haut d'un an", anPct(t.from_high, 0))}${row("Sous son record", d.from_ath == null ? "—" : anPct(d.from_ath, 0))}
      ${d.risk && CY_RISK[d.risk.risk] ? row("Risque", `<span class="pill cy-${CY_RISK[d.risk.risk][1]}">${CY_RISK[d.risk.risk][0]}</span>`) + (d.risk.btc90 == null ? "" : row("Face au bitcoin, 3 mois", anPct(d.risk.btc90, 0), cyCls(d.risk.btc90, 1))) + row("Pire baisse sur un an", d.risk.worst == null ? "—" : anPct(d.risk.worst, 0)) : ""}
      ${row("Variations par an", t.vol == null ? "—" : `${anNum(t.vol, 0)} %`)}${row("Capitalisation", d.cap ? `${d.rank ? `<small>n° ${d.rank}</small> · ` : ""}${anBig(d.cap, d.currency)}` : "—")}${row("Échangé en 24 h", anBig(d.volume, d.currency))}
      ${d.max_supply ? row("Déjà émis", `${anNum(d.supply / d.max_supply * 100, 0)} %`) : ""}</div></section>
    ${d.mine.map((x, i) => `<section class="card" data-k="cy-position${i || ""}" data-w="${x.key ? 8 : 12}" data-pos="${i}"></section>`).join("")}
    ${d.mine.some((x) => x.key) ? `<section class="card" data-k="cy-achat" data-w="4" id="cy_buy"></section>` : ""}</div>`;
  const head = () => {
    $("#cy_hd").innerHTML = `<div class="an-hd-in" data-pub><div class="an-hd-id">${lgIcon("crypto", d.id, d.name)}<div><h1>${esc(d.name)}</h1><span class="muted small">${esc(d.symbol)}</span></div></div>
      <div class="an-hd-q"><div class="an-hd-px"><b class="an-price"${lvAt(code, "cx", d.price)}>${cyPx(d.price)}</b><span class="an-chg ${cyCls(d.d1)}"${lvAt(code, "pct2", d.price, d.d1)}>${anPct(d.d1, 2)}</span><small class="muted">sur 24 h</small></div>
        <div class="lv-s" data-lvs="${esc(code)}"></div></div>
      <div class="an-hd-btn">${d.mine.length ? "" : `<button class="btn ${d.on ? "secondary" : ""} small" type="button" id="cy_fol" aria-pressed="${esc(d.on)}">${d.on ? `${shIcon("check")} Suivie` : `${shIcon("plus")} Suivre`}</button>`}</div></div>`;
    const b = $("#cy_fol");
    if (b) b.addEventListener("click", async () => { try { await send(`/crypto/suivi/${encodeURIComponent(d.id)}`, "PUT", { on: !d.on }); d.on = !d.on; head(); toast(d.on ? "Ajoutée à ta liste de suivi." : "Retirée de ta liste de suivi."); } catch (e) { toast(e.message); } });
  };
  head();
  const draw = async () => {
    const box = $("#cy_ch"), k = rng();
    try {
      const c = await api(`/crypto/cours/${encodeURIComponent(d.id)}?range=${k}`);
      if (!box.isConnected || k !== rng()) return;                      // période changée entre-temps
      if (!c.points.length) { box.innerHTML = `<p class="muted small">Pas de cours.</p>`; return; }
      lvChart(box, code, { key: `cy-${d.id}-${k}`, height: window.innerWidth > 760 ? 430 : 240, fmt: cyPx, points: c.points }, { span: { "1j": 300000, "7j": 3600000 }[k] || 0, daily: k !== "5a" && k in CY_LONG, redo: draw });
    } catch (e) { box.innerHTML = `<p class="muted small">${esc(e.message)}</p>`; }
  };
  app.querySelectorAll("[data-rng]").forEach((b) => b.addEventListener("click", () => {
    state.cyRng = b.dataset.rng;
    app.querySelectorAll("[data-rng]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    draw();
  }));
  d.mine.forEach((x, i) => cyPosition(app.querySelector(`[data-pos="${i}"]`), x, d));
  const own = d.mine.find((x) => x.key);
  if (own) cyBuy($("#cy_buy"), own, d);
  ouGrid(app);
  await draw();
}

/* Ma position : le montant payé se corrige ligne par ligne, et une arrivée se détaille achat par achat */
async function cyPosition(box, x, d) {
  const facts = (p) => `<div class="card-h"><h2>Ma position</h2><span class="muted small">${esc(x.where)}</span></div>
    <div class="dm-facts">${ouFact("Valeur", `<span${lvAt(lvCoin(d.symbol), "sum", x.price, x.value)}>${cdMoney(x.value)}</span>`)}${ouFact("Quantité", cyQty(x.qty))}${ouFact("Prix moyen", cyPx(p.pru))}${ouFact("Investi", p.cost == null ? "—" : cdMoney(p.cost))}
      ${ouFact("Plus-value", p.cost == null ? "—" : `${cdMoney(x.value - p.cost, { sign: true })}<small> ${p.cost ? anPct((x.value - p.cost) / p.cost * 100) : ""}</small>`, p.cost == null ? "" : cyCls(x.value - p.cost))}</div>`;
  if (!x.key) { box.innerHTML = facts(x); return; }
  const url = `/crypto/entrees/${encodeURIComponent(x.key)}`, name = (l) => (l.kind === "depart" ? "Au départ" : l.q < 0 ? "Sortie" : l.auto ? "Arrivée" : "Achat");
  const draw = (L) => {
    const open = !!box.querySelector("details[open]");
    box.innerHTML = `${facts(L)}<h3 class="cd-h3">Entrées et sorties</h3><ul class="list cy-lots">${L.lots.map((l) => `<li data-n="${esc(l.n)}"><span class="t">${name(l)} · ${ouDay(l.d)}${l.q > 0 && l.auto && !l.ok ? ` <span class="pill gd-sk">À confirmer</span>` : ""}
        <small>${l.q < 0 ? "−" : "+"}${cyQty(Math.abs(l.q))}${l.note ? ` · ${esc(l.note)}` : ""}</small></span>
        <span class="r">${l.q > 0 ? `<label class="cy-paid"><span>Payé</span><input inputmode="decimal" value="${esc(l.cost ?? "")}" placeholder="0" aria-label="Montant payé, frais compris"><em>${esc(cdSym())}</em></label>
          ${l.auto ? (l.ok ? "" : `<button class="icon-btn" type="button" data-ok title="Confirmer" aria-label="Confirmer ce montant">${shIcon("check")}</button>`) : `<button class="icon-btn" type="button" data-del title="Supprimer" aria-label="Supprimer cet achat">${shIcon("trash")}</button>`}` : ""}</span></li>`).join("")}</ul>
      <p class="muted small">Montant total payé, frais compris. Une arrivée est d'abord comptée au cours du moment.</p>
      <details class="more" ${open ? "open" : ""}><summary>Détailler un achat</summary><form class="cd-form cy-f" autocomplete="off"><label>Date<input name="d" type="date" max="${cdToday()}" value="${cdToday()}" required></label><label>Quantité<input name="q" inputmode="decimal" placeholder="0" required></label>
        <label>Payé<input name="c" inputmode="decimal" placeholder="0" required></label><button class="btn secondary" type="submit">Ajouter</button></form>
        <p class="muted small">Cet achat est retiré de l'arrivée qui le contient : la quantité totale ne change pas.</p></details>`;
    const put = async (body, ok) => { try { draw(await send(url, "PUT", body)); toast(ok); ouGrid($("#app")); } catch (e) { toast(e.message); } };
    box.querySelectorAll("li[data-n]").forEach((li) => {
      const n = li.dataset.n, i = li.querySelector("input"), save = () => put({ n, cost: i.value }, "Montant enregistré.");
      if (i) i.addEventListener("change", save);
      if (li.querySelector("[data-ok]")) li.querySelector("[data-ok]").addEventListener("click", save);
      if (li.querySelector("[data-del]")) bkConfirm(li.querySelector("[data-del]"), "Supprimer ?", () => put({ n, delete: true }, "Achat supprimé."));
    });
    box.querySelector("form").addEventListener("submit", (e) => { e.preventDefault(); const f = e.target; put({ d: ouV(f, "d"), q: ouV(f, "q"), cost: ouV(f, "c") }, "Achat ajouté."); });
  };
  box.innerHTML = facts(x);
  try { const L = await api(url); if (box.isConnected) { draw(L); ouGrid($("#app")); } } catch (e) { toast(e.message); }
}

function cyBuy(box, x, d) {
  let fee = "0";
  try { fee = localStorage.getItem("finanzaCoinFee") || "0"; } catch { /* stockage indisponible */ }
  box.innerHTML = `<div class="card-h"><h2>Et si j'achète ?</h2></div><form class="cd-form cy-f" autocomplete="off"><label>Montant<input name="a" inputmode="decimal" value="100" required></label><label>Frais (%)<input name="f" inputmode="decimal" value="${esc(fee)}"></label>
      <label class="cy-w">Prix moyen visé<input name="t" inputmode="decimal" placeholder="Facultatif"></label></form><div id="cy_br"></div>`;
  const f = box.querySelector("form"), out = box.querySelector("#cy_br");
  let t = 0, seq = 0;
  const run = async () => {
    const my = ++seq;
    try {
      const r = await send(`/crypto/entrees/${encodeURIComponent(x.key)}/simuler`, "POST", { amount: ouV(f, "a") || 0, fee: ouV(f, "f") || 0, target: ouV(f, "t") });
      if (my !== seq || !out.isConnected) return;
      try { localStorage.setItem("finanzaCoinFee", ouV(f, "f") || "0"); } catch { /* stockage indisponible */ }
      out.innerHTML = `<div class="dm-facts">${ouFact("Tu reçois", `${cyQty(r.qty)} ${esc(d.symbol)}`)}${ouFact("Prix moyen", r.pru_after == null ? "—" : `${cyPx(r.pru_after)}`, r.pru && r.pru_after ? (r.pru_after < r.pru ? "pos" : "neg") : "")}
        ${ouV(f, "t") ? ouFact("Pour l'atteindre", r.need == null ? "Impossible à ce cours" : r.need === 0 ? "Déjà atteint" : cdMoney(r.need)) : ""}</div>`;
    } catch (e) { if (my === seq) out.innerHTML = `<p class="muted small">${esc(e.message)}</p>`; }
    ouGrid($("#app"));
  };
  f.addEventListener("input", () => { clearTimeout(t); t = setTimeout(run, 350); });
  f.addEventListener("submit", (e) => { e.preventDefault(); run(); });
  run();
}

/* ================= Simulateur (argent fictif, cours réels d'Hyperliquid) ================= */
const CY_ST = {
  monte: { n: "Monte", cls: "good", rule: "Acheter un repli", ic: '<path d="M12 5.5 20 18H4z"/>' },
  baisse: { n: "Baisse", cls: "bad", rule: "Vendre un rebond", ic: '<path d="M12 18.5 4 6h16z"/>' },
  stagne: { n: "Stagne", cls: "unk", rule: "Jouer le retour au milieu", ic: '<rect x="4" y="9.500" width="16" height="5" rx="1.500"/>' },
  explose: { n: "Explose", cls: "mid", rule: "Suivre la cassure", ic: '<path d="M13.500 2.500 5 13.500h6l-1.500 8L19 10h-6.500z"/>' },
};
const CY_BG = { "1m": "1 min", "5m": "5 min", "15m": "15 min", "1h": "1 h" };
const CY_END = { protection: "protection touchée", objectif: "objectif atteint", etat: "changement d'état", duree: "durée maximale", pause: "mise en pause" };
const cyIc = (e) => `<svg class="cy-ic cy-${CY_ST[e].cls}" viewBox="0 0 24 24" aria-hidden="true">${CY_ST[e].ic}</svg>`;
const cyUsd = (v, d = 2, sign = false) => new Intl.NumberFormat("fr-FR", { style: "currency", currency: "USD", currencyDisplay: "narrowSymbol", minimumFractionDigits: d, maximumFractionDigits: d, signDisplay: sign ? "exceptZero" : "auto" }).format(v).replace("-", "−");
const cyDec = (v) => (v >= 1000 ? 0 : v >= 10 ? 2 : v >= 0.1 ? 4 : cdPxDec(v) + 1);
/* le modèle n'est jamais certain : pas de « 100 % » ; et une valeur juste sous le seuil ne s'arrondit pas au seuil */
const cyP = (p, min) => (p > 0.99 ? "> 99 %" : `${anNum(min && p < min ? Math.min(Math.round(p * 100), Math.round(min * 100) - 1) : p * 100, 0)} %`);
const cyR = (r, d = 2) => `<span class="${cyCls(r * 100, d)}">${anPct(r * 100, d)}</span>`;
const cyWhen = (iso) => new Date(iso).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const cySel = (n, l, o, cur) => `<label>${l}<select name="${n}" class="bu-sel">${Object.entries(o).map(([k, t]) => `<option value="${k}" ${k === cur ? "selected" : ""}>${t}</option>`).join("")}</select></label>`;

function cyForm(d) {
  return `<section class="card" data-k="cy-reglages" data-w="12" data-pub><div class="card-h"><h2>Nouvelle simulation</h2></div>
    <form class="cd-form cy-sf" id="cy_f" autocomplete="off"><label>Capital fictif ($)<input name="capital" inputmode="decimal" value="${esc(d.capital || 1000)}" required></label>${cySel("bougie", "Rythme", CY_BG, d.bougie || "15m")}
      ${cySel("mise", "Mise par position", { fixe: "20 % du capital", kelly: "Selon les résultats passés" }, d.mise || "fixe")}<button class="btn" type="submit">Démarrer</button>${d.actif ? `<button class="btn secondary" type="button" id="cy_x">Annuler</button>` : ""}</form>
    <p class="muted small">Argent fictif et cours réels d'Hyperliquid : aucun ordre n'est envoyé.${d.actif ? " La simulation en cours sera remplacée." : ""}</p></section>`;
}
function cyBook(d) {
  const g = d.valeur - d.capital;
  return `<section class="card" data-k="cy-fictif" data-w="4" data-h="5" data-pub><div class="card-h"><h2>Portefeuille fictif</h2><span class="pill ${d.marche ? "gd-ok" : "gd-sk"}">${d.marche ? "En marche" : "En pause"}</span></div>
    <div class="cd-big">${cyUsd(d.valeur)}</div><p class="small ${cyCls(g)}">${cyUsd(g, 2, true)} · ${anPct(g / d.capital * 100, 1)}</p><div id="cy_cv" class="cy-cv"></div>
    <div class="dm-facts">${ouFact("Positions closes", d.joues)}${ouFact("Gagnantes", d.joues ? `${anNum(d.gagnants / d.joues * 100, 0)} %` : "—")}${ouFact("Sans les frais", cyUsd(d.sans_frais))}</div></section>`;
}
function cyProb(d, c) {
  const st = CY_ST[c.etat], sure = c.confiance >= d.seuil;
  return `<section class="card" data-k="cy-probas" data-w="4" data-h="5" data-pub><div class="card-h"><h2>Probabilités</h2><span class="muted small">${esc(c.crypto)} · ${cyUsd(c.prix, cyDec(c.prix))}</span></div>
    <ul class="cy-bars">${d.etats.map((e, i) => `<li><span>${cyIc(e)}${CY_ST[e].n}</span><span class="cy-tr"><i class="cy-${CY_ST[e].cls}" style="width:${(c.p[i] * 100).toFixed(1)}%"></i><u style="left:${d.seuil * 100}%"></u></span><b>${cyP(c.p[i], d.seuil)}</b></li>`).join("")}</ul>
    <p class="cy-say ${sure ? "" : "muted"}">${sure ? `${cyIc(c.etat)}<span>${st.rule}</span>` : `<span>Pas assez sûr : aucune position</span>`}</p>
    <p class="muted small">Il faut au moins ${Math.round(d.seuil * 100)} % pour agir.</p></section>`;
}
function cyMat(d, c) {
  return `<section class="card" data-k="cy-passages" data-w="4" data-h="5" data-pub><div class="card-h"><h2>Et ensuite ?</h2><span class="muted small">${esc(c.crypto)}</span></div>
    <table class="ou-tab cy-mat"><thead><tr><th>De / vers</th>${d.etats.map((e) => `<th title="${CY_ST[e].n}">${cyIc(e)}</th>`).join("")}</tr></thead>
      <tbody>${d.etats.map((e, i) => `<tr><td>${cyIc(e)}${CY_ST[e].n}</td>${c.A[i].map((v, j) => `<td class="${i === j ? "on" : ""}">${anNum(v * 100, 0)} %</td>`).join("")}</tr>`).join("")}</tbody></table>
    <p class="muted small">Chance de passer d'un état à l'autre à la bougie suivante.</p></section>`;
}
function cyState(d, e) {
  const L = d.cryptos.filter((c) => c.etat === e).sort((a, b) => b.confiance - a.confiance), k = d.essais[e], s = CY_ST[e], top = L[0];
  return `<section class="card" data-k="cy-${e}" data-w="3" data-h="5" data-pub><div class="card-h"><h2>${cyIc(e)}${s.n}</h2><b class="cy-n">${L.length}</b></div><p class="small muted">${s.rule}</p>
    <div class="cy-sp">${top && top.mini.length > 2 ? anSpark(top.mini, top.mini[top.mini.length - 1] >= top.mini[0]) : ""}</div>
    <p class="small cy-who">${L.length ? `${L.slice(0, 5).map((c) => `<button type="button" data-c="${esc(c.crypto)}"><b>${esc(c.crypto)}</b> ${cyP(c.confiance, d.seuil)}</button>`).join("")}${L.length > 5 ? `<span class="muted">+${L.length - 5}</span>` : ""}` : `<span class="muted">Aucune crypto</span>`}</p>
    <div class="dm-facts">${ouFact("Réussite", k.reussite == null ? "—" : `${anNum(k.reussite * 100, 0)} %`)}${ouFact("Par essai, net", k.moyenne == null ? "—" : cyR(k.moyenne))}</div></section>`;
}
const cyIdx = (c) => `<span class="av cy-av">${esc(c.slice(0, 5))}</span>`;
function cyOpen(d) {
  const L = d.cryptos.filter((c) => c.pos), J = L.filter((c) => c.pos.mise > 0), B = L.filter((c) => !(c.pos.mise > 0));
  const li = (c) => { const p = c.pos, q = (v) => cyUsd(v, cyDec(v)); return `<li>${cyIdx(c.crypto)}<span class="t">${p.sens > 0 ? "Achat" : "Vente à découvert"}<small>${q(p.entree)} · protection ${q(p.stop)} · objectif ${q(p.but)}</small></span>
    <span class="r">${p.mise > 0 ? `<span class="${cyCls(p.gain)}">${cyUsd(p.gain, 2, true)}</span>` : "à blanc"}<small>${cyR(p.r)}</small></span></li>`; };
  return `<section class="card" data-k="cy-positions" data-w="6" data-pub><div class="card-h"><h2>Positions fictives</h2><span class="muted small">${J.length}</span></div>
    ${J.length ? `<ul class="list">${J.map(li).join("")}</ul>` : `<p class="empty">Aucune position ouverte</p>`}
    ${B.length ? `<details class="more"><summary>Signaux suivis à blanc (${B.length})</summary><ul class="list">${B.map(li).join("")}</ul></details>` : ""}</section>`;
}
function cyLog(d) {
  return `<section class="card" data-k="cy-operations" data-w="6" data-pub><div class="card-h"><h2>Dernières opérations</h2></div>
    ${d.journal.length ? `<ul class="list cy-log">${d.journal.map((j) => `<li>${cyIdx(j.crypto)}<span class="t">${j.sens > 0 ? "Achat" : "Vente à découvert"}<small>${cyWhen(j.a)} · ${CY_END[j.motif] || ""}</small></span>
      <span class="r">${j.mise > 0 ? `<span class="${cyCls(j.mise * j.r)}">${cyUsd(j.mise * j.r, 2, true)}</span>` : "à blanc"}<small>${cyR(j.r)}</small></span></li>`).join("")}</ul>` : `<p class="empty">Pas encore d'opération</p>`}</section>`;
}
function cyPast(d) {
  return `<section class="card" data-k="cy-tests" data-w="12" data-pub><div class="card-h"><h2>Test sur le passé</h2><span class="muted small">${cyUsd(250, 0)} au départ</span></div>
    ${d.tests.length ? `<div class="ou-tw"><table class="ou-tab"><thead><tr><th>Rythme</th><th>Période</th><th>Essais</th><th>Gagnants</th><th>Par essai, avant frais</th><th>Après frais</th><th>Sans les frais</th><th>Résultat</th></tr></thead>
      <tbody>${d.tests.map((t) => `<tr><td><b>${CY_BG[t.bougie]}</b></td><td>${anNum(t.jours, t.jours < 10 ? 1 : 0)} j</td><td>${anNum(t.positions, 0)}</td><td>${anNum(t.gagnants * 100, 0)} %</td><td>${cyR(t.brut, 3)}</td><td>${cyR(t.net, 3)}</td><td>${cyUsd(t.sans_frais, 0)}</td><td><b class="${t.solde >= t.capital ? "pos" : "neg"}">${cyUsd(t.solde, 0)}</b></td></tr>`).join("")}</tbody></table></div>
      <p class="muted small">Chaque modèle n'apprend que sur ce qui précède. Frais comptés : ${anNum(d.cout * 100, 2)} % par aller-retour.</p>` : `<p class="empty">${d.actif && d.marche ? "Calcul en cours, plusieurs minutes" : "Calculé pendant qu'une simulation tourne"}</p>`}
    <details class="more"><summary>Méthode et limites</summary><ul class="an-ul">
      <li>Un modèle statistique classe chaque crypto dans un des quatre états. « Explose » veut dire que les prix se resserrent avant une cassure possible.</li>
      <li>La confiance porte sur l'état du moment, pas sur la suite : ce n'est pas une chance de gagner.</li>
      <li>Une position par crypto, 20 % du capital au plus, aucun levier. Une fois le capital engagé, les signaux suivants sont suivis à blanc.</li>
      <li>Si la protection et l'objectif sont touchés dans la même bougie, la protection compte. Le financement des positions n'est pas compté.</li></ul></details></section>`;
}

/* Le bot : celui de cette installation, ou ce que le compte en ouvre. Son carnet se lit, rien ne s'y règle */
const cyDay = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
const cyLg = (n) => lgIcon("sigle", n, n);
const cyPl = (v) => `<span class="${cyCls(v * 100)}">${anPct(v * 100, 2).replace("%", "pt")}</span>`;
const CY_CO = ["var(--accent)", "color-mix(in srgb, var(--accent) 72%, var(--ink))", "color-mix(in srgb, var(--accent) 60%, transparent)", "color-mix(in srgb, var(--accent) 38%, var(--ink))", "color-mix(in srgb, var(--accent) 38%, transparent)"];
/* Où est l'argent : un anneau, le reste en dollars au centre */
function cyRing(b) {
  const pc = (v) => `${anNum(v / b.valeur * 100, v / b.valeur < 0.1 ? 1 : 0)} %`, L = b.lignes, cash = b.dollars ?? Math.max(0, b.valeur - L.reduce((n, l) => n + l.valeur, 0));
  let at = 0;
  const arc = (v, col) => { const w = v / b.valeur * 100, x = `<circle cx="50" cy="50" r="41" pathLength="100" stroke-dasharray="${Math.max(0.4, w - 0.7).toFixed(2)} 100" stroke-dashoffset="${(-at).toFixed(2)}" style="stroke:${col}"/>`; at += w; return x; };
  const li = (ic, col, n, v, g) => `<li><i style="background:${col}"></i>${ic}<span class="t">${esc(n)}<small>${pc(v)}</small></span><span class="r">${cyUsd(v)}<small>${g == null ? "" : cyR(g)}</small></span></li>`;
  return `<section class="card" data-k="cy-bot-lignes" data-w="4" data-pub><div class="card-h"><h2>Répartition</h2></div>
    <div class="bo-ring"><svg viewBox="0 0 100 100" aria-hidden="true"><g transform="rotate(-90 50 50)">${L.map((l, i) => arc(l.valeur, CY_CO[i % 5])).join("")}${arc(cash, "var(--line-2)")}</g></svg><p><b>${pc(cash)}</b><small>En dollars</small></p></div>
    <ul class="list cy-log bo-w1">${li(`<span class="lg bo-us" aria-hidden="true"><b>$</b></span>`, "var(--line-2)", "Dollars", cash)}${L.map((l, i) => li(cyLg(l.nom), CY_CO[i % 5], l.nom, l.valeur, l.gain)).join("")}</ul></section>`;
}
/* Les prévisions d'un horizon : une barre par crypto, le trait marque le cours d'aujourd'hui */
function cyNextUp(b) {
  const n = (v) => cyUsd(v, cyDec(v)), h = CY.bh, P = b.previsions.slice(0, CY.ball ? 99 : 6), max = Math.max(...P.map((p) => Math.max(1 - p.bornes[h][0] / p.prix, p.bornes[h][1] / p.prix - 1)));
  const x = (v) => 50 + v / max * 50;
  return `<section class="card" data-k="cy-bot-prevues" data-w="8" data-pub><div class="card-h"><h2>Prévisions du bot</h2>${b.previsions.length ? `<div class="seg" role="group" aria-label="Fourchettes">${["Demain", "7 jours", "30 jours"].map((t, i) => `<button type="button" data-bh="${i}" aria-pressed="${i === h}">${t}</button>`).join("")}</div>` : ""}</div>
    ${P.length ? `<ul class="bo-fc">${P.map((p) => { const [lo, hi] = p.bornes[h], a = lo / p.prix - 1, z = hi / p.prix - 1; return `<li>${cyLg(p.nom)}<span class="t">${esc(p.nom)}<small>${n(p.prix)}</small></span>
      <span class="bo-lo">${n(lo)}<small>${anPct(a * 100, 1)}</small></span><span class="bo-rg"><i style="left:${x(a).toFixed(1)}%;right:${(100 - x(z)).toFixed(1)}%"></i><u></u></span><span class="bo-hi">${n(hi)}<small>${anPct(z * 100, 1)}</small></span></li>`; }).join("")}</ul>
      ${b.previsions.length > 6 ? `<button class="btn secondary small bo-all" type="button">${CY.ball ? "Voir moins" : "Tout voir"}</button>` : ""}
      <p class="muted small">Le trait est le cours d'aujourd'hui. 8 fois sur 10, le cours devrait finir dans la barre.</p>` : `<p class="empty">Les prévisions se calculent chaque nuit</p>`}</section>`;
}
function cyBot(b) {
  const n = (v) => cyUsd(v, cyDec(v)), pc = (v, d = 0) => `${anNum(v * 100, d)} %`, g = b.valeur - b.capital, k = (l, v, s) => `<div><span>${l}</span><b>${v}</b><small>${s}</small></div>`;
  const bilan = b.bilan && [["Hausse ou baisse du lendemain", b.bilan.demain, 50], ...["Fourchette de demain", "Fourchette à 7 jours", "Fourchette à 30 jours"].map((t, i) => [t, b.bilan.fourchettes[i], 80])].filter(([, [nb]]) => nb);
  const E = b.essai && [["Bot", ...b.essai.bot], ["Bitcoin gardé", ...b.essai.bitcoin]], top = E && Math.max(...E.flatMap((e) => [Math.abs(e[1]), Math.abs(e[2])]));
  const bar = (v, c) => `<span class="cy-tr"><i class="${c}" style="width:${(Math.abs(v) / top * 100).toFixed(1)}%"></i></span>`;
  return `${!b.courbe ? "" : `<section class="card" data-k="cy-bot" data-w="12" data-pub><div class="card-h"><h2>Bot crypto <span class="pill">Argent fictif</span></h2><span class="muted small">${srAgo(Date.parse(b.vu) / 1000)}</span></div>
      <div class="bo-kpi">${k("Valeur", cyUsd(b.valeur), `${cyUsd(b.capital, 0)} au départ`)}${k("Résultat", `<span class="${cyCls(g)}">${cyUsd(g, 2, true)}</span>`, cyR(g / b.capital))}
        ${k("Face au bitcoin", cyPl(g / b.capital - b.bitcoin), `Bitcoin : ${cyR(b.bitcoin)}`)}${k("Pire baisse", pc(b.chute, 1), "depuis le plus haut")}</div></section>
    <section class="card" data-k="cy-bot-courbe" data-w="${b.lignes ? 8 : 12}" data-pub><div class="card-h"><h2>Évolution</h2>${b.courbe_btc ? `<span class="bo-leg"><span><i></i>Bot</span><span><i class="d"></i>Bitcoin gardé</span></span>` : ""}</div>
      <div id="cy_bot" class="cy-cv"></div><p class="muted small">Depuis le ${cyDay(b.depuis)}. Aucun ordre réel n'est envoyé.</p></section>`}
    ${b.lignes ? cyRing(b) : ""}
    ${b.previsions ? cyNextUp(b) : ""}
    ${!b.ordres ? "" : `<section class="card" data-k="cy-bot-ordres" data-w="4" data-pub><div class="card-h"><h2>Derniers ordres fictifs</h2>${b.export ? `<a class="more" href="api/exclusif/historique" download="bot-crypto.csv">Télécharger</a>` : ""}</div>
      ${b.ordres.length ? `<ul class="list cy-log bo-w1">${b.ordres.map((o) => `<li>${cyLg(o.nom)}<span class="t">${o.somme > 0 ? "Achat" : "Vente"} · ${esc(o.nom)}<small>${cyWhen(o.t)}</small></span><span class="r">${cyUsd(Math.abs(o.somme))}<small>${n(o.prix)}</small></span></li>`).join("")}</ul>` : `<p class="empty">Pas encore d'opération</p>`}</section>`}
    ${!E ? "" : `<section class="card" data-k="cy-bot-passe" data-w="${bilan && !bilan.length ? 8 : 4}" data-pub><div class="card-h"><h2>Essai sur le passé</h2><span class="muted small">${esc(b.essai.periode)}</span></div>
      <div class="bo-past"><h3>Gain par an</h3>${E.map(([t, a]) => `<div><span>${t}</span>${bar(a, a >= 0 ? "cy-good" : "cy-bad")}<b>${cyR(a, 1)}</b></div>`).join("")}<h3>Pire baisse</h3>${E.map(([t, , c]) => `<div><span>${t}</span>${bar(c, "cy-bad")}<b>${pc(c)}</b></div>`).join("")}</div>
      <p class="muted small">${E[0][1] < E[1][1] && E[0][2] > E[1][2] ? "<span>Il a gagné moins que le bitcoin, avec des baisses bien plus petites.</span> " : ""}Frais compris. Le passé ne garantit rien.</p></section>`}
    ${!bilan || !bilan.length ? "" : `<section class="card" data-k="cy-bot-bilan" data-w="4" data-pub><div class="card-h"><h2>Prévisions vérifiées</h2><span class="muted small">${anNum(bilan[0][1][0], 0)}</span></div>
      <div class="bo-past">${bilan.map(([t, [nb, ok], but]) => `<h3>${t}</h3><div class="two"><span class="cy-tr"><i class="${ok / nb * 100 >= but - 2 ? "cy-good" : "cy-mid"}" style="width:${(ok / nb * 100).toFixed(1)}%"></i><u style="left:${but}%"></u></span><b>${pc(ok / nb)}</b></div>`).join("")}</div>
      <p class="muted small">Part de prévisions justes. Le trait est le niveau à atteindre.</p></section>`}
    ${!b.eviter ? "" : `<section class="card" data-k="cy-bot-eviter" data-w="4" data-pub><div class="card-h"><h2>Cryptos à éviter</h2></div>
      ${b.eviter.length ? `<ul class="list cy-log bo-w1">${b.eviter.map((x) => `<li>${cyLg(x.nom)}<span class="t">${esc(x.nom)}<small>Montée de ${anNum(x.hausse * 100, 0)} % le ${cyDay(x.jour)}</small></span><span class="r">${cyR(x.depuis, 1)}<small>depuis</small></span></li>`).join("")}</ul>` : `<p class="empty">Aucune ces 7 derniers jours</p>`}
      <p class="muted small">Montées trop rapides pour être saines. Depuis 2023, 7 sur 10 ont baissé dans la semaine.</p></section>`}`;
}
/* Le bot d'alertes : ce qu'il a pris, ce qu'il a laissé, gains et pertes ensemble */
const CY_CANAL = { apprenti: "Apprenti", envolees: "Envolées", baleines: "Baleines", sonar: "Coin Sonar" };
function cyCanal(b) { const c = b.canaux || {}; return CY.canal === "envolees" ? b : c[CY.canal] || c.apprenti || b; }
function cyAlert(b) {
  const n = (v) => cyUsd(v, cyDec(v)), g = b.valeur - b.capital, B = b.bilan, nb = B.gagnes + B.perdus, k = (l, v, s) => `<div><span>${l}</span><b>${v}</b><small>${s}</small></div>`, E = b.essai || {}, X = b.ecole, lignes = X ? X.tri : E.lignes;
  const de = (o) => (o.canal ? ` <span class="muted small">${CY_CANAL[o.canal] || ""}</span>` : "");
  const min = (m) => (m < 60 ? `${anNum(m, 0)} min` : `${anNum(m / 60, 0)} h`), row = (t, v) => `<div class="two"><span>${t}</span><b>${v}</b></div>`;
  return `<section class="card" data-k="cy-al" data-w="12" data-pub><div class="card-h"><h2>Bot alertes <span class="pill">Argent fictif</span></h2><span class="muted small">${srAgo(Date.parse(b.vu) / 1000)}</span></div>
      <div class="bo-kpi">${k("Valeur", cyUsd(b.valeur), `${cyUsd(b.capital, 0)} au départ`)}${k("Résultat", `<span class="${cyCls(g)}">${cyUsd(g, 2, true)}</span>`, cyR(g / b.capital))}
        ${k("Face au bitcoin", cyPl(g / b.capital - b.bitcoin), `Bitcoin : ${cyR(b.bitcoin)}`)}${k("Pire baisse", `${anNum(b.chute * 100, 1)} %`, "depuis le plus haut")}</div></section>
    <section class="card" data-k="cy-al-ouvertes" data-w="8" data-pub><div class="card-h"><h2>Positions ouvertes</h2><span class="muted small">${b.ouvertes.length ? anNum(b.encours || b.ouvertes.length, 0) : ""}</span></div>
      ${b.ouvertes.length ? `<ul class="list cy-log bo-w1">${b.ouvertes.map((o) => `<li>${cyLg(o.nom)}<span class="t">${esc(o.nom)}${de(o)}<small>${(o.sens || b.sens) > 0 ? `Achat à ${n(o.prix)} · ${cyWhen(o.t)}` : `Vente à ${n(o.prix)} · ${cyWhen(o.t)}`}</small></span><span class="r">${cyR(o.gain, 1)}<small><span class="${cyCls(o.gain)}">${cyUsd(o.mise * o.gain, 2, true)}</span></small></span></li>`).join("")}</ul>` : `<p class="empty">Aucune position ouverte</p>`}</section>
    <section class="card" data-k="cy-al-bilan" data-w="4" data-pub><div class="card-h"><h2>Résultats</h2><span class="muted small">${anNum(b.prises, 0)} / ${anNum(b.recues, 0)}</span></div>
      ${nb ? `<div class="al-res">${row("Gagnés", `<span class="pos">${anNum(B.gagnes, 0)}</span>`)}${row("Perdus", `<span class="neg">${anNum(B.perdus, 0)}</span>`)}${row("Gain moyen", B.gain == null ? "–" : cyR(B.gain, 1))}${row("Perte moyenne", B.perte == null ? "–" : cyR(B.perte, 1))}${row("Série en cours", `${anNum(Math.abs(B.serie), 0)} ${B.serie > 0 ? "gagnés" : "perdus"}`)}${row("Durée habituelle", min(B.minutes))}</div>` : `<p class="empty">Aucune position fermée pour l'instant</p>`}</section>
    <section class="card" data-k="cy-al-courbe" data-w="8" data-pub><div class="card-h"><h2>Évolution</h2></div><div id="cy_al" class="cy-cv"></div><p class="muted small">Depuis le ${cyDay(b.depuis)}. Aucun ordre réel n'est envoyé.</p></section>
    <section class="card" data-k="cy-al-recues" data-w="4" data-pub><div class="card-h"><h2>Dernières alertes</h2></div>
      ${b.alertes.length ? `<ul class="list cy-log bo-w1">${b.alertes.map((o) => `<li>${cyLg(o.nom)}<span class="t">${esc(o.nom)}${de(o)}<small>${cyWhen(o.t)} · ${cyR(o.hausse, 1)}</small></span><span class="r">${o.raison ? `<small>${esc(o.raison)}</small>` : `<span class="pill">Prise</span>`}</span></li>`).join("")}</ul>` : `<p class="empty">En attente de la prochaine alerte</p>`}</section>
    <section class="card" data-k="cy-al-fermees" data-w="${lignes ? 4 : 12}" data-pub><div class="card-h"><h2>Positions fermées</h2></div>
      ${b.fermees.length ? `<ul class="list cy-log bo-w1">${b.fermees.map((o) => `<li>${cyLg(o.nom)}<span class="t">${esc(o.nom)}${de(o)}<small>${esc(o.motif)} · ${min(o.minutes)}</small></span><span class="r">${cyR(o.gain, 1)}<small>${cyUsd(o.somme, 2, true)}</small></span></li>`).join("")}</ul>` : `<p class="empty">Aucune position fermée pour l'instant</p>`}</section>
    ${!lignes ? "" : `<section class="card" data-k="cy-al-passe" data-w="8" data-pub><div class="card-h"><h2>${X ? "Apprentissage" : "Essai sur le passé"}</h2></div>
      ${lignes.length ? `<div class="bo-kpi al-ess">${lignes.map((x) => k(esc(x.nom), cyR(x.gain, 2), x.marge ? `${anNum(x.trades, 0)} positions · marge de ${cyR(x.marge[0], 1)} à ${cyR(x.marge[1], 1)}` : `${anNum(x.trades, 0)} positions`)).join("")}</div>` : `<p class="empty">Aucune position fermée pour l'instant</p>`}
      <p class="muted small"><span>Gain moyen par position, frais compris.</span> <span>${X ? `${anNum(X.neuves, 0)} alertes apprises en direct.` : E.prouve ? "Le passé ne garantit rien." : "La marge d'erreur touche zéro : la méthode n'est pas prouvée."}</span>${X && X.moment ? ` <span>Dernier apprentissage : ${cyWhen(X.moment)}</span>` : ""}</p></section>`}`;
}
async function cySimu(pane) {
  clearTimeout(CY.t);
  const d = await api("/simulateur", { bg: true });
  if (!pane.isConnected) return;
  const V = [d.alertes && ["alertes", "Bot alertes"], d.bot && ["bot", "Bot crypto"], ["simu", "Ma simulation"]].filter(Boolean), vue = (V.find(([x]) => x === CY.vue) || V[0])[0], mix = V.length > 1, bot = vue === "bot", al = vue === "alertes";                              // le bot et la simulation ne se mélangent pas
  if (bot || al) Object.assign(d, { actif: false, cryptos: [], tests: [], erreur: "" });
  const canaux = al && d.alertes.canaux ? Object.keys(CY_CANAL).filter((x) => x === "envolees" || d.alertes.canaux[x]) : [], ab = al ? cyCanal(d.alertes) : null, canal = al ? canaux.find((x) => d.alertes.canaux[x] === ab) || "envolees" : "";
  const L = d.cryptos || [], c = L.find((x) => x.crypto === CY.coin) || L[0], left = (pane.querySelector(".cy-chips") || {}).scrollLeft || 0, y = window.scrollY, listes = Object.fromEntries([...pane.querySelectorAll("[data-k] > .cy-log")].map((x) => [x.parentNode.dataset.k, x.scrollTop]));
  pane.innerHTML = `${mix ? `<div class="seg bo-vue" role="group" aria-label="Simulateur">${V.map(([x, t]) => `<button type="button" data-vue="${x}" aria-pressed="${x === vue}">${t}</button>`).join("")}</div>` : ""}${canaux.length ? `<div class="seg bo-vue" role="group" aria-label="Canal">${canaux.map((x) => `<button type="button" data-canal="${esc(x)}" aria-pressed="${x === canal}">${CY_CANAL[x] || esc(x)}</button>`).join("")}</div>` : ""}${d.actif && !CY.form ? `<div class="ou-row cy-bar"><span class="muted small">${CY_BG[d.bougie]}${d.vu ? ` · ${srAgo(Date.parse(d.vu) / 1000)}` : ""}</span><span class="spacer"></span>
      <button class="btn secondary small" type="button" id="cy_p">${d.marche ? "Mettre en pause" : "Reprendre"}</button><button class="btn secondary small" type="button" id="cy_n">Recommencer</button></div>` : ""}
    ${d.erreur ? `<p class="neg small">Hyperliquid ne répond pas. La simulation rattrapera son retard.</p>` : ""}
    ${c ? `<div class="cy-chips" role="group" aria-label="Cryptos suivies">${L.map((x) => `<button type="button" data-c="${esc(x.crypto)}" aria-pressed="${x === c}" title="${CY_ST[x.etat].n}">${cyIc(x.etat)}<b>${esc(x.crypto)}</b><small>${cyP(x.confiance, d.seuil)}</small></button>`).join("")}</div>` : ""}
    <div class="dash" id="ou_grid">${bot ? cyBot(d.bot) : al ? cyAlert(ab) : !d.actif || CY.form ? cyForm(d) : ""}${d.actif ? cyBook(d) : ""}
      ${c ? cyProb(d, c) + cyMat(d, c) + d.etats.map((e) => cyState(d, e)).join("") + cyOpen(d) + cyLog(d)
    : d.actif && d.marche ? `<section class="card" data-k="cy-attente" data-w="8" data-pub><p class="loading">${d.lus < d.total ? `Lecture des cours : ${d.lus} sur ${d.total}` : "Apprentissage du modèle…"}</p></section>` : ""}
      ${d.actif || d.tests.length ? cyPast(d) : ""}</div>`;
  const act = (fn) => async () => { try { await fn(); await cySimu(pane); } catch (e) { toast(e.message); } };
  if (d.actif && d.courbe.length > 1) fzChart($("#cy_cv"), { key: `cy-simu-${d.debut}`, height: 120, candles: false, fmt: (v) => cyUsd(v), points: d.courbe.map(([t, v]) => ({ t, c: v })) });
  if (bot && d.bot.courbe && d.bot.courbe.length > 1) fzChart($("#cy_bot"), { key: `cy-bot-${d.bot.depuis}`, height: () => $("#cy_bot").clientHeight, candles: false, color: "accent", minSpan: d.bot.capital * 0.02, fmt: (v, axis) => cyUsd(v, axis ? 0 : 2),
    points: d.bot.courbe.map(([t, v], i) => ({ t, c: v, ...(d.bot.courbe_btc ? { w: d.bot.courbe_btc[i] } : {}) })), extra: (i) => (d.bot.courbe_btc ? `<span class="muted">Bitcoin gardé : ${cyUsd(d.bot.courbe_btc[i])}</span>` : "") });
  if (al && ab.courbe.length > 1) fzChart($("#cy_al"), { key: `cy-al-${canal}-${ab.depuis}`, height: () => $("#cy_al").clientHeight, candles: false, color: "accent", minSpan: ab.capital * 0.02, fmt: (v, axis) => cyUsd(v, axis ? 0 : 2), points: ab.courbe.map(([t, v]) => ({ t, c: v })) });
  pane.querySelectorAll("[data-bh]").forEach((x) => x.addEventListener("click", act(() => { CY.bh = +x.dataset.bh; })));
  pane.querySelectorAll("[data-vue]").forEach((x) => x.addEventListener("click", act(() => { CY.vue = x.dataset.vue; })));
  pane.querySelectorAll("[data-canal]").forEach((x) => x.addEventListener("click", act(() => { CY.canal = x.dataset.canal; })));
  if (left) pane.querySelector(".cy-chips").scrollLeft = left;
  const f = $("#cy_f"), on = (id, fn) => { const b = $(id); if (b) b.addEventListener("click", act(fn)); };
  if (f) f.addEventListener("submit", (e) => {
    e.preventDefault();
    act(async () => { await send("/simulateur", "POST", { capital: ouV(f, "capital"), bougie: ouV(f, "bougie"), mise: ouV(f, "mise") }); CY.form = false; CY.coin = ""; toast("Simulation démarrée."); })();
  });
  const all = pane.querySelector(".bo-all"); if (all) all.addEventListener("click", act(() => { CY.ball = !CY.ball; }));
  on("#cy_x", () => { CY.form = false; });
  on("#cy_n", () => { CY.form = true; });
  on("#cy_p", () => send("/simulateur", "PUT", { marche: !d.marche }));
  pane.querySelectorAll("[data-c]").forEach((b) => b.addEventListener("click", act(() => { CY.coin = b.dataset.c; })));
  ouGrid(pane);
  if (al) pane.querySelectorAll("[data-k] > .cy-log").forEach((x) => { x.scrollTop = listes[x.parentNode.dataset.k] || 0; });
  if (window.scrollY !== y) window.scrollTo(0, y);
  if (al) cyNext(pane, 15000);
  else if (d.actif && d.marche) cyNext(pane, c ? 20000 : 3000);
}
/* La page suit la simulation toute seule, sans couper une saisie ni un détail ouvert */
function cyNext(pane, ms) {
  clearTimeout(CY.t);
  CY.t = setTimeout(async () => {
    if (!pane.isConnected) return;
    if (document.visibilityState !== "visible" || CY.form || FZG.edit || pane.querySelector("details[open]") || document.querySelector("#lock, .sheet.open")) { cyNext(pane, ms); return; }
    FX.calm = true;
    try { await cySimu(pane); } catch { cyNext(pane, 30000); }
    setTimeout(() => { FX.calm = false; }, 400);
  }, ms);
}

TOOLS.crypto = { title: "Crypto", icon: "coins", optional: true, desc: "Tes cryptos et leur prix moyen, le marché, et un simulateur en argent fictif.", render: cyRender };
