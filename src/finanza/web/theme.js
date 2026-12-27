"use strict";
/* Le thème choisi, posé avant le premier affichage : la page ne change pas de couleur en s'ouvrant. */
(() => {
  let t = "dark";
  try { t = localStorage.getItem("finanzaTheme") || t; } catch { /* rien */ }
  document.documentElement.dataset.theme = ["dark", "oled", "light", "glass", "topazzel"].includes(t) ? t : "dark";
})();
