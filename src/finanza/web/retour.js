"use strict";
/* Page de retour d'une banque ou de Finary : dans la fenêtre de l'app Windows, on revient tout de suite à Finanza. */
if (window.__TAURI_INTERNALS__ || window.__TAURI__) location.replace(document.querySelector("a").href);
