/* Tous les droits de Finanza, et ce que chaque rôle ouvre au départ : u = utilisateur, a = abonné, d = développeur. L'admin a tout.
   La base ne garde que ce que l'admin change ensuite, par rôle ou pour une personne.
   app    : tourne sur l'appareil de chacun, avec un code public. Un verrou n'y vaudrait rien : ces droits restent ouverts à tous.
   admin  : la page /admin, réservée à l'admin.
   les autres partent vers l'app avec le compte. `pret` : l'app s'en sert déjà. */
export const GROUPES = [
  { k: "app", nom: "L'app", fixe: "tous", droits: [["comptes", "Comptes, dépenses et budget"], ["paie", "Paie et plan du mois"], ["epargne", "Épargne, objectifs, projection"], ["placements", "Placements et patrimoine"],
    ["impots", "Impôts et expatriation"], ["titres", "Analyse des titres"], ["crypto", "Crypto : portefeuille et marché"], ["simulateur", "Simulateur crypto"], ["veille", "Veille et alertes personnelles"],
    ["liaisons", "Liaisons banques, courtiers, plateformes"], ["ia", "IA locale"], ["perso", "Pages perso, thèmes, langues"], ["export", "Sauvegardes et export"],
    ["synchro", "Retrouver ses données sur un autre appareil"], ["support", "Contacter le support"]] },
  { k: "aide", nom: "Le support", droits: [["prioritaire", "Réponse prioritaire", "ad"]] },
  { k: "bot", nom: "Le bot crypto", coupe: true, droits: [["bot_valeur", "Valeur et courbe", "ad", true], ["bot_bilan", "Bilan des prévisions", "ad", true], ["bot_passe", "Ordres de plus de 7 jours", "ad", true], ["bot_jour", "Positions et ordres du jour", "ad", true],
    ["bot_btc_eth", "Prévisions bitcoin et ether", "ad", true], ["bot_30", "Prévisions des 30 cryptos", "ad", true], ["bot_eviter", "Cryptos à éviter", "ad", true], ["bot_alerte", "Alerte à chaque ordre", "ad", true],
    ["bot_alerte_moi", "Alerte si une de ses cryptos est à éviter", "ad", true], ["bot_export", "Télécharger l'historique", "ad", true]] },
  { k: "pepites", nom: "Les pépites", coupe: true, droits: [["pep_bilan", "Bilan face à un ETF Monde", "ad", true], ["pep_passees", "Idées de plus d'un mois", "ad", true], ["pep_liste", "Liste de la semaine", "ad", true],
    ["pep_raisons", "Raisons de chaque choix", "ad", true], ["pep_alerte", "Alerte à chaque nouvelle liste", "ad", true]] },
  { k: "dev", nom: "Le développement", droits: [["essais", "Versions d'essai", "d", true], ["factices", "Bot et pépites avec de fausses données", "d"]] },
  { k: "admin", nom: "L'administration", fixe: "admin", droits: [["a_liste", "Voir la liste des comptes"], ["a_role", "Changer un rôle"], ["a_suspendre", "Suspendre ou réactiver un compte"], ["a_supprimer", "Supprimer un compte"],
    ["a_code", "Donner un code de nouveau mot de passe"], ["a_grille", "Modifier la grille des droits"], ["a_personne", "Donner un droit à une seule personne"], ["a_fin", "Fixer la fin d'un abonnement"],
    ["a_historique", "Voir l'historique des droits"], ["a_publier", "Publier une version"], ["a_regler", "Régler le bot et les pépites"], ["a_couper", "Couper le bot ou les pépites pour tous"]] },
];
export const ROLES = new Map([["membre", "u"], ["abonne", "a"], ["dev", "d"], ["admin", "*"]]);
/* Les droits qui se cochent : clé → { groupe, départ } */
export const DROITS = new Map(GROUPES.filter((g) => !g.fixe).flatMap((g) => g.droits.map(([k, , par]) => [k, { groupe: g.k, par }])));
export const COUPABLES = new Set(GROUPES.filter((g) => g.coupe).map((g) => g.k));
/* Ce que ce serveur livre lui-même, un morceau par droit */
export const LIVRES = [...DROITS].filter(([, d]) => COUPABLES.has(d.groupe)).map(([k]) => k);
export const depart = (role, droit) => DROITS.get(droit).par.includes(ROLES.get(role));

/* Ce qu'une personne a vraiment. Un réglage pour elle passe avant celui de son rôle ; une coupure passe avant tout, sauf pour l'admin. */
export function ouverts(role, grille, perso, coupes) {
  if (role === "admin") return [...DROITS.keys()];
  return [...DROITS].filter(([k, d]) => !coupes.has(d.groupe) && (perso.get(k) ?? grille.get(`${role}:${k}`) ?? depart(role, k))).map(([k]) => k);
}
