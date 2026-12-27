/* Finanza : Réglages › Banques et courtiers. Tout ce que Finanza sait relier, et comment ; les guides pas à pas des liaisons. Préfixe li. */

/* Les principales banques de chaque pays, d'après la documentation d'Enable Banking. La liste complète s'affiche une fois l'application reliée. */
const LI_BANKS = Object.fromEntries(`FR|BNP Paribas|Crédit Agricole|Société Générale|La Banque Postale|Crédit Mutuel|CIC|LCL|Banque Populaire|Caisse d'Épargne|BBVA
BE|BNP Paribas Fortis|KBC|CBC|Belfius|ING|Argenta|Crelan|Bank Van Breda|BBVA|Wise
LU|Spuerkeess|BGL BNP Paribas|ING|Banque de Luxembourg|Société Générale|Deutsche Bank|Banque Raiffeisen
DE|Deutsche Bank|Commerzbank|Postbank|HypoVereinsbank|DKB|ING|Volksbanken Raiffeisenbanken|Sparkasse|Trade Republic
ES|CaixaBank|BBVA|Banco Santander|Banco Sabadell|Bankinter|Kutxabank|Unicaja Banco
IT|Intesa Sanpaolo|UniCredit|Banco BPM|BCC Iccrea|Crédit Agricole Cariparma|BPER Banca|Monte dei Paschi di Siena|Banca Mediolanum|Poste Italiane|ING|BBVA
NL|ABN AMRO|ING|Rabobank|ASN Bank|RegioBank|SNS Bank|Triodos Bank|Van Lanschot Kempen|Handelsbanken
PT|Caixa Geral de Depósitos|Millennium BCP|Santander Totta|Novo Banco|Banco BPI|Banco Montepio|BBVA
AT|Erste Bank|Raiffeisen Bank|BAWAG|UniCredit Bank Austria|Oberbank
IE|AIB|Bank of Ireland|Permanent TSB|Revolut
FI|OP|Nordea|S-Pankki|Danske Bank|Säästöpankki|Aktia|American Express
SE|Swedbank|SEB|Handelsbanken|Nordea|Länsförsäkringar Bank|Danske Bank|American Express
DK|Danske Bank|Nordea|Jyske Bank|Sydbank|Nykredit Bank|Spar Nord Bank|Arbejdernes Landsbank|Saxo|VestjyskBank
NO|DNB|SpareBank 1|Nordea|Handelsbanken|Danske Bank|Sparebanken Norge
PL|PKO Bank Polski|Bank Pekao|Santander Bank Polska|mBank|ING Bank Śląski|Bank Millennium|Alior Bank
EE|Swedbank|SEB|LHV|Luminor|Coop Bank|Citadele
LV|SEB|Swedbank|Luminor|Citadele|Revolut
LT|SEB|Swedbank|Luminor|Artea|Revolut|Paysera|URBO|Citadele
BG|UniCredit Bulbank|DSK Bank|Postbank|United Bulgarian Bank
HR|Zagrebačka banka|Privredna banka Zagreb|Erste Bank|OTP banka|Raiffeisenbank Austria|Croatia banka
CY|Bank of Cyprus|Eurobank|Alpha Bank
CZ|Česká spořitelna|ČSOB|Komerční banka|Raiffeisenbank|MONETA Money Bank|Fio banka
GR|National Bank of Greece|Piraeus Bank|Alpha Bank|Eurobank
HU|OTP Bank|K&H Bank|Raiffeisen Bank|MBH Bank|Oberbank
IS|Arion Bank|Íslandsbanki|Landsbankinn|Kvika Bank|indó
LI|LGT Bank|Liechtensteinische Landesbank|VP Bank|Bank Frick|Bendura Bank|Neue Bank
MT|Bank of Valletta|HSBC|APS Bank|Lombard Bank|BNF Bank|FCM Bank|Izola Bank
RO|Banca Comercială Română|Banca Transilvania|BRD|ING|UniCredit Bank|Raiffeisen Bank|OTP Bank
SK|Slovenská sporiteľňa|VÚB banka|Tatra banka|ČSOB|Poštová banka|365.bank|Oberbank
SI|Nova Ljubljanska banka|OTP banka|Intesa Sanpaolo Bank|Delavska hranilnica`.split("\n").map((l) => l.split("|")).map(([c, ...names]) => [c, names]));
/* Courtiers que Finanza ne lit pas directement : le fichier des positions y remplace la liaison. Pays vide : plusieurs pays. */
const LI_FILES = `BoursoBank:FR|Bourse Direct:FR|Fortuneo:FR|Saxo|Degiro|Trade Republic|XTB|Scalable Capital|Lightyear|Freedom24|Revolut|BUX|EasyBourse:FR|flatex:DE AT|comdirect:DE|Consorsbank:DE|Swissquote:CH LU|PostFinance:CH|Bolero:BE|Keytrade Bank:BE|Fineco:IT|Directa:IT|MyInvestor:ES|Renta 4:ES|Nordnet:SE NO DK FI|Avanza:SE|Hargreaves Lansdown:GB|AJ Bell:GB|interactive investor:GB|Freetrade:GB|Charles Schwab:US|Fidelity:US|Vanguard:US GB|Robinhood:US|E*TRADE:US|Webull:US|Questrade:CA|Wealthsimple:CA|CommSec:AU|SelfWealth:AU|Sharesies:NZ AU`.split("|").map((x) => x.split(":")).map(([n, c = ""]) => [n, c]);
const LI_WALLETS = `Ledger|Trezor|MetaMask|Phantom|Trust Wallet|Rabby|Electrum`.split("|");
const LI_MORE = { GB: "Royaume-Uni", CH: "Suisse", US: "États-Unis", CA: "Canada", AU: "Australie", NZ: "Nouvelle-Zélande" };
const LI_HOW = { auto: "Automatique", file: "Fichier", addr: "Adresse publique" };
const LI_ICON = { banque: "bank", courtier: "trend", crypto: "coins", portefeuille: "lock" };
const LI = { ctry: "", q: "", pick: null };                   // la banque choisie dans la liste, retrouvée à l'écran Banque

