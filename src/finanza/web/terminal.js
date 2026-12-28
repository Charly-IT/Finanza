/* Finanza : Terminal crypto. Un seul écran : graphique, carnet d'ordres, ordres fictifs, et les positions de chacun. Préfixe te.
   Les cours viennent de MEXC (de Binance pour un contrat que MEXC n'a pas). Aucun ordre ne part : le compte est fictif et tenu par Finanza. */

const TE = { t: 0, n: 0, place: "mexc", paire: "BTCUSDT", unite: "15m", vue: 110, dec: 0, pts: [], d: null, sim: null, simAt: 0, onglet: "positions", qui: "tous", livre: "carnet", type: "marche", levier: 5, choix: 5, cote: "", ligne: null, prix: null };
const TE_U = { "1m": "1m", "5m": "5m", "15m": "15m", "1h": "1h", "4h": "4h", "1d": "1j" };
const TE_PAS = { "1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400 };
const teDec = (v) => (v >= 10000 ? 1 : v >= 100 ? 2 : v >= 1 ? 4 : Math.min(12, 3 - Math.floor(Math.log10(v || 1))));
const teN = (v, d) => (v == null ? "—" : new Intl.NumberFormat("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d }).format(v).replace("-", "−"));
const teP = (v) => (v == null || !v ? "—" : teN(v, teDec(v)));
const teK = (v) => new Intl.NumberFormat("fr-FR", { notation: "compact", maximumFractionDigits: v < 1000 ? 3 : 2 }).format(v);
const teQ = (v) => (v >= 1000 ? teK(v) : teN(v, v >= 100 ? 1 : v >= 1 ? 3 : 4));
const teH = (ms) => new Date(ms).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
const teNum = (s) => { const v = parseFloat(String(s ?? "").replace(/[\s\u00a0\u202f]/g, "").replace(",", ".")); return Number.isFinite(v) ? v : null; };
const teSens = (s) => (s > 0 ? `<b class="te-s pos">${tr("Achat")}</b>` : `<b class="te-s neg">${tr("Vente")}</b>`);
const teCle = () => `${TE.place}/${TE.paire}/${TE.unite}`;
const teUrl = (leger) => `/terminal?place=${TE.place}&paire=${encodeURIComponent(TE.paire)}&unite=${TE.unite}${leger ? "&leger=true" : ""}${teBot() ? "&bot=true" : ""}`;
/* Le bot d'alertes : celui qui prend tout. Son compte est à part de celui de l'utilisateur */
const teBot = () => { const a = TE.sim && TE.sim.alertes; return a ? (a.canaux || {}).apprenti || a : null; };
/* Le gain d'une ligne du bot, au dernier cours connu ; un cours trop loin du sien est celui d'une autre crypto */
function teGain(o) {
  const p = TE.prix && TE.prix[`${o.nom}USDT`], s = o.sens || -1, vu = o.prix * (1 + s * o.gain);
  return p && Math.abs(p / vu - 1) < 0.05 ? { gain: s * (p / o.prix - 1), prix: p } : { gain: o.gain, prix: vu };
}
/* La position du bot sur le contrat affiché : celle qui a été touchée dans la liste, sinon la plus récente */
const teLigne = (o) => `${o.nom}${o.t}${o.canal}${o.prix}`;
function teSuivie() {
  const b = teBot(), cours = TE.d && TE.d.ticker.prix, L = b && cours ? b.ouvertes.filter((o) => `${o.nom}USDT` === TE.paire && Math.abs(o.prix / cours - 1) < 0.5) : [];
  return L.find((o) => teLigne(o) === TE.ligne) || L[0] || null;
}
const teBotVal = (b) => b.valeur + b.ouvertes.reduce((n, o) => n + o.mise * (teGain(o).gain - o.gain), 0);

/* Écrit ce HTML dans el en ne touchant qu'à ce qui change : un bouton garde son survol, son clic et sa place pendant que les chiffres bougent.
   La comparaison se fait avec le HTML écrit la fois d'avant (traductions, logos et pastille des onglets s'ajoutent après). */
function teMets(el, html, neuf) {
  const t = document.createElement("template");
  t.innerHTML = html;
  if (neuf || !el._te || !teSuit(el, el._te, t.content)) el.replaceChildren(t.content.cloneNode(true));
  el._te = t.content;
}
const teTexte = (n) => [...n.childNodes].map((x) => (x.nodeType === 3 ? x.nodeValue.trim() : "\u0001")).join("|");
function teAttr(el, a, b) {
  for (const { name } of [...a.attributes]) if (!b.hasAttribute(name)) el.removeAttribute(name);
  for (const { name, value } of [...b.attributes]) if (a.getAttribute(name) !== value) el.setAttribute(name, value);
}
/* Faux si la structure a changé : l'élément est alors réécrit en entier */
function teSuit(el, a, b) {
  const V = [...el.children].filter((x) => !x.matches(".fx-pill")), A = [...a.children], B = [...b.children];
  if (V.length !== A.length) return false;
  if (B.length && B.every((x) => x.dataset.cle) && A.every((x) => x.dataset.cle)) {              // lignes d'une liste : chacune suit sa clé
    const M = new Map(A.map((x, i) => [x.dataset.cle, [V[i], x]]));
    if (M.size !== A.length) return false;
    let ici = V[0] || null;
    for (const x of B) {
      const m = M.get(x.dataset.cle);
      M.delete(x.dataset.cle);
      if (m) teNoeud(m[0], m[1], x);
      const n = m ? m[0] : x.cloneNode(true);
      if (n === ici) ici = ici.nextElementSibling; else el.insertBefore(n, ici);
    }
    M.forEach(([n]) => n.remove());
    return true;
  }
  if (A.length !== B.length || A.some((x, i) => x.tagName !== B[i].tagName) || (A.length && teTexte(a) !== teTexte(b))) return false;
  if (!B.length) {
    if (a.textContent !== b.textContent) { if (el.childNodes.length === 1 && el.firstChild.nodeType === 3 && b.textContent) el.firstChild.nodeValue = b.textContent; else el.textContent = b.textContent; }
    return true;
  }
  B.forEach((x, i) => teNoeud(V[i], A[i], x));
  return true;
}
function teNoeud(el, a, b) {
  if (a.isEqualNode(b)) return;
  teAttr(el, a, b);
  if (!teSuit(el, a, b)) el.replaceChildren(...b.cloneNode(true).childNodes);
}

/* À l'écran, le Terminal se met à jour lui-même : l'app ne le redessine pas */
const teVit = () => !!(TE.pret && document.getElementById("te_cv"));
async function teRender(pane) {
  const n = ++TE.n;
  clearTimeout(TE.t);
  TE.pret = false;
  pane.innerHTML = `<div class="te" data-pub>
    <section class="card te-top" id="te_top"><p class="loading">Chargement…</p></section>
    <section class="card te-chart"><div class="te-bar"><div class="seg" role="group" aria-label="Durée d'une bougie">${Object.entries(TE_U).map(([k, t]) => `<button type="button" data-u="${k}" aria-pressed="${k === TE.unite}">${t}</button>`).join("")}</div><span class="te-ma" id="te_ma"></span></div><div id="te_cv" class="te-cv"></div></section>
    <section class="card te-book"><div class="te-bar"><div class="te-tabs" role="tablist">${[["carnet", "Carnet d'ordres"], ["echanges", "Échanges"]].map(([k, t]) => `<button type="button" role="tab" data-livre="${k}" aria-selected="${k === TE.livre}">${t}</button>`).join("")}</div></div><div id="te_livre"></div></section>
    <section class="card te-form" id="te_form"></section>
    <section class="card te-bas"><div class="te-bar"><div class="te-tabs" role="tablist" id="te_tabs"></div><span class="spacer"></span><div class="seg" role="group" aria-label="Compte affiché" id="te_qui"></div></div><div id="te_liste"></div></section></div>`;
  pane.addEventListener("click", teClick);
  try { TE.sim = await api("/simulateur", { bg: true }); TE.simAt = Date.now(); } catch { TE.sim = TE.sim || null; }
  if (!pane.isConnected || n !== TE.n) return;
  let d = await api(teUrl(false), { bg: true });
  if (d.source === false && !d.connue) {                          // première ouverture : la source se met en route avec la page, et se coupe dans Réglages
    try { await send(`/terminal/source/${TE.place}`, "POST"); d = await api(teUrl(false), { bg: true }); } catch (e) { toast(e.message); }
  }
  if (!pane.isConnected || n !== TE.n) return;
  if (d.source === false) {
    $("#te_liste").closest(".te").innerHTML = `<section class="card te-off"><p>Le Terminal lit les cours publics de MEXC, sans compte.</p><button class="btn" type="button" data-source="${TE.place}">Activer les cours</button></section>`;
    return;
  }
  teRecu(d, false);
  teForm();
  teBas(true);
  teZoom($("#te_cv"));
  TE.pret = true;
  tePlan(pane, n);
}
function tePlan(pane, n) {
  clearTimeout(TE.t);
  TE.t = setTimeout(async () => {
    if (!pane.isConnected || n !== TE.n || !document.getElementById("te_cv")) return;
    if (document.visibilityState === "visible" && !document.getElementById("lock")) {
      try {
        if (Date.now() - TE.simAt > 12000 && TE.sim && (TE.sim.alertes || TE.sim.bot)) { TE.simAt = Date.now(); TE.sim = await api("/simulateur", { bg: true }); }
        const cle = teUrl(false), d = TE.charge === teCle() ? await api(teUrl(true), { bg: true }) : {};          // un contrat en cours de lecture n'est pas mis à jour avant d'être là
        if (pane.isConnected && n === TE.n && cle === teUrl(false) && TE.charge === teCle() && d.source) { FX.calm = true; teRecu(d, true); teBas(false); setTimeout(() => { FX.calm = false; }, 300); }
      } catch { /* source muette : l'écran garde le dernier cours, la demande repart */ }
    }
    tePlan(pane, n);
  }, 2000);
}
/* Un autre contrat ou une autre durée : le graphique est relu en entier */
async function teVoir(o) {
  const avant = { place: TE.place, paire: TE.paire, unite: TE.unite };
  Object.assign(TE, o, { dec: 0 });
  const n = TE.n, cle = teUrl(false), ecran = document.querySelector(".te");
  if (ecran) ecran.setAttribute("aria-busy", "true");
  document.querySelectorAll("[data-u]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.u === TE.unite));
  try {
    let d = await api(cle, { bg: true });
    if (d.source === false && !d.connue) { await send(`/terminal/source/${TE.place}`, "POST"); d = await api(cle, { bg: true }); }
    if (n !== TE.n || cle !== teUrl(false) || !$("#te_cv")) return;
    if (d.source === false) throw new Error(tr("La source de ces cours est désactivée."));
    teRecu(d, false); teForm(); teBas(false);
  } catch (e) {                                       // ce cours manque : l'écran revient au précédent
    if (n === TE.n && cle === teUrl(false)) { Object.assign(TE, avant); document.querySelectorAll("[data-u]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.u === TE.unite)); }
    toast(e.message);
  }
  if (ecran && cle === teUrl(false)) ecran.removeAttribute("aria-busy");
}
function teRecu(d, leger) {
  TE.d = d;
  if (d.prix) TE.prix = d.prix;
  if (d.echanges && d.echanges.length) d.ticker.prix = d.echanges[0][1];          // le dernier échange est le cours le plus frais
  const L = (d.bougies || []).map((b) => ({ t: b[0] * 1000, o: b[1], h: b[2], l: b[3], c: b[4], v: b[5] }));
  if (leger && TE.pts.length && L.length) {
    const t0 = L[0].t;
    if (t0 - TE.pts[TE.pts.length - 1].t > TE_PAS[TE.unite] * 1000) { teVoir({}); return; }               // resté en veille : des bougies manquent
    TE.pts = TE.pts.filter((p) => p.t < t0).concat(L).slice(-500);
  } else if (!leger) { TE.pts = L; TE.charge = teCle(); }
  const der = TE.pts[TE.pts.length - 1], px = d.ticker.prix;
  if (der && px) { der.c = px; der.h = Math.max(der.h, px); der.l = Math.min(der.l, px); }
  for (const k of [5, 10, 30]) { let s = 0; TE.pts.forEach((p, i) => { s += p.c - (i >= k ? TE.pts[i - k].c : 0); p[`m${k}`] = i >= k - 1 ? s / k : null; }); }
  teTop(); teChart(); teLivre(); teCompte();
}
function teTop() {
  const d = TE.d, k = d.ticker, dec = d.dec, f = (t, v, c = "") => `<div><span>${t}</span><b class="${c}">${v}</b></div>`;
  const sens = TE.avant && TE.avantP === TE.paire ? Math.sign(k.prix - TE.avant) : 0;
  if (sens) TE.fleche = sens;
  TE.avant = k.prix; TE.avantP = TE.paire;
  teMets($("#te_top"), `<button type="button" class="te-pair" data-choix aria-label="Choisir un contrat">${lgIcon("sigle", d.nom, d.nom)}<span><b>${esc(d.nom)}<em>USDT</em></b><small>${d.place === "mexc" ? "Perpétuel MEXC" : d.comptant ? "Comptant Binance" : "Perpétuel Binance"}</small></span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></button>
    <div class="te-px ${TE.fleche > 0 ? "pos" : TE.fleche < 0 ? "neg" : ""}">${teN(k.prix, dec)}</div>
    <div class="te-st">${f("Variation 24 h", anPct(k.var * 100, 2), k.var >= 0 ? "pos" : "neg")}${k.index ? f("Indice", teN(k.index, dec)) : ""}${d.comptant ? "" : f("Financement", `${teN(k.funding * 100, 4)} %`)}${f("Plus haut 24 h", teN(k.haut, dec))}${f("Plus bas 24 h", teN(k.bas, dec))}${f("Volume 24 h", `${teK(k.volume)} $`)}</div>`);
}
/* Le graphique : bougies, moyennes 5, 10 et 30, et les niveaux de la position choisie ou de celles du compte sur ce contrat */
function teChart() {
  const box = $("#te_cv");
  if (!box || !TE.pts.length) return;
  const max = Math.max(20, Math.floor((box.clientWidth - 90) / 6)), nb = Math.min(TE.vue, max, TE.pts.length);
  TE.dec = Math.max(0, Math.min(TE.dec, TE.pts.length - nb));
  const pts = TE.pts.slice(TE.pts.length - nb - TE.dec, TE.pts.length - TE.dec), niv = [];
  const mien = TE.d.compte.positions.filter((p) => p.paire === TE.paire && p.place === TE.place);
  for (const p of mien) niv.push([p.entree, tr("Entrée"), p.sens > 0 ? "good" : "bad"], [p.stop, tr("Stop"), "bad"], [p.but, tr("Objectif"), "good"], [p.liq, tr("Liquidation"), "mid"]);
  for (const o of TE.d.compte.ordres.filter((x) => x.paire === TE.paire && x.place === TE.place)) niv.push([o.prix, tr("Limite"), "accent"]);
  const l = teSuivie(), z = l && l.trace;
  if (l) niv.push([l.prix, tr("Entrée du bot"), "accent"], [l.stop, tr("Stop du bot"), "bad"], [l.but, tr("Objectif du bot"), "good"]);
  if (z) for (const [k, nom] of [["r", "Résistance"], ["s", "Support du cours"]]) for (const [p] of z[k]) niv.push([p, tr(nom), "mid"]);
  const der = pts[pts.length - 1];
  teMets($("#te_ma"), [5, 10, 30].map((k, i) => (der[`m${k}`] ? `<span class="te-m${i}">MA${k} ${teN(der[`m${k}`], TE.d.dec)}</span>` : "")).join("") + (z ? `<span class="te-avis">${teSens(l.sens)} <span>${{ resistance: "Sur une résistance", support: "Sur un support" }[z.ou] || "Entre deux niveaux"}</span> <b class="${z.tendance > 0 ? "pos" : "neg"}">${z.tendance > 0 ? "Tendance en hausse" : "Tendance en baisse"}</b></span>` : ""));
  fzChart(box, { key: `te-${TE.place}-${TE.paire}-${TE.unite}`, height: () => box.clientHeight, mode: "candle", points: pts, fmt: (v) => teN(v, TE.d.dec), mas: ["m5", "m10", "m30"], levels: niv.filter((x) => x[0]), cadre: l ? [l.stop, l.but].filter(Boolean) : [], apres: z ? (box.clientWidth < 600 ? 5 : 10) : 0, traces: z ? [[z.l[0] * 1000, z.l[1], z.l[2] * 1000, z.l[3], z.tendance > 0 ? "good" : "bad"]] : [] });
}
function teZoom(box) {
  box.addEventListener("wheel", (e) => { e.preventDefault(); TE.vue = Math.max(25, Math.min(400, Math.round(TE.vue * (e.deltaY > 0 ? 1.15 : 0.87)))); teChart(); }, { passive: false });
  let x0 = null, d0 = 0;
  box.addEventListener("pointerdown", (e) => { if (e.pointerType === "mouse") { x0 = e.clientX; d0 = TE.dec; } });
  box.addEventListener("pointermove", (e) => { if (x0 !== null && e.buttons) { const pas = box.clientWidth / Math.max(1, TE.vue), dec = Math.max(0, Math.round(d0 + (e.clientX - x0) / pas)); if (dec !== TE.dec) { TE.dec = dec; teChart(); } } });
  ["pointerup", "pointerleave"].forEach((n) => box.addEventListener(n, () => { x0 = null; }));
}
function teLivre() {
  const box = $("#te_livre"), d = TE.d;
  if (!box) return;
  const dec = d.dec, tete = (a, b, c) => `<div class="te-l te-lh"><span>${a}</span><span>${b}</span><span>${c}</span></div>`;
  if (TE.livre === "echanges") {
    teMets(box, tete("Prix", "Quantité", "Heure") + (d.echanges || []).slice(0, 25).map((x) => `<div class="te-l"><b class="${x[3] > 0 ? "pos" : "neg"}">${teN(x[1], dec)}</b><span>${teQ(x[2])}</span><span>${teH(x[0])}</span></div>`).join(""));
    return;
  }
  if (!d.carnet) { teMets(box, `<p class="empty">Carnet indisponible</p>`); return; }
  const nb = window.innerWidth < 1024 ? 7 : 12, cote = (L, c) => { let s = 0; const R = L.slice(0, nb).map(([p, q]) => [p, q, s += p * q]); return R.map(([p, q, t]) => `<div class="te-l" style="--w:${(t / (s || 1) * 100).toFixed(0)}%" data-px="${+p}"><b class="${c}">${teN(p, dec)}</b><span>${teQ(q)}</span><span>${teK(t)}</span></div>`); };
  teMets(box, `${tete("Prix", "Quantité", "Total $")}<div class="te-a">${cote(d.carnet.asks, "neg").reverse().join("")}</div><div class="te-mil ${TE.fleche > 0 ? "pos" : TE.fleche < 0 ? "neg" : ""}">${teN(d.ticker.prix, dec)}</div><div class="te-b">${cote(d.carnet.bids, "pos").join("")}</div>`);
}

/* ---------- l'ordre fictif ---------- */
function teForm() {
  const f = $("#te_form"), d = TE.d, old = $("#te_f");
  if (!f) return;
  const v = old ? Object.fromEntries(new FormData(old)) : {}, L = [1, 2, 3, 5, 10, 20, 50, 100, 200].filter((x) => x <= d.levier);
  TE.levier = L.includes(TE.choix) ? TE.choix : L[L.length - 1];
  const prix = TE.type === "limite" ? (TE.cote === TE.paire ? v.prix : "") || String(d.ticker.prix).replace(".", ",") : "";
  TE.cote = TE.type === "limite" ? TE.paire : "";
  f.innerHTML = `<form id="te_f" autocomplete="off"><div class="te-bar"><div class="seg te-type" role="group" aria-label="Type d'ordre">${[["marche", "Marché"], ["limite", "Limite"]].map(([k, t]) => `<button type="button" data-type="${k}" aria-pressed="${k === TE.type}">${t}</button>`).join("")}</div>
      <label class="te-lev"><span class="sr-only">Levier</span><select name="levier" class="bu-sel">${L.map((x) => `<option value="${x}" ${x === TE.levier ? "selected" : ""}>${x}x</option>`).join("")}</select></label></div>
    <p class="te-disp"><span>Disponible</span><b id="te_dispo"></b></p>
    ${TE.type === "limite" ? `<label>Prix<input name="prix" inputmode="decimal" value="${esc(prix)}" required></label>` : ""}
    <label>Marge ($)<input name="marge" inputmode="decimal" value="${esc(v.marge || "")}" placeholder="0" required></label>
    <input type="range" id="te_pc" min="0" max="100" step="5" value="0" aria-label="Part du disponible">
    <div class="te-pc">${[0, 25, 50, 75, 100].map((x) => `<button type="button" data-pc="${x}">${x} %</button>`).join("")}</div>
    <div class="te-2"><label>Stop<input name="stop" inputmode="decimal" value="${TE.garde === TE.paire ? esc(v.stop || "") : ""}" placeholder="Facultatif"></label><label>Objectif<input name="but" inputmode="decimal" value="${TE.garde === TE.paire ? esc(v.but || "") : ""}" placeholder="Facultatif"></label></div>
    <div class="te-calc" id="te_calc"></div>
    <div class="te-2"><button class="btn te-long" type="submit" value="achat">Acheter</button><button class="btn te-short" type="submit" value="vente" ${d.comptant ? "disabled" : ""}>Vendre</button></div>
    <p class="muted small">Argent fictif, vrais cours. Aucun ordre n'est envoyé.</p></form>`;
  TE.garde = TE.paire;
  const g = $("#te_f");
  g.addEventListener("input", (e) => {
    if (e.target.name === "levier") TE.levier = TE.choix = +e.target.value;
    if (e.target.id === "te_pc") teMarge(+e.target.value);
    teCompte();
  });
  g.addEventListener("submit", teEnvoi);
  teCompte();
}
/* La marge pour une part du disponible, frais d'entrée mis de côté */
const teMax = () => TE.d.compte.dispo / (1 + TE.levier * TE.d.frais);
function teMarge(pc) { $("#te_f").elements.marge.value = pc ? teN(Math.floor(teMax() * pc) / 100, 2).replace(/[\s\u00a0\u202f]/g, "") : ""; $("#te_pc").value = pc; }
function teCompte() {
  const g = $("#te_f"), d = TE.d;
  if (!g || !d) return;
  $("#te_dispo").textContent = cyUsd(d.compte.dispo);
  const m = teNum(g.elements.marge.value) || 0, L = TE.levier, p = (TE.type === "limite" && teNum(g.elements.prix.value)) || d.ticker.prix, liq = (s) => Math.max(0, p * (1 - s * (1 / L - d.mmr))), li = (t, v) => `<div><span>${t}</span><b>${v}</b></div>`;
  if (document.activeElement !== $("#te_pc")) $("#te_pc").value = Math.min(100, m / (teMax() || 1) * 100);
  teMets($("#te_calc"), `${li("Taille", m ? `${cyUsd(m * L, 0)} · ${teQ(m * L / p)} ${esc(d.nom)}` : "—")}${li("Frais d'entrée", m ? cyUsd(m * L * d.frais, 2) : "—")}${d.comptant ? "" : li("Liquidation à l'achat", teP(liq(1))) + li("Liquidation à la vente", teP(liq(-1)))}`);
}
async function teEnvoi(e) {
  e.preventDefault();
  const g = e.target, sens = (e.submitter && e.submitter.value) || "achat", x = g.elements, b = [...g.querySelectorAll("[type=submit]")];
  b.forEach((y) => { y.disabled = true; });
  try {
    const r = await send("/terminal/ordre", "POST", { place: TE.place, paire: TE.paire, sens, type: TE.type, levier: TE.levier, marge: x.marge.value, stop: x.stop.value, but: x.but.value, ...(TE.type === "limite" ? { prix: x.prix.value } : {}) });
    toast(r.pris ? tr("Position ouverte.") : tr("Ordre placé."));
    TE.onglet = r.pris ? "positions" : "ordres"; if (TE.qui === "bot") TE.qui = "tous";
    x.marge.value = x.stop.value = x.but.value = "";
    await teMaj();
  } catch (err) { toast(err.message); }
  b.forEach((y) => { y.disabled = y.value === "vente" && TE.d.comptant; });
}
async function teMaj() { if (TE.charge !== teCle()) return; const cle = teUrl(false), d = await api(teUrl(true), { bg: true }); if (d.source && cle === teUrl(false) && $("#te_cv")) { teRecu(d, true); teBas(true); } }

/* ---------- le bas de l'écran : positions, ordres, historique, résultats ---------- */
function teBas(force) {
  const box = $("#te_liste"), b = teBot(), c = TE.d.compte, s = TE.sim || {};
  if (!box) return;
  const nb = (b ? b.encours || b.ouvertes.length : 0) * (TE.qui !== "moi") + c.positions.length * (TE.qui !== "bot" || !b);
  const T = [["positions", "Positions", nb], ["ordres", "Ordres", c.ordres.length], ["historique", "Historique"], ["resultats", "Résultats"], s.bot && ["bot", "Bot crypto"], ["auto", "Automatique"]].filter(Boolean);
  if (!T.some(([k]) => k === TE.onglet)) TE.onglet = "positions";
  teMets($("#te_tabs"), T.map(([k, t, n]) => `<button type="button" role="tab" data-onglet="${k}" aria-selected="${k === TE.onglet}">${t}${n == null ? "" : ` <i>${anNum(n, 0)}</i>`}</button>`).join(""));
  const mix = b && ["positions", "historique", "resultats"].includes(TE.onglet);
  $("#te_qui").hidden = !mix;
  teMets($("#te_qui"), mix ? [["tous", "Tous"], ["moi", "Moi"], ["bot", "Bot"]].map(([k, t]) => `<button type="button" data-qui="${k}" aria-pressed="${k === TE.qui}">${t}</button>`).join("") : "");
  document.querySelectorAll(".te .seg").forEach(fxSeg);
  if (["bot", "auto"].includes(TE.onglet)) {
    if (force || box.dataset.o !== TE.onglet) { box.dataset.o = TE.onglet; box._te = null; box.innerHTML = `<p class="loading">Chargement…</p>`; cySimu(box, TE.onglet === "bot" ? "bot" : "simu").catch((e) => { box.innerHTML = `<p class="empty">${esc(e.message)}</p>`; }); }
    return;
  }
  clearTimeout(CY.t);
  if (!force && box.dataset.o === TE.onglet && box.contains(document.activeElement) && document.activeElement.tagName === "INPUT") return;      // une saisie en cours reste en place
  if (TE.onglet === "resultats" && !force && box.dataset.o === "resultats" && Date.now() - (TE.resAt || 0) < 12000) return;
  const garde = box.dataset.o === TE.onglet;
  box.dataset.o = TE.onglet;
  if (TE.onglet === "resultats") { TE.resAt = Date.now(); teRes(box, b, c, !garde); return; }
  teMets(box, { positions: tePos, ordres: teOrd, historique: teHist }[TE.onglet](b, c), !garde);
}
const teMoi = () => !teBot() || TE.qui !== "bot", teLui = () => teBot() && TE.qui !== "moi";
const teTab = (T, R, vide) => (R.length ? `<div class="te-tw"><table class="te-t"><thead><tr>${T.map((t) => `<th>${t}</th>`).join("")}</tr></thead><tbody>${R.join("")}</tbody></table></div>` : `<p class="empty">${vide}</p>`);
const teNomCase = (o, place, ici) => `<td class="te-nom"><button type="button" data-voir="${esc(o.paire || `${o.nom}USDT`)}" data-place="${place}" ${ici}>${lgIcon("sigle", o.nom, o.nom)}<span>${esc(o.nom)}<small>${teSens(o.sens)} ${o.levier || 1}x</small></span></button></td>`;
const teQui = (bot) => (teBot() && TE.qui === "tous" ? `<td data-l="${esc(tr("Compte"))}">${bot ? tr("Bot") : tr("Moi")}</td>` : "");
const teC = (l, v, c = "") => `<td data-l="${esc(tr(l))}" class="${c}${v === "—" ? " te-nul" : ""}">${v}</td>`;
function tePos(b, c) {
  const R = [], tous = b && TE.qui === "tous";
  if (teMoi()) for (const p of c.positions) R.push(`<tr data-cle="${esc(p.id)}">${teNomCase(p, p.place, "")}${teQui(false)}${teC("Marge", cyUsd(p.marge))}${teC("Entrée", teP(p.entree))}${teC("Cours", teP(p.prix))}${teC("Liquidation", teP(p.liq))}${TE.modif === p.id ? `<td data-l="${esc(tr("Stop / objectif"))}" class="te-ed"><input data-stop inputmode="decimal" aria-label="Stop" value="${p.stop ? String(p.stop).replace(".", ",") : ""}" placeholder="Stop"><input data-but inputmode="decimal" aria-label="Objectif" value="${p.but ? String(p.but).replace(".", ",") : ""}" placeholder="Objectif"><button type="button" class="btn small" data-garder="${esc(p.id)}">OK</button></td>`
    : teC("Stop / objectif", `<button type="button" class="te-lk" data-modif="${esc(p.id)}">${p.stop || p.but ? `${teP(p.stop)} / ${teP(p.but)}` : tr("Ajouter")}</button>`, "te-so")}${teC("Gain", `<b class="${cyCls(p.gain)}">${cyUsd(p.gain, 2, true)}</b><small>${cyR(p.gain / p.marge)}</small>`, "te-g")}<td class="te-ac"><button type="button" class="btn secondary small" data-fermer="${esc(p.id)}" data-part="50">50 %</button><button type="button" class="btn secondary small" data-fermer="${esc(p.id)}" data-part="100">Fermer</button></td></tr>`);
  if (teLui()) for (const o of b.ouvertes) { const g = teGain(o); R.push(`<tr data-cle="${esc(teLigne(o))}">${teNomCase(o, "binance", `data-ligne="${esc(teLigne(o))}"`)}${teQui(true)}${teC("Marge", cyUsd(o.mise))}${teC("Entrée", teP(o.prix))}${teC("Cours", teP(g.prix))}${teC("Liquidation", "—")}${teC("Stop / objectif", o.stop ? `${teP(o.stop)} / ${teP(o.but)}` : "—", "te-so")}${teC("Gain", `<b class="${cyCls(g.gain)}">${cyUsd(o.mise * g.gain, 2, true)}</b><small>${cyR(g.gain)}</small>`, "te-g")}<td class="te-ac"><small class="muted">${o.fin ? `Ferme à ${new Date(o.fin).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}` : ""}</small></td></tr>`); }
  return teTab(["Contrat", ...(tous ? ["Compte"] : []), "Marge", "Entrée", "Cours", "Liquidation", "Stop / objectif", "Gain", ""], R, "Aucune position ouverte");
}
function teOrd(_b, c) {
  return teTab(["Contrat", "Marge", "Prix demandé", "Cours", "Stop / objectif", "Placé le", ""], c.ordres.map((o) => `<tr data-cle="${esc(o.id)}">${teNomCase(o, o.place, "")}${teC("Marge", cyUsd(o.marge))}${teC("Prix demandé", teP(o.prix))}${teC("Cours", teP(o.cours))}${teC("Stop / objectif", `${teP(o.stop)} / ${teP(o.but)}`, "te-so")}${teC("Placé le", cyWhen(o.t))}<td class="te-ac"><button type="button" class="btn secondary small" data-annuler="${esc(o.id)}">Annuler</button></td></tr>`), "Aucun ordre en attente");
}
function teHist(b, c) {
  const L = [...(teMoi() ? c.journal.map((j) => ({ nom: j.nom, paire: j.paire, place: j.place, sens: j.sens, levier: j.levier, entree: j.entree, prix: j.prix, gain: j.gain, pc: j.gain / j.marge, motif: j.motif, t: j.a, bot: false })) : []),
    ...(teLui() ? b.fermees.map((o) => ({ nom: o.nom, place: "binance", sens: o.sens, levier: 1, entree: o.entree, prix: o.prix, gain: o.somme, pc: o.gain, motif: o.motif, t: o.t, bot: true })) : [])].sort((x, y) => Date.parse(y.t) - Date.parse(x.t));
  return teTab(["Contrat", ...(b && TE.qui === "tous" ? ["Compte"] : []), "Entrée", "Sortie", "Motif", "Fermée le", "Gain"], L.map((o) => `<tr data-cle="${esc(`${o.nom}${o.t}${o.bot}${o.gain}`)}">${teNomCase(o, o.place, "")}${teQui(o.bot)}${teC("Entrée", teP(o.entree))}${teC("Sortie", teP(o.prix))}${teC("Motif", esc(tr(o.motif)))}${teC("Fermée le", cyWhen(o.t))}${teC("Gain", `<b class="${cyCls(o.gain)}">${cyUsd(o.gain, 2, true)}</b><small>${cyR(o.pc)}</small>`, "te-g")}</tr>`), "Aucune position fermée");
}
function teRes(box, b, c, neuf) {
  const k = (l, v, s = "") => `<div><span>${l}</span><b>${v}</b><small>${s}</small></div>`, gain = (v, cap) => [`<span class="${cyCls(v)}">${cyUsd(v, 2, true)}</span>`, cyR(v / cap)];
  const bloc = (t, i, v, cap, g, p, plus) => { const [x, y] = gain(v - cap, cap); return `<div class="te-r"><h3>${t}</h3><div class="bo-kpi">${k("Valeur", cyUsd(v), `${cyUsd(cap, 0)} au départ`)}${k("Résultat", x, y)}${k("Gagnés", anNum(g, 0), g + p ? `${anNum(g / (g + p) * 100, 0)} %` : "")}${k("Perdus", anNum(p, 0))}</div><div id="${i}" class="te-rc"></div>${plus}</div>`; };
  const H = [];
  if (teMoi()) H.push(bloc("Moi", "te_c1", c.valeur, c.capital, c.gagnes, c.perdus, `<button type="button" class="btn secondary small" data-zero>Recommencer à zéro</button>`));
  if (teLui()) {
    const X = b.ecole;
    H.push(bloc("Bot", "te_c2", teBotVal(b), b.capital, b.bilan.gagnes, b.bilan.perdus, X ? `<ul class="te-ec">${X.tri.map((x) => `<li><span>${esc(tr(x.nom))}<small>${anNum(x.trades, 0)} ${tr(x.trades > 1 ? "positions" : "position")}</small></span><b>${cyR(x.gain, 2)}</b></li>`).join("")}</ul><p class="muted small"><span>Gain moyen par position, frais compris.</span> <span>${anNum(X.neuves, 0)} alertes apprises en direct.</span></p>` : ""));
  }
  teMets(box, `<div class="te-rs">${H.join("")}</div>`, neuf);
  for (const [i, x, cap] of [["#te_c1", c.courbe, c.capital], b && ["#te_c2", b.courbe, b.capital]].filter(Boolean)) if ($(i) && x.length > 1) fzChart($(i), { key: `te-res${i}`, height: () => $(i).clientHeight, candles: false, color: "accent", minSpan: cap * 0.02, fmt: (v, axis) => cyUsd(v, axis ? 0 : 2), points: x.map(([t, v]) => ({ t, c: v })) });
}

/* ---------- choisir un contrat ---------- */
async function teChoix() {
  const s = document.createElement("div");
  s.className = "te-ch";
  s.innerHTML = `<div class="te-chb card" role="dialog" aria-modal="true" aria-label="Choisir un contrat"><input type="search" placeholder="Rechercher une crypto" aria-label="Rechercher une crypto" autocomplete="off"><div class="te-chl"><p class="loading">Chargement…</p></div></div>`;
  document.body.append(s);
  const q = s.querySelector("input"), l = s.querySelector(".te-chl"), fin = () => { s.remove(); document.removeEventListener("keydown", echap, true); }, echap = (e) => { if (e.key === "Escape") { e.stopPropagation(); fin(); } };
  document.addEventListener("keydown", echap, true);
  s.addEventListener("click", (e) => { const b = e.target.closest("[data-p]"); if (b) { fin(); TE.ligne = null; teVoir({ place: "mexc", paire: b.dataset.p }); } else if (e.target === s) fin(); });
  window.addEventListener("hashchange", fin, { once: true });
  if (matchMedia("(pointer: fine)").matches) q.focus();
  try {
    const L = await api("/terminal/contrats", { bg: true }), dessine = () => {
      const w = q.value.trim().toUpperCase(), R = L.filter((x) => x.nom.toUpperCase().includes(w)).sort((x, y) => (w ? y.nom.toUpperCase().startsWith(w) - x.nom.toUpperCase().startsWith(w) : 0)).slice(0, 60);
      l.innerHTML = R.length ? R.map((x) => `<button type="button" data-p="${esc(x.paire)}">${lgIcon("sigle", x.nom, x.nom)}<span>${esc(x.nom)}<small>${teK(x.volume)} $</small></span><b>${teP(x.prix)}<small class="${x.var >= 0 ? "pos" : "neg"}">${anPct(x.var * 100, 2)}</small></b></button>`).join("") : `<p class="empty">Aucun contrat</p>`;
    };
    q.addEventListener("input", dessine); dessine();
  } catch (e) { l.innerHTML = `<p class="empty">${esc(e.message)}</p>`; }
}

async function teClick(e) {
  const b = e.target.closest("button, [data-px]");
  if (!b || !b.closest(".te")) return;
  const d = b.dataset, fait = async (fn, dit) => { b.disabled = true; try { await fn(); if (dit) toast(tr(dit)); await teMaj(); } catch (x) { toast(x.message); } b.disabled = false; };
  if (d.u) teVoir({ unite: d.u });
  else if ("choix" in d) teChoix();
  else if (d.livre) { TE.livre = d.livre; document.querySelectorAll("[data-livre]").forEach((x) => x.setAttribute("aria-selected", x === b)); teLivre(); }
  else if (d.type) { TE.type = d.type; teForm(); }
  else if (d.pc) { teMarge(+d.pc); teCompte(); }
  else if (d.px) { TE.type = "limite"; teForm(); $("#te_f").elements.prix.value = d.px.replace(".", ","); teCompte(); }
  else if (d.onglet) { TE.onglet = d.onglet; teBas(true); }
  else if (d.qui) { TE.qui = d.qui; teBas(true); }
  else if (d.voir) { TE.ligne = d.ligne || null; await teVoir({ place: d.place, paire: d.voir }); if (window.innerWidth < 1024) $("#te_top").scrollIntoView({ block: "start" }); }
  else if (d.fermer) fait(() => send(`/terminal/fermer/${encodeURIComponent(d.fermer)}`, "POST", { part: +d.part }), "Position fermée.");
  else if (d.annuler) fait(() => api(`/terminal/ordre/${encodeURIComponent(d.annuler)}`, { method: "DELETE" }), "Ordre annulé.");
  else if (d.modif) { TE.modif = d.modif; teBas(true); $("[data-stop]").focus(); }
  else if (d.garder) { const r = b.closest("td"); fait(async () => { await send(`/terminal/position/${encodeURIComponent(d.garder)}`, "PUT", { stop: r.querySelector("[data-stop]").value, but: r.querySelector("[data-but]").value }); TE.modif = ""; }); }
  else if ("zero" in d) { if (b.dataset.sur) fait(() => send("/terminal/recommencer", "POST"), "Compte fictif remis à zéro."); else { b.dataset.sur = "1"; b.textContent = tr("Tout effacer ?"); TE.resAt = Date.now() + 8000; } }
  else if (d.source) { try { await send(`/terminal/source/${d.source}`, "POST"); teRender($("#cy_pane")); } catch (x) { toast(x.message); } }
}
