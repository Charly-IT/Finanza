/* Finanza : thème Topazzël. Le verre dévie vraiment ce qui passe derrière lui : une carte de réfraction par panneau, calculée à sa taille.
   Seuls Edge, Chrome et l'app Windows savent appliquer cette déformation derrière un élément ; ailleurs (iPhone, Firefox), style.css garde un verre clair aux arêtes brillantes. Préfixe lq. */
const LQ = { on: false, maps: new Map(), seen: new Map(), svg: null, mo: null, ro: null, t: 0, n: 0 };
const LQ_CAN = /Chrome\/\d/.test(navigator.userAgent);
const LQ_BARS = ".side, .tabbar, .tb-acc, .sheet, .toast, #app > .seg, .gd-back > *";      // posés au-dessus de la page : bord épais, couleurs séparées
const LQ_CARDS = "#app .card, #app .j-card, #app .tool, #app .lt";

/* Profil d'une goutte : plat au centre, de plus en plus courbé vers le bord. Rouge = décalage horizontal, vert = vertical, 128 = aucun. */
function lqMap(w, h, r, edge) {
  const q = Math.min(1, 420 / Math.max(w, h)), W = Math.max(8, Math.round(w * q)), H = Math.max(8, Math.round(h * q));
  const cv = document.createElement("canvas"); cv.width = W; cv.height = H;
  const cx = cv.getContext("2d"), im = cx.createImageData(W, H), d = im.data, bx = w / 2 - r, by = h / 2 - r;
  for (let y = 0, i = 0; y < H; y++) for (let x = 0; x < W; x++, i += 4) {
    const px = (x + .5) / q - w / 2, py = (y + .5) / q - h / 2, ax = Math.abs(px) - bx, ay = Math.abs(py) - by;
    const ox = Math.max(ax, 0), oy = Math.max(ay, 0), len = Math.hypot(ox, oy), depth = r - len - Math.min(Math.max(ax, ay), 0);
    let nx = 0, ny = 0;
    if (len) { nx = ox / len; ny = oy / len; } else if (ax > ay) nx = 1; else ny = 1;
    const t = Math.min(1, Math.max(0, 1 - depth / edge)), m = 1 - Math.sqrt(1 - t * t);
    d[i] = 128 - 127 * m * nx * Math.sign(px); d[i + 1] = 128 - 127 * m * ny * Math.sign(py); d[i + 2] = 128; d[i + 3] = 255;
  }
  cx.putImageData(im, 0, 0);
  return cv.toDataURL();
}

async function lqFilter(key, w, h, r, bar) {
  const edge = Math.min(bar ? 30 : 34, w / 2, h / 2), k = bar ? 90 : 96, url = lqMap(w, h, r, edge), id = `lq${++LQ.n}`;
  const im = new Image(); im.src = url;
  await im.decode();                                                       // image pas encore lue : tout le panneau serait décalé un instant
  const move = (scale, out) => `<feDisplacementMap in="SourceGraphic" in2="m" scale="${scale}" xChannelSelector="R" yChannelSelector="G" result="${out}"/>`;
  const only = (from, ch, out) => `<feColorMatrix in="${from}" values="${[0, 1, 2].map((i) => [0, 1, 2].map((j) => +(i === j && i === ch)).join(" ") + " 0 0").join(" ")} 0 0 0 1 0" result="${out}"/>`;
  const box = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  box.innerHTML = `<filter id="${id}" x="0" y="0" width="${w}" height="${h}" filterUnits="userSpaceOnUse" primitiveUnits="userSpaceOnUse" color-interpolation-filters="sRGB">
    <feImage href="${url}" x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" result="m"/>${bar
      ? move(k * 1.12, "a") + only("a", 0, "r") + move(k, "b") + only("b", 1, "g") + move(k * .88, "c") + only("c", 2, "v") + `<feBlend in="r" in2="g" mode="screen" result="rg"/><feBlend in="rg" in2="v" mode="screen"/>`
      : move(k, "a")}</filter>`;
  LQ.svg.appendChild(box.firstChild);
  return id;
}

function lqFit(el) {
  const w = el.offsetWidth, h = el.offsetHeight;
  if (!LQ.on || !el.isConnected || w < 24 || h < 24) return;
  const max = document.documentElement.scrollHeight > innerHeight + 40 ? 2.4e5 : 3e6;      // page qui défile : une très grande carte réfractée ferait sauter des images
  if ((w * h > max && !el.matches(LQ_BARS)) || el.closest(".fz-scroll") || el.parentElement.closest(LQ_CARDS)) { el.style.removeProperty("--lq"); LQ.seen.set(el, ""); return; }
  const bar = el.matches(LQ_BARS), r = Math.min(parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0, w / 2, h / 2), key = `${w}x${h}x${Math.round(r)}${bar ? "b" : ""}`;
  if (LQ.seen.get(el) === key) return;
  LQ.seen.set(el, key);
  if (!LQ.maps.has(key)) LQ.maps.set(key, lqFilter(key, w, h, r, bar));
  LQ.maps.get(key).then((id) => { if (LQ.on && LQ.seen.get(el) === key) el.style.setProperty("--lq", `url(#${id})`); }, () => LQ.maps.delete(key));
}

function lqScan() {
  LQ.t = 0;
  if (!LQ.on) return;
  for (const el of LQ.seen.keys()) if (!el.isConnected) { LQ.ro.unobserve(el); LQ.seen.delete(el); }
  document.querySelectorAll(`${LQ_BARS}, ${LQ_CARDS}`).forEach((el) => { if (!LQ.seen.has(el)) { LQ.seen.set(el, null); LQ.ro.observe(el); } });
  if (LQ.maps.size > 80) {                                                 // tailles qui ne servent plus
    const used = new Set(LQ.seen.values());
    for (const [key, p] of LQ.maps) if (!used.has(key)) { LQ.maps.delete(key); p.then((id) => { const f = document.getElementById(id); if (f) f.remove(); }, () => {}); }
  }
}
const lqSoon = () => { if (!LQ.t) LQ.t = setTimeout(lqScan, 60); };

/* Allumé avec le thème, éteint avec lui : les autres thèmes ne paient rien */
function lqSet(on) {
  on = on && LQ_CAN && !matchMedia("(prefers-reduced-transparency: reduce)").matches;
  if (on === LQ.on) return;
  LQ.on = on;
  if (!on) {
    LQ.page.disconnect(); LQ.mo.disconnect(); LQ.ro.disconnect(); LQ.svg.remove();
    LQ.seen.forEach((_, el) => el.style.removeProperty("--lq"));
    LQ.seen.clear(); LQ.maps.clear();
    return;
  }
  LQ.svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  LQ.svg.setAttribute("class", "lq-svg"); LQ.svg.setAttribute("aria-hidden", "true");
  document.body.appendChild(LQ.svg);
  const late = new Map();
  LQ.ro = new ResizeObserver((es) => es.forEach(({ target }) => { clearTimeout(late.get(target)); late.set(target, setTimeout(() => { late.delete(target); lqFit(target); }, LQ.seen.get(target) ? 120 : 0)); }));
  LQ.page = new ResizeObserver(() => { clearTimeout(LQ.pt); LQ.pt = setTimeout(() => LQ.seen.forEach((_, el) => lqFit(el)), 150); });
  LQ.page.observe(document.getElementById("app"));
  LQ.mo = new MutationObserver(lqSoon);
  LQ.mo.observe(document.body, { childList: true, subtree: true });
  lqScan();
}