const liPlain = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
const liCountry = (c) => (BK2_COUNTRIES.find(([k]) => k === c) || [])[1] || LI_MORE[c] || "";

/* ---------- guides pas à pas : une étape ouverte à la fois, retrouvée au retour d'un autre site ---------- */
const liAt = (id) => { try { return +localStorage.getItem(`fzGuide:${id}`) || 0; } catch { return 0; } };
const liList = (...rows) => `<ul class="li-do">${rows.map((x) => `<li>${x}</li>`).join("")}</ul>`;
const liCopy = (name, value) => `<div class="li-c"><span class="t"><small translate="no">${esc(name)}</small><code translate="no">${esc(value)}</code></span>
  <button class="btn secondary small" type="button" data-copy="${esc(value)}">Copier</button></div>`;
const liOut = (url, label) => `<a class="btn secondary small" href="${esc(url)}" target="_blank" rel="noopener">${label}</a>`;
function liGuide(id, steps, help = []) {
  const at = Math.min(liAt(id), steps.length - 1);
  return `<ol class="li-g" data-guide="${esc(id)}">${steps.map(([t, body], i) => `<li class="${i < at ? "ok" : ""}"><details ${i === at ? "open" : ""}><summary><span class="t">${t}</span></summary>
      <div>${body}${i < steps.length - 1 ? `<button class="btn small" type="button" data-next="${i + 1}">Étape suivante</button>` : ""}</div></details></li>`).join("")}</ol>
    ${help.length ? rgMore("Un problème ?", `<dl class="li-q">${help.map(([q, a]) => `<dt>${q}</dt><dd>${a}</dd>`).join("")}</dl>`) : ""}`;
}
function liWire(box) {
  const g = box.querySelector("[data-guide]");
  if (!g) return;
  const all = [...g.children];
  g.querySelectorAll("[data-next]").forEach((b) => b.addEventListener("click", () => {
    const n = +b.dataset.next;
    try { localStorage.setItem(`fzGuide:${g.dataset.guide}`, String(n)); } catch { /* rien */ }
    all.forEach((li, i) => { li.classList.toggle("ok", i < n); li.querySelector("details").open = i === n; });
    const s = all[n].querySelector("summary");
    s.focus({ preventScroll: true }); s.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }));
  g.querySelectorAll("[data-copy]").forEach((b) => b.addEventListener("click", () => navigator.clipboard.writeText(b.dataset.copy).then(() => toast("Copié."), () => toast("Copie refusée par le navigateur : sélectionne le texte."))));
}
const liDone = (id) => { try { localStorage.removeItem(`fzGuide:${id}`); } catch { /* rien */ } };

