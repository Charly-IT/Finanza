/* Essai complet du serveur de comptes, sur une base locale neuve : node test.mjs [adresse]
   Lancer avant : npx wrangler dev --local --port 8797 --test-scheduled */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { randomBytes } from "node:crypto";
import { registerHooks } from "node:module";
import { execSync } from "node:child_process";
const B = process.argv[2] || "http://127.0.0.1:8797", CODE = readFileSync(new URL(".dev.vars", import.meta.url), "utf8").match(/CODE_ADMIN=(\w+)/)[1];
let n = 0;
const cle = () => randomBytes(32).toString("hex"), adresse = () => `10.0.${++n >> 8}.${n & 255}`;
async function q(m, p, o, h = {}) {
  const r = await fetch(B + p, { method: m, redirect: "manual", headers: { "CF-Connecting-IP": h.ip || adresse(), ...(o ? { "Content-Type": "application/json" } : {}), ...(h.j ? { Authorization: `Bearer ${h.j}` } : {}), ...(h.c ? { Cookie: h.c } : {}), ...(h.o === null ? {} : { Origin: h.o || B }) }, body: o ? JSON.stringify(o) : undefined });
  return { s: r.status, d: await r.json().catch(() => null), c: (r.headers.get("set-cookie") || "").split(";")[0], r };
}
async function paquet(j, v, t) {                                                    // dépose (t) ou relit le paquet d'un compte
  const r = await fetch(`${B}/v1/donnees`, { method: t === undefined ? "GET" : "PUT", headers: { "CF-Connecting-IP": adresse(), Authorization: `Bearer ${j}`, ...(v === undefined ? {} : { "X-Version": String(v) }) }, body: t });
  return { s: r.status, t: await r.text(), v: Number(r.headers.get("x-version")) };
}
const b64 = (n) => randomBytes(n).toString("base64"), env60 = () => b64(60);
const suf = randomBytes(3).toString("hex"), A = { pseudo: `Lea-${suf}`, cle: cle() }, base = { accord: "oui", langue: "fr", pays: "FR", version: "1.14.0", systeme: "Windows" };
// inscription
assert.equal((await q("POST", "/v1/inscription", { ...A, ...base, accord: "non" })).s, 400);
for (const x of [{ solde: "1200" }, { banque: "X" }, { pays: "France" }, { version: "ma banque" }, { email: "pasunmail" }, { pseudo: "a" }, { pseudo: "x<b>y" }, { cle: "motdepasse" }, { langue: 3 }]) assert.equal((await q("POST", "/v1/inscription", { ...A, ...base, ...x })).s, 400, JSON.stringify(x));
let r = await q("POST", "/v1/inscription", { ...A, ...base, email: "lea@example.org" });
assert.equal(r.s, 201); const j = r.d.jeton;
assert.deepEqual(Object.keys(r.d.compte).sort(), ["cree_le", "email", "langue", "pays", "pseudo", "systeme", "version", "vu_le"]);
assert.equal((await q("POST", "/v1/inscription", { ...A, pseudo: A.pseudo.toUpperCase(), ...base })).s, 409);
assert.equal((await q("POST", "/v1/inscription", { pseudo: "Admin", cle: cle(), ...base })).s, 409);
// connexion
assert.equal((await q("POST", "/v1/connexion", { ...A, cle: cle() })).s, 401);
assert.equal((await q("POST", "/v1/connexion", { pseudo: "personne", cle: cle() })).s, 401);
const j2 = (await q("POST", "/v1/connexion", A)).d.jeton; assert.ok(j2 && j2 !== j);
assert.equal((await q("GET", "/v1/moi", null, { j })).d.compte.email, "lea@example.org");
assert.equal((await q("GET", "/v1/moi")).s, 401);
assert.equal((await q("POST", "/v1/moi", { patrimoine: "5000" }, { j })).s, 400);
r = await q("POST", "/v1/moi", { version: "1.15.0", email: "" }, { j }); assert.equal(r.d.compte.version, "1.15.0"); assert.equal(r.d.compte.email, null);
await q("POST", "/v1/deconnexion", {}, { j: j2 }); assert.equal((await q("GET", "/v1/moi", null, { j: j2 })).s, 401);
// données du compte : un paquet fermé, jamais deux appareils l'un sur l'autre
const jd = (await q("POST", "/v1/connexion", A)).d.jeton, etat = async (x = j) => (await q("GET", "/v1/donnees/etat", null, { j: x })).d;
assert.deepEqual(await etat(), { version: 0, taille: 0, le: null, cles: null });
assert.equal((await q("GET", "/v1/donnees/etat")).s, 401); assert.equal((await paquet("0".repeat(64), 0, b64(90))).s, 401);
assert.equal((await paquet(j, 0, b64(90))).s, 409);                                 // pas encore de clé : rien ne s'enregistre
assert.equal((await paquet(j)).s, 404);
const E1 = env60(), E2 = env60();
assert.equal((await q("PUT", "/v1/donnees/cles", { action: "creer", mdp: "motdepasse", secours: E2 }, { j })).s, 400);
assert.equal((await q("PUT", "/v1/donnees/cles", { action: "creer", mdp: E1, secours: E2, cle: "x" }, { j })).s, 400);
assert.equal((await q("PUT", "/v1/donnees/cles", { action: "creer", mdp: E1, secours: E2 }, { j })).s, 200);
assert.equal((await q("PUT", "/v1/donnees/cles", { action: "creer", mdp: env60(), secours: env60() }, { j: jd })).s, 409);       // l'autre appareil n'écrase pas la clé
const p1 = b64(3000), gros = b64(3_600_000), v0 = (await etat()).version; assert.ok(v0 > 1.7e9);                                // jamais un numéro déjà servi
assert.equal((await paquet(j, v0, p1)).s, 200); assert.equal((await paquet(jd, v0, b64(300))).s, 409);
let x = await paquet(jd); assert.equal(x.t, p1); assert.equal(x.v, v0 + 1);
const course = await Promise.all([paquet(j, v0 + 1, gros), paquet(jd, v0 + 1, b64(500))]);     // deux appareils en même temps : un seul passe, entier
assert.deepEqual(course.map((c) => c.s).sort(), [200, 409]);
if (course[0].s === 409) assert.equal((await paquet(j, v0 + 2, gros)).s, 200);
x = await paquet(jd); assert.equal(x.t.length, gros.length); assert.equal(x.t, gros);                                            // relu en plusieurs morceaux, à l'identique
const ici = (await etat()).version; assert.equal(ici, x.v);
for (const [t, s] of [["court", 400], ["<script>".repeat(40), 400], [b64(4_600_000), 413]]) assert.equal((await paquet(j, ici, t)).s, s);
assert.equal((await paquet(j, "x", p1)).s, 400);
let d = await etat(); assert.deepEqual(d.cles, { mdp: E1, secours: E2 }); assert.equal(d.taille, gros.length); assert.ok(d.le > 1.7e9);
const E3 = env60(); await q("PUT", "/v1/donnees/cles", { secours: E3 }, { j }); assert.deepEqual((await etat()).cles, { mdp: E1, secours: E3 });
// mot de passe changé depuis l'app : l'ancien est exigé, la clé suit, les autres appareils sont déconnectés
const A2 = { ...A, cle: cle() }, E4 = env60();
assert.equal((await q("POST", "/v1/mot-de-passe", { ancienne: cle(), cle: A2.cle, mdp: E4 }, { j })).s, 403); assert.equal((await etat()).cles.mdp, E1);
const jn = (await q("POST", "/v1/mot-de-passe", { ancienne: A.cle, cle: A2.cle, mdp: E4 }, { j })).d.jeton;
assert.equal((await q("GET", "/v1/moi", null, { j })).s, 401); assert.equal((await q("GET", "/v1/moi", null, { j: jd })).s, 401);
assert.equal((await etat(jn)).cles.mdp, E4); assert.equal((await paquet(jn)).t, gros);
const jr = (await q("POST", "/v1/mot-de-passe", { ancienne: A2.cle, cle: A.cle }, { j: jn })).d.jeton; assert.equal((await etat(jr)).cles.mdp, E4);
// recommencer efface l'ancien paquet ; retirer ses données garde le compte
assert.equal((await q("PUT", "/v1/donnees/cles", { action: "recommencer", mdp: E1, secours: E2 }, { j: jr })).s, 200);
let e = await etat(jr); assert.equal(e.taille, 0); assert.ok(e.version > 1.7e9); assert.equal((await paquet(jr)).s, 404); assert.equal((await paquet(jr, e.version, p1)).s, 200);
assert.equal((await q("DELETE", "/v1/donnees", null, { j: jr })).s, 200); assert.equal((await etat(jr)).cles, null); assert.equal((await q("GET", "/v1/moi", null, { j: jr })).s, 200);
await q("PUT", "/v1/donnees/cles", { action: "creer", mdp: E1, secours: E2 }, { j: jr }); e = await etat(jr); assert.equal((await paquet(jr, e.version, p1)).s, 200);
assert.equal((await q("GET", "/v1/utilisateurs", null, { j: jr })).s, 403);          // la liste est réservée à l'admin
// limite d'essais
let s; for (let i = 0; i < 12; i++) s = (await q("POST", "/v1/connexion", { ...A, cle: cle() }, { ip: "9.9.9.9" })).s; assert.equal(s, 429);
s = []; for (let i = 0; i < 14; i++) { s.push((await q("POST", "/v1/connexion", { ...A, cle: cle() }, { ip: "9.9.9.8" })).s); await q("POST", "/v1/connexion", A, { ip: "9.9.9.8" }); }
assert.deepEqual([s.slice(0, 10).every((x) => x === 401), s.at(-1)], [true, 429]);                                       // réussir avec son compte ne remet pas le compteur à zéro
for (let i = 0; i < 25; i++) assert.equal((await q("POST", "/v1/connexion", A, { ip: "9.9.9.7" })).s, 200);              // et des connexions réussies ne bloquent personne
s = 0; for (let i = 0; i < 12; i++) s = (await q("POST", "/v1/connexion", { ...A, cle: cle() }, { ip: `2001:db8:7:9:${i}::${i + 1}` })).s; assert.equal(s, 429);      // tout un réseau IPv6 compte pour un
s = await Promise.all(Array.from({ length: 30 }, () => q("POST", "/v1/connexion", { ...A, cle: cle() }, { ip: "9.9.9.6" }))); assert.equal(s.filter((x) => x.s === 401).length, 10);     // ni en même temps
s = []; for (let i = 0; i < 52; i++) s.push((await q("POST", "/v1/nouveau-mot-de-passe", { pseudo: `cible-${suf}`, cle: cle(), code: "0000" })).s); assert.deepEqual([s[49], s[51]], [401, 429]);      // code de remplacement : par compte aussi
// demandes trop grosses ou en clair
const brut = (p, h, body, m = "POST") => fetch(B + p, { method: m, redirect: "manual", headers: { "CF-Connecting-IP": adresse(), ...h }, body, duplex: "half" });
const flux = (t, n) => new ReadableStream({ start(c) { for (let i = 0; i < n; i++) c.enqueue(new TextEncoder().encode(t)); c.close(); } });
assert.equal((await brut("/v1/connexion", {}, "x".repeat(2001))).status, 413); assert.equal((await brut("/v1/connexion", {}, flux("x".repeat(1000), 40))).status, 413);      // taille annoncée, ou tue
assert.equal((await brut("/v1/connexion", {}, flux(JSON.stringify({ ...A }), 1))).status, 200);
for (const t of ["[]", "null", "{", '"x"', '{"pseudo":{"a":1}}', '{"__proto__":{"role":"admin"}}', '{"pseudo":"a","role":"admin"}']) assert.equal((await brut("/v1/connexion", {}, t)).status, 400, t);
// admin
for (const p of ["comptes"]) { assert.equal((await q("GET", `/admin/api/${p}`)).s, 401); assert.equal((await q("GET", `/admin/api/${p}`, null, { c: `fz_admin=${j}` })).s, 401); }
const P = { pseudo: "patron", cle: cle() };
assert.equal((await q("POST", "/admin/api/premier", { ...P, code: "faux" })).s, 401);
assert.equal((await q("POST", "/admin/api/premier", { ...P, code: CODE }, { o: "https://ailleurs.example" })).s, 403);
assert.equal((await q("POST", "/admin/api/premier", { ...P, code: CODE }, { o: null })).s, 403);
const deux = await Promise.all([q("POST", "/admin/api/premier", { ...P, code: CODE }), q("POST", "/admin/api/premier", { pseudo: "autre", cle: cle(), code: CODE })]);
assert.deepEqual(deux.map((x) => x.s).sort(), [201, 409]);                          // deux créations en même temps : une seule passe
const c = deux.find((x) => x.s === 201).c, set = deux.find((x) => x.s === 201).r.headers.get("set-cookie");
assert.match(set, /HttpOnly; SameSite=Strict/);
assert.equal((await q("POST", "/admin/api/connexion", A)).s, 401);                   // un membre n'entre pas
r = await q("GET", `/admin/api/comptes?q=${suf}`, null, { c }); assert.equal(r.d.trouves, 1);
assert.ok(!/hash|"sel"|jeton|reinit|secours|marque/.test(JSON.stringify(r.d)) && !JSON.stringify(r.d).includes(p1)); const id = r.d.comptes[0].id;
assert.ok(r.d.securite.refus > 60 && r.d.securite.blocages >= 4); assert.deepEqual(Object.keys(r.d.securite).sort(), ["blocages", "refus"]);      // combien, jamais qui
assert.deepEqual(Object.keys(r.d.donnees).sort(), ["n", "octets"]); assert.ok(r.d.donnees.n >= 1);                               // la place prise, rien d'autre
assert.equal((await q("GET", `/admin/api/comptes?q=${encodeURIComponent("' OR 1=1 --")}&tri=x;drop`, null, { c })).d.trouves, 0);
assert.equal((await q("GET", "/admin/api/comptes?q=patron", null, { c })).d.trouves, 0);
for (const tri of ["constructor", "__proto__", "toString", ""]) assert.equal((await q("GET", `/admin/api/comptes?tri=${tri}`, null, { c })).s, 200, tri);      // un mot du langage n'est pas un tri
assert.equal((await q("POST", "/admin/api/compte", { id, action: "suspendre" }, { o: "https://ailleurs.example", c })).s, 403);
// mot de passe oublié : seulement pour un compte avec e-mail
assert.equal((await q("POST", "/admin/api/compte", { id, action: "code" }, { c })).s, 409);
await q("POST", "/v1/moi", { email: "lea@example.org" }, { j: jr });
const code = (await q("POST", "/admin/api/compte", { id, action: "code" }, { c })).d.code, N = { pseudo: A.pseudo, cle: cle() };
assert.equal((await q("POST", "/v1/nouveau-mot-de-passe", { ...N, code: "0000" })).s, 401);
r = await q("POST", "/v1/nouveau-mot-de-passe", { ...N, code: code.toLowerCase() }); assert.equal(r.s, 200);
assert.equal((await q("GET", "/v1/moi", null, { j: jr })).s, 401); assert.equal((await q("POST", "/v1/connexion", A)).s, 401);
assert.equal((await q("POST", "/v1/nouveau-mot-de-passe", { ...N, code })).s, 401);
const ABO = ["prioritaire", "bot_valeur", "bot_bilan", "bot_passe", "bot_jour", "bot_btc_eth", "bot_30", "bot_eviter", "bot_alerte", "bot_alerte_moi", "bot_export", "pep_bilan", "pep_passees", "pep_liste", "pep_raisons", "pep_alerte"], DEV = [...ABO, "essais", "factices"];
// rôles : l'admin les accorde, l'app les reçoit avec le compte, personne ne se les donne
const role = (o, h = { c }) => q("POST", "/admin/api/compte", { id, action: "role", ...o }, h), moi = async () => (await q("GET", "/v1/moi", null, { j: r.d.jeton })).d.compte;
assert.ok(!("role" in await moi()) && !("droits" in await moi()));
for (const x of ["admin", "constructor", "__proto__", "Dev", ""]) assert.equal((await role({ role: x })).s, 400, x);
assert.equal((await role({})).s, 400); assert.equal((await role({ role: "dev" }, { c, o: "https://ailleurs.example" })).s, 403); assert.equal((await role({ role: "dev" }, {})).s, 401);
assert.equal((await role({ role: "dev" }, { c: `fz_admin=${r.d.jeton}` })).s, 401); assert.equal((await q("POST", "/v1/moi", { role: "dev" }, { j: r.d.jeton })).s, 400);
assert.equal((await q("POST", "/v1/inscription", { pseudo: `Max-${suf}`, cle: cle(), ...base, role: "dev" })).s, 400); assert.ok(!("role" in await moi()));
assert.equal((await role({ role: "dev" })).s, 200); let m = await moi(); assert.deepEqual([m.role, m.droits, "admin" in m], ["dev", DEV, false]);
m = (await q("POST", "/v1/moi", { version: "2.2.0" }, { j: r.d.jeton })).d.compte; assert.deepEqual([m.role, m.droits], ["dev", DEV]);      // le passage du jour ne l'efface pas
const vus = async (x) => (await q("GET", `/admin/api/comptes?q=${suf}&role=${x}`, null, { c })).d;
assert.deepEqual([(await vus("dev")).trouves, (await vus("abonne")).trouves, (await vus("")).trouves, (await vus("constructor")).trouves, (await vus("admin")).trouves], [1, 0, 1, 1, 1]);
assert.ok((await vus("")).roles.dev >= 1 && !("admin" in (await vus("")).roles)); assert.equal((await vus("dev")).comptes[0].role, "dev");
assert.equal((await role({ role: "abonne" })).s, 200); m = await moi(); assert.deepEqual([m.role, m.droits], ["abonne", ABO]);
assert.equal((await role({ role: "membre" })).s, 200); assert.ok(!("role" in await moi()));
// grille des droits : départ, changement, droit d'une personne, coupure, fin d'abonnement, historique
const G = (o, h = { c }) => q(o ? "POST" : "GET", "/admin/api/droits", o, h), P1 = (o, h = { c }) => q("POST", "/admin/api/compte", { id, action: "droits", ...o }, h), histo = async () => (await q("GET", "/admin/api/historique", null, { c })).d.lignes;
const coupe = (o, h = { c }) => q("POST", "/admin/api/coupure", o, h), jourA = (n) => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10);
for (const h of [{}, { c: `fz_admin=${r.d.jeton}` }]) { assert.equal((await G(null, h)).s, 401); assert.equal((await G({ changements: "abonne:bot_30=0" }, h)).s, 401); assert.equal((await P1({ changements: "bot_30=1" }, h)).s, 401); assert.equal((await coupe({ groupe: "bot", coupe: "1" }, h)).s, 401); assert.equal((await q("GET", "/admin/api/historique", null, h)).s, 401); }
assert.equal((await G({ changements: "abonne:bot_30=0" }, { c, o: "https://ailleurs.example" })).s, 403); assert.equal((await coupe({ groupe: "bot", coupe: "1" }, { c, o: "https://ailleurs.example" })).s, 403);
let g = (await G()).d; assert.deepEqual([g.grille.membre, g.grille.abonne, g.grille.dev, g.grille.admin, g.coupes], [[], ABO, DEV, DEV, []]); assert.equal(g.groupes.flatMap((x) => x.droits).length, 45);
for (const x of ["admin:bot_30=0", "abonne:comptes=0", "abonne:a_grille=1", "abonne:__proto__=1", "constructor:bot_30=1", "abonne:bot_30=2", "abonne:bot_30=-", "abonne:bot_30:x=1", "bot_30=1", "abonne:bot_30=1,abonne:bot_30=0"]) assert.equal((await G({ changements: x })).s, 400, x);
const h0 = (await histo()).length;
g = (await G({ changements: "abonne:bot_30=0,membre:bot_valeur=1,abonne:bot_valeur=1" })).d; assert.ok(!g.grille.abonne.includes("bot_30")); assert.deepEqual(g.grille.membre, ["bot_valeur"]); assert.equal((await histo()).length, h0 + 2);      // la case déjà cochée ne compte pas
m = await moi(); assert.ok(!("role" in m)); assert.deepEqual(m.droits, ["bot_valeur"]);
for (const x of ["a_grille=1", "comptes=0", "bot_30=2", "toString=1"]) assert.equal((await P1({ changements: x })).s, 400, x);
assert.equal((await P1({ fin: jourA(5) })).s, 409); assert.equal((await P1({ changements: "pep_liste=1,bot_valeur=0" })).s, 200); assert.deepEqual((await moi()).droits, ["pep_liste"]);
assert.equal((await vus("")).comptes[0].perso.split(",").length, 2);
assert.equal((await role({ role: "abonne", fin: jourA(-1) })).s, 400); assert.equal((await role({ role: "abonne", fin: "2027-02-30" })).s, 400); assert.equal((await role({ role: "abonne", fin: jourA(0) })).s, 200);
m = await moi(); assert.deepEqual([m.role, m.fin], ["abonne", jourA(0)]); assert.ok(m.droits.includes("pep_liste") && !m.droits.includes("bot_30") && !m.droits.includes("bot_valeur"));      // le dernier jour compte encore
assert.equal((await P1({ fin: "demain" })).s, 400); assert.equal((await P1({ fin: jourA(30), changements: "pep_liste=-,bot_valeur=-" })).s, 200); assert.equal((await moi()).fin, jourA(30)); assert.equal((await vus("abonne")).comptes[0].perso, null);
g = (await coupe({ groupe: "bot", coupe: "1" })).d; assert.deepEqual(g.coupes, ["bot"]); assert.ok(g.grille.abonne.includes("bot_jour")); assert.ok(!(await moi()).droits.some((x) => x.startsWith("bot_")) && (await moi()).droits.includes("pep_liste"));
for (const o of [{ groupe: "dev", coupe: "1" }, { groupe: "bot", coupe: "oui" }]) assert.equal((await coupe(o)).s, 400);
await coupe({ groupe: "bot", coupe: "0" }); assert.ok((await moi()).droits.includes("bot_jour"));
await P1({ fin: "" }); assert.ok(!("fin" in await moi())); await role({ role: "membre" });
await G({ changements: "abonne:bot_30=1,membre:bot_valeur=0" }); assert.deepEqual((await G()).d.grille.abonne, ABO); assert.ok(!("droits" in await moi()));
const hs = await histo(); assert.deepEqual([...new Set(hs.map((x) => x.quoi))].sort(), ["coupure", "droit", "fin", "grille", "role"]); assert.ok(!JSON.stringify(hs).includes(id));
if (process.env.PERIMER) {                                                         // un abonnement fini : sans droits tout de suite, puis rangé
  await role({ role: "abonne", fin: jourA(3) }); execSync(process.env.PERIMER, { stdio: "ignore" }); m = await moi(); assert.ok(!("role" in m) && !("droits" in m) && !("fin" in m));
  assert.equal((await vus("abonne")).trouves, 0); const l = (await histo())[0]; assert.deepEqual([l.quoi, l.cible, l.apres], ["role", "fin", "membre"]);
}
await role({ role: "dev" });
// bot et pépites : rien sans droit, chacun ses morceaux
const ex = async (j, a = "") => q("GET", `/v1/exclusif${a}`, null, { j });
if (deux[0].s === 201) {
  const jp = (await q("POST", "/v1/connexion", P)).d.jeton, mis = (o, h = { j: jp }) => q("PUT", "/v1/exclusif", o, h), T = { bot_valeur: '{"valeur":1}', bot_30: '{"l":["é"]}', pep_liste: '{"x":1}' };
  assert.equal((await mis(T, {})).s, 401); assert.equal((await mis(T, { j: r.d.jeton })).s, 403); assert.equal((await mis(T, { c })).s, 401);
  for (const o of [{ essais: "{}" }, { comptes: "{}" }, { bot_30: "pas du json" }, { bot_30: "12" }, { bot_30: { a: 1 } }]) assert.equal((await mis(o)).s, 400);
  assert.equal((await mis({ bot_30: `{"a":"${"x".repeat(1_000_001)}"}` })).s, 413);
  assert.equal((await mis(T)).s, 200); assert.equal((await ex()).s, 401);
  await role({ role: "membre" }); assert.deepEqual((await ex(r.d.jeton)).d, { pieces: {} });
  await role({ role: "abonne" }); let z = (await ex(r.d.jeton)).d.pieces; assert.deepEqual(Object.keys(z).sort(), ["bot_30", "bot_valeur", "pep_liste"]); assert.deepEqual(z.bot_30.d, { l: ["é"] });
  const le = z.bot_30.le; await mis({ bot_30: T.bot_30, bot_valeur: '{"valeur":2}' }); z = (await ex(r.d.jeton, `?a=bot_30.${le},pep_liste.${z.pep_liste.le},bot_valeur.${z.bot_valeur.le}`)).d.pieces;
  assert.deepEqual([z.bot_30, "d" in z.pep_liste, z.bot_valeur.d], [{ le }, false, { valeur: 2 }]);                                            // inchangé : pas renvoyé ; changé : renvoyé
  await P1({ changements: "bot_30=0" }); await G({ changements: "abonne:bot_valeur=0" }); assert.deepEqual(Object.keys((await ex(r.d.jeton)).d.pieces), ["pep_liste"]);
  await coupe({ groupe: "pepites", coupe: "1" }); assert.deepEqual((await ex(r.d.jeton)).d.pieces, {}); assert.equal(Object.keys((await ex(jp)).d.pieces).length, 3);
  await coupe({ groupe: "pepites", coupe: "0" }); await G({ changements: "abonne:bot_valeur=1" }); await P1({ changements: "bot_30=-" }); await mis({ pep_liste: "" }); assert.equal(Object.keys((await ex(r.d.jeton)).d.pieces).length, 2);
  await role({ role: "dev" });
}
// suspendre, réactiver, supprimer
await q("POST", "/admin/api/compte", { id, action: "suspendre" }, { c }); assert.equal((await q("GET", "/v1/moi", null, { j: r.d.jeton })).s, 401); assert.equal((await q("POST", "/v1/connexion", N)).s, 403);
await q("POST", "/admin/api/compte", { id, action: "reactiver" }, { c }); const j3 = (await q("POST", "/v1/connexion", N)).d.jeton;
assert.equal((await q("DELETE", "/v1/moi", null, { j: j3 })).s, 200); assert.equal((await q("POST", "/v1/connexion", N)).s, 401);
assert.equal((await q("GET", `/admin/api/comptes?q=${suf}`, null, { c })).d.trouves, 0); assert.ok((await histo()).every((x) => x.pseudo || ["grille", "coupure"].includes(x.quoi)));      // l'historique part avec le compte
// mot de passe admin : l'ancien est exigé, les autres sessions tombent
const patron = deux.findIndex((x) => x.s === 201) ? null : P;
if (patron) {
  const K = cle(), ja = (await q("POST", "/v1/connexion", P)).d;                     // l'admin se sert aussi de son compte dans l'app
  assert.equal(ja.compte.admin, true); assert.equal((await q("GET", "/admin/api/comptes", null, { c: `fz_admin=${ja.jeton}` })).s, 401);      // sans ouvrir la page admin
  r = await q("GET", "/v1/utilisateurs", null, { j: ja.jeton }); assert.equal(r.s, 200); assert.ok(!/"id"|email|hash/.test(JSON.stringify(r.d)) && !r.d.comptes.some((x) => x.role === "admin"));
  assert.deepEqual([ja.compte.role, ja.compte.droits], ["admin", DEV]);
  assert.equal((await q("DELETE", "/v1/moi", null, { j: ja.jeton })).s, 403);
  assert.equal((await q("GET", "/admin/api/enveloppe", null, { c })).d.mdp, null);
  await q("PUT", "/v1/donnees/cles", { action: "creer", mdp: E1, secours: E2 }, { j: ja.jeton }); assert.equal((await q("GET", "/admin/api/enveloppe", null, { c })).d.mdp, E1);
  assert.equal((await q("GET", "/admin/api/enveloppe")).s, 401);
  assert.equal((await q("POST", "/admin/api/mot-de-passe", { ancienne: P.cle, cle: K })).s, 401);
  assert.equal((await q("POST", "/admin/api/mot-de-passe", { ancienne: cle(), cle: K }, { c })).s, 403);
  assert.equal((await q("POST", "/admin/api/mot-de-passe", { ancienne: P.cle, cle: K }, { c, o: "https://ailleurs.example" })).s, 403);
  r = await q("POST", "/admin/api/mot-de-passe", { ancienne: P.cle, cle: K, mdp: E4 }, { c }); assert.equal(r.s, 200);
  assert.equal((await q("GET", "/v1/moi", null, { j: ja.jeton })).s, 401); assert.equal((await q("GET", "/admin/api/enveloppe", null, { c: r.c })).d.mdp, E4);
  assert.equal((await q("GET", "/admin/api/comptes", null, { c })).s, 401); assert.equal((await q("GET", "/admin/api/comptes", null, { c: r.c })).d.moi, "patron");
  assert.equal((await q("POST", "/admin/api/connexion", P)).s, 401); assert.equal((await q("POST", "/admin/api/connexion", { ...P, cle: K })).s, 200);
  await q("POST", "/admin/api/deconnexion", {}, { c: r.c }); assert.equal((await q("GET", "/admin/api/comptes", null, { c: r.c })).s, 401);
}
await q("POST", "/admin/api/deconnexion", {}, { c }); assert.equal((await q("GET", "/admin/api/comptes", null, { c })).s, 401);
assert.equal((await fetch(`${B}/__scheduled?cron=*`)).status, 200);
for (const p of ["/admin", "/confidentialite"]) { const x = await fetch(B + p); assert.equal(x.status, 200); assert.match(x.headers.get("content-security-policy"), /frame-ancestors 'none'/); assert.ok(!(await x.text()).includes("__NONCE__")); }
// rien ne passe en clair (le code lui-même : l'outil local réécrit les adresses de renvoi)
registerHooks({ load: (u, c, next) => u.endsWith(".html") ? { format: "module", source: `export default ${JSON.stringify(readFileSync(new URL(u), "utf8"))}`, shortCircuit: true } : next(u, c) });
const { default: W } = await import("./src/index.js"), clair = async (m, p) => { const r = await W.fetch(new Request(`http://comptes.exemple.org${p}`, { method: m }), { SECRET: "x".repeat(40) }, { waitUntil() {} }); return [r.status, r.headers.get("location")]; };
for (const p of ["/", "/admin", "/confidentialite"]) assert.deepEqual(await clair("GET", p), [301, `https://comptes.exemple.org${p}`]);
for (const [m, p] of [["POST", "/v1/connexion"], ["GET", "/v1/moi"], ["GET", "/admin/api/comptes"], ["PUT", "/v1/donnees"]]) assert.deepEqual(await clair(m, p), [403, null], p);
console.log("Serveur de comptes : tout est bon.");