/* ---------- ce que Finanza sait relier ---------- */
function liAll(co, ex) {
  const out = [];
  Object.entries(LI_BANKS).forEach(([c, names]) => names.forEach((n) => out.push({ n, k: "banque", c, how: "auto", eb: c })));
  co.forEach((x) => out.push({ n: x.name, k: x.kind, c: x.country, how: "auto", co: x.id }));
  out.push({ n: "Interactive Brokers", k: "courtier", c: "", how: "auto", go: "ibkr" });
  LI_FILES.forEach(([n, c]) => out.push({ n, k: "courtier", c, how: "file" }));
  Object.entries(ex).forEach(([id, x]) => out.push({ n: x.name, k: "crypto", c: "", how: "auto", ex: id }));
  LI_WALLETS.forEach((n) => out.push({ n, k: "portefeuille", c: "", how: "addr" }));
  return out.map((x, i) => ({ ...x, i, s: liPlain(x.n) }));
}

async function setLinks(pane) {
  let b, f, ib, co, ex, accs;
  try { [b, f, ib, co, ex, accs] = await Promise.all([api("/bank"), api("/finary"), api("/ibkr"), api("/courtiers"), api("/exchanges"), api("/accounts"), cdProfile()]); } catch (e) { rgFail(pane, e); return; }
  if (!pane.isConnected) return;
  const again = () => { if (pane.isConnected) setLinks(pane); };
  const all = liAll(co, ex), check = ["À vérifier", "mid"], st = (x) => (x.lost || x.error || x.same.length ? check : x.on ? ["Relié"] : ["Fichier"]);
  const on = [...b.sessions.map((x) => ["bank", x.bank, x.ended ? ["Accord terminé", "mid"] : b.lost || b.error ? check : ["Relié"], `href="#/reglages/banque"`]),
    ...(f.on || f.lost ? [["pie", "Finary", st(f), `href="#/reglages/finary"`]] : []),
    ...(ib.on || ib.lost || ib.accounts.length ? [["trend", "Interactive Brokers", st(ib), `href="#/reglages/ibkr"`]] : []),
    ...co.filter((x) => x.on || x.lost).map((x) => [LI_ICON[x.kind], x.name, st(x), `data-co="${esc(x.id)}"`]),
    ...accs.filter((a) => a.exchange).map((a) => ["coins", a.name, a.auto && a.auto.error ? check : ["Relié"], `data-acc="${esc(a.id)}"`])];
  const home = (state.profile || {}).country, ctries = [...BK2_COUNTRIES, ...Object.entries(LI_MORE)].sort((x, y) => tr(x[1]).localeCompare(tr(y[1]), I18N_LOCALE));
  if (!LI.ctry) LI.ctry = liCountry(home) ? home : "FR";
  pane.innerHTML = `${on.length ? `<section class="card"><div class="card-h"><h2>Déjà reliés</h2></div><ul class="rg-l">${on.map(([ic, n, v, to]) => {
      const tag = to.startsWith("href") ? "a" : "button";
      return `<li><${tag} class="rg-r" ${tag === "button" ? `type="button"` : ""} ${to}>${shIcon(ic)}<span class="t" translate="no">${esc(n)}</span><span class="rg-v ${esc(v[1] || "")}">${v[0]}</span>${shIcon("next")}</${tag}></li>`;
    }).join("")}</ul></section>` : ""}
    <section class="card li-p"><form class="rg-f" role="search"><label class="grow">Rechercher<input id="li_q" type="search" placeholder="Banque, courtier, crypto" value="${esc(LI.q)}" autocomplete="off"></label>
        <label>Pays<select id="li_c">${ctries.map(([k, l]) => `<option value="${k}" ${k === LI.ctry ? "selected" : ""}>${l}</option>`).join("")}</select></label></form>
      <div id="li_l"></div></section>`;
  const list = $("#li_l"), row = (x, where) => `<li><button class="rg-r" type="button" data-i="${+x.i}">${shIcon(LI_ICON[x.k])}<span class="t"><span translate="no">${esc(x.n)}</span>${where ? `<small>${where}</small>` : ""}</span>
      <span class="rg-v">${LI_HOW[x.how]}</span>${shIcon("next")}</button></li>`;
  const near = (x) => !x.c || x.c.split(" ").includes(LI.ctry);
  const other = `<ul class="rg-l">${[["bank", "Toutes les banques d'Enable Banking", "Dans 30 pays d'Europe", "banque"], ["pie", "Finary", "Si tes comptes y sont déjà réunis", "finary"], ["wallet", "Compte tenu à la main", "Tu notes son solde quand tu veux", "comptes"]]
    .map(([ic, n, d, to]) => `<li><a class="rg-r" href="#/reglages/${to}">${shIcon(ic)}<span class="t">${n}<small>${d}</small></span>${shIcon("next")}</a></li>`).join("")}</ul>`;
  const draw = () => {
    const q = liPlain(LI.q);
    if (q) {
      const hit = all.filter((x) => ` ${x.s}`.includes(` ${q}`) || q.length > 2 && x.s.replace(/ /g, "").includes(q.replace(/ /g, ""))).sort((a, c) => near(c) - near(a) || a.s.localeCompare(c.s)).slice(0, 40);
      list.innerHTML = `${hit.length ? `<ul class="rg-l">${hit.map((x) => row(x, x.c.split(" ").map(liCountry).filter(Boolean).join(", "))).join("")}</ul>` : `<p class="muted">Aucun nom ne correspond. Trois autres façons de suivre ce compte :</p>`}${hit.length ? rgMore("Il n'est pas dans la liste", other) : other}`;
    } else {
      const part = (k) => all.filter((x) => k.includes(x.k) && near(x));
      const auto = (a, c) => (c.how === "auto") - (a.how === "auto");
      const g = [["Banques", part(["banque"])], ["Courtiers", part(["courtier"]).sort(auto)], ["Plateformes crypto", part(["crypto"])], ["Portefeuilles crypto", part(["portefeuille"])]];
      list.innerHTML = g.filter(([, l]) => l.length).map(([t, l], i) => rgMore(t, `<ul class="rg-l">${l.map((x) => row(x)).join("")}</ul>`, String(l.length)).replace("<details", `<details ${i ? "" : "open"}`)).join("") + rgMore("Autre établissement", other);
    }
    list.querySelectorAll("[data-i]").forEach((el) => el.addEventListener("click", () => liOpen(all[+el.dataset.i], { co, ex, again })));
  };
  draw();
  pane.querySelector("form").addEventListener("submit", (e) => e.preventDefault());
  $("#li_q").addEventListener("input", (e) => { LI.q = e.target.value; draw(); });
  $("#li_c").addEventListener("change", (e) => { LI.ctry = e.target.value; draw(); });
  pane.querySelectorAll("[data-co]").forEach((el) => el.addEventListener("click", () => liOpen(all.find((x) => x.co === el.dataset.co), { co, ex, again })));
  pane.querySelectorAll("[data-acc]").forEach((el) => el.addEventListener("click", () => cdAccount(el.dataset.acc, again)));
}

/* Ouvre ce qui relie cet établissement : l'écran Banque, celui d'Interactive Brokers, ou une fenêtre avec son guide */
function liOpen(x, ctx) {
  if (x.eb) { LI.pick = { c: x.eb, n: x.n }; location.hash = "#/reglages/banque"; return; }
  if (x.go) { location.hash = `#/reglages/${x.go}`; return; }
  const back = document.createElement("div"), was = document.activeElement;
  back.className = "gd-back";
  document.body.appendChild(back);
  document.documentElement.classList.add("gd-on");
  const esc_ = (e) => { if (e.key === "Escape") close(); };
  const close = (redraw) => { document.removeEventListener("keydown", esc_); back.remove(); document.documentElement.classList.remove("gd-on"); if (redraw === true) ctx.again(); else if (was && was.isConnected) was.focus(); };
  back.innerHTML = `<div class="cd-cat cd-acct" role="dialog" aria-modal="true" aria-labelledby="li_t"><header class="gd-head"><h2 id="li_t" translate="no">${esc(x.n)}</h2>
      <button class="icon-btn" type="button" data-close aria-label="Fermer">${shIcon("close")}</button></header><div class="cd-acct-b li-b rg"></div></div>`;
  back.addEventListener("click", (e) => { if (e.target === back || e.target.closest("[data-close]")) close(); });
  document.addEventListener("keydown", esc_);                 // sur la page : le bouton cliqué, en attente, perd la main
  const box = back.querySelector(".li-b");
  if (x.co) liDirect(box, ctx.co.find((c) => c.id === x.co), close);
  else if (x.ex) liExchange(box, x.ex, ctx.ex[x.ex], close);
  else liByHand(box, x, close);
  back.querySelector("[data-close]").focus({ preventScroll: true });
}

const LI_KEY = {
  trading212: ["https://www.trading212.com", "Ouvrir Trading 212", ["Dans l'app ou sur le site, ouvre le menu, puis « Settings » et « API (Beta) ».", "Accepte l'avertissement, puis choisis « Generate API key ».",
    "Nomme-la Finanza et ne garde que la lecture du compte et du portefeuille. Laisse les ordres décochés.", "Copie la clé et la clé secrète : la seconde ne s'affiche qu'une fois.", "Trading 212 ne l'ouvre qu'aux comptes Invest et Stocks ISA."]],
  etoro: ["https://www.etoro.com/settings/trade", "Ouvrir eToro", ["Dans « Settings », puis « Trading », descends jusqu'à « API Key Management ».", "Choisis « Create New Key », avec l'environnement « Real » et le seul droit « Read ».",
    "Valide avec le code reçu sur ton téléphone, puis copie la clé publique et la clé utilisateur."]],
  starling: ["https://developer.starlingbank.com", "Ouvrir Starling Developers", ["Connecte-toi, relie ton compte Starling, puis ouvre « Personal Access ».", "Crée un jeton avec les seuls droits « account:read », « account-list:read » et « balance:read ».", "Copie le jeton : il ne s'affiche qu'une fois."]],
  up: ["https://api.up.com.au", "Ouvrir Up", ["Sur cette page, ou dans l'app Up sous « Data Sharing », demande un jeton d'accès personnel.", "Copie-le. Un nouveau jeton remplace le précédent.", "Ce jeton ne permet aucun paiement."]],
  akahu: ["https://my.akahu.nz", "Ouvrir Akahu", ["Akahu réunit les banques de Nouvelle-Zélande. Crée ton profil et relie ta première banque.", "Ouvre « Developers », accepte leurs conditions et active la double authentification.",
    "Copie les deux jetons : « App ID Token » et « User Access Token ». Cet accès personnel est gratuit et ne permet aucun paiement."]],
};
const liField = ([id, label], big) => `<label class="wide">${label}${big ? `<textarea data-f="${id}" rows="4" spellcheck="false" autocomplete="off" required></textarea>` : `<input data-f="${id}" type="password" spellcheck="false" autocomplete="off" required>`}</label>`;
const liKeep = (name) => `<p class="muted small">La clé reste chiffrée sur ce PC et ne sert qu'à lire tes comptes chez ${esc(name)}.</p>`;
const liOnly = `<label class="al-sw wide"><input type="checkbox" data-ro> Ma clé n'a que le droit de consulter</label>`;
const liBody = (f) => ({ ...Object.fromEntries([...f.querySelectorAll("[data-f]")].map((i) => [i.dataset.f, i.value])), readonly: !!(f.querySelector("[data-ro]") || {}).checked });
function liSend(box, id, fn) {
  const f = box.querySelector("form");
  f.addEventListener("submit", (e) => {
    e.preventDefault();
    mcWait(f.querySelector("button[type=submit]"), async () => { await fn(liBody(f)); liDone(id); });
  });
}

/* Un courtier ou une banque qui donne sa propre clé de lecture */
function liDirect(box, s, close) {
  const [url, open, rows] = LI_KEY[s.id], form = `<form class="rg-f" autocomplete="off">${s.fields.map((f) => liField(f)).join("")}${s.free ? liOnly : ""}<button class="btn" type="submit">Relier</button></form>${liKeep(s.name)}`;
  const link = async (body) => { await send(`/courtiers/${s.id}`, "PUT", body); toast(`${s.name} est relié.`); close(true); };
  if (!s.on) {
    box.innerHTML = `${s.lost ? `<p class="neg small">La clé enregistrée n'est pas lisible sur ce PC : saisis-la à nouveau.</p>` : ""}${liGuide(s.id, [["Crée ta clé de lecture", liList(...rows) + liOut(url, open)], ["Donne-la à Finanza", form]])}`;
    liWire(box); liSend(box, s.id, link);
    return;
  }
  box.innerHTML = `${seRows(s.accounts)}${s.error ? `<p class="neg small">${esc(s.error)}</p>` : ""}
    <p class="muted small">${s.last_sync ? `<span>Dernière lecture : ${seWhen(s.last_sync)}.</span> ` : ""}<span>Lecture toutes les heures.</span></p>
    <div class="actions"><button class="btn secondary small" type="button" data-sync>${shIcon("sync")}<span>Actualiser maintenant</span></button><button class="btn secondary small" type="button" data-off>Déconnecter</button></div>
    ${rgMore("Remplacer la clé", form)}`;
  const again = () => close(true);
  seSame(box, s.same, again);
  box.querySelectorAll("[data-acc]").forEach((b) => b.addEventListener("click", () => { close(); cdAccount(b.dataset.acc, () => {}); }));
  box.querySelector("[data-sync]").addEventListener("click", (e) => mcWait(e.currentTarget, async () => { await send(`/courtiers/${s.id}/sync`, "POST"); toast("Comptes à jour."); again(); }));
  bkConfirm(box.querySelector("[data-off]"), "Confirmer", async () => { await api(`/courtiers/${s.id}`, { method: "DELETE" }); toast(`${s.name} est déconnecté. Les comptes restent, en saisie manuelle.`); again(); });
  liSend(box, s.id, link);
}

/* Une plateforme crypto : le compte n'est créé que si la clé est bonne */
function liExchange(box, id, x, close) {
  const names = { key: "Clé d'API", secret: "Secret", passphrase: "Phrase secrète de la clé (passphrase)" };
  box.innerHTML = liGuide(`ex-${id}`, [["Crée ta clé de lecture", `<p>${esc(x.help)}</p>`],
    ["Donne-la à Finanza", `<form class="rg-f" autocomplete="off">${x.fields.map((f) => liField([f, names[f]], id === "coinbase" && f === "secret")).join("")}${x.check ? "" : liOnly}<button class="btn" type="submit">Relier</button></form>${liKeep(x.name)}
      ${x.check ? `<p class="muted small">Finanza vérifie les droits de la clé et la refuse si elle permet d'acheter ou de retirer.</p>` : ""}`]]);
  liWire(box);
  liSend(box, `ex-${id}`, async (body) => {
    if (!SR.list) await srLoad();
    if (!srOn("coingecko") && !(await srInstall("coingecko"))) return;      // les cours : sans eux, pas de valeur
    await send(`/exchanges/${id}`, "POST", body);
    toast(`${x.name} est relié.`); close(true);
  });
}

/* Ni clé ni accord possibles : un fichier de positions, ou une adresse publique */
function liByHand(box, x, close) {
  const file = x.how === "file";
  box.innerHTML = `${liList(...(file ? ["Finanza ne se relie pas directement à ce courtier. Le fichier de tes positions suffit.", "Dans ton espace client, télécharge tes positions ou ton portefeuille, en CSV ou en Excel.", "Crée le compte ici, puis choisis ce fichier dans sa fiche. Recommence quand tes lignes changent : les cours, eux, se mettent à jour seuls."]
    : ["Finanza suit une adresse publique, en lecture seule. Il refuse les phrases de récupération et les clés privées.", "Dans ton portefeuille, choisis « Recevoir » et copie l'adresse.", "Crée le compte ici, puis colle l'adresse dans sa fiche."]))}
    <div class="actions"><button class="btn" type="button" data-new>Créer le compte</button></div>`;
  box.querySelector("[data-new]").addEventListener("click", (e) => mcWait(e.currentTarget, async () => {
    const a = await send("/accounts", "POST", { name: x.n, type: file ? "bourse" : "crypto", institution: x.n });
    close(true); cdAccount(a.id, () => {});
  }));
}
