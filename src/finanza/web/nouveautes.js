/* Finanza : la fenêtre des nouveautés. Elle s'ouvre une seule fois après une mise à jour, puis à la demande (Réglages › Mises à jour).
   Une entrée par version qui apporte quelque chose, la plus récente d'abord. Une version de corrections n'en a pas : rien ne s'ouvre.
   Une entrée : v, deux dessins (NV_ART) avec leur légende, un bouton facultatif, et des parties de trois points, tous vrais et courts. */
const NV = [
  { v: "2.12.0", art: [["reg", "Fond d'écran"], ["vif", "Couleurs assorties"]], go: ["#/reglages", "Choisir un fond"], parts: [
    { cat: "Apparence", t: "24 fonds d'écran",
      p: "Pour le thème Verre, dans Réglages, Fond d'écran.",
      l: [["image", "Une galerie prête", "Paysages, villes, matières et graphiques, ou ta propre photo."],
        ["palette", "Couleurs assorties", "Les boutons et les courbes prennent la couleur du fond choisi."],
        ["eye", "Toujours lisible", "Les cartes s'assombrissent sous une image."]] },
  ] },
  { v: "2.11.0", art: [["vif", "Classement des sociétés"], ["mois", "Idées suivies en direct"]], go: ["#/analyse/idees", "Voir les idées"], parts: [
    { cat: "Bourse", t: "Une nouvelle recherche d'idées",
      p: "Finanza lit maintenant les comptes des sociétés, plus seulement leurs cours.",
      l: [["trend", "Vingt sociétés classées", "Rentables, riches en cash et portées par la bourse. Trois au plus par secteur."],
        ["bars", "Résultats suivis", "Chaque idée est comparée à un ETF Monde dès le jour où elle paraît."],
        ["target", "ETF comparés entre eux", "L'ETF Monde sert de repère, et les ETF thématiques sont jugés plus durement."]] },
  ] },
  { v: "2.10.0", art: [["vif", "Terminal"], ["reg", "Carnet d'ordres"]], go: ["#/crypto/simulateur", "Ouvrir le Terminal"], parts: [
    { cat: "Crypto", t: "Un écran de trading, en argent fictif",
      p: "Le Terminal remplace le Simulateur, dans Crypto.",
      l: [["trend", "Graphique et carnet d'ordres", "Les vrais cours de MEXC, suivis toutes les deux secondes."],
        ["list", "Tes ordres d'essai", "Achat ou vente, levier, stop et objectif, frais compris."],
        ["shield", "Aucun argent réel", "Rien n'est envoyé à une plateforme, et aucun compte n'est demandé."]] },
  ] },
  { v: "2.9.0", art: [["mois", "Menu rangé par sujet"], ["reg", "Noms plus clairs"]], parts: [
    { cat: "Pages", t: "Un menu rangé par sujet",
      p: "Le même rangement sur PC et sur téléphone.",
      l: [["wallet", "Au quotidien", "Dépenses, opérations, plan du mois, paie et impôts."],
        ["target", "Épargne et projets", "Épargne, objectifs et expatriation."],
        ["trend", "Bourse et crypto", "Placements, actions et ETF, crypto et actualités."]] },
    { cat: "Pages", t: "Trois pages changent de nom",
      p: "Leur contenu reste le même, et la recherche trouve encore les anciens noms.",
      l: [["list", "Opérations", "Remplace Budget : relevés, catégories et règles."],
        ["bars", "Actions et ETF", "Remplace Analyse : avis, idées, secteurs et marchés."],
        ["news", "Actualités", "Remplace Veille : les titres sur tes sociétés."]] },
  ] },
  { v: "2.7.0", art: [["reg", "Barre de recherche"], ["vif", "Analyse des cryptos"]], go: ["#/crypto/analyse", "Voir l'analyse"], parts: [
    { cat: "Pages", t: "Une barre de recherche partout",
      p: "En haut du menu sur PC, la loupe sur téléphone. Rien de ce que tu tapes ne sort de ton PC.",
      l: [["grid", "Pages et réglages", "Le nom d'une page ou d'un réglage suffit pour l'ouvrir."],
        ["receipt", "Comptes et opérations", "Un commerce, un virement ou un compte, dans tous les mois."],
        ["trend", "Titres et cryptos", "Leur fiche s'ouvre directement."]] },
    { cat: "Crypto", t: "Le risque de chaque crypto",
      p: "Les plus grandes cryptos, rangées par risque, sans IA à installer.",
      l: [["shield", "Trois niveaux de risque", "Vérifiés sur le passé, cryptos disparues comprises."],
        ["coins", "Face au bitcoin", "Celles qui ont fait mieux que lui sur trois mois."],
        ["list", "Sur chaque fiche", "Le risque et la pire baisse sur un an s'ajoutent aux repères."]] },
  ] },
  { v: "2.6.0", art: [["vif", "Secteurs en tête"], ["mois", "ETF"]], go: ["#/analyse/secteurs", "Voir les secteurs"], parts: [
    { cat: "Analyse", t: "Les secteurs en tête, sans IA à installer",
      p: "Finanza classe chaque jour 46 secteurs, d'après les cours de 1 500 sociétés.",
      l: [["trend", "Leurs grandes sociétés", "Avec l'avis de Finanza sur chacune, et l'ETF le plus proche."],
        ["target", "Pour le long terme", "Les grandes sociétés très rentables, réunies à part."],
        ["bars", "Le résultat de l'essai", "Ce que la méthode a donné depuis 1990, face au marché entier."]] },
    { cat: "Analyse", t: "Une sélection d'ETF comparés",
      p: "Du monde entier à un seul secteur, du mieux noté au moins bien noté.",
      l: [["list", "Frais et résultats", "Lus chaque jour, avec le gain par an sur 5 ans."],
        ["globe", "Selon ton pays", "Des ETF européens ou américains, et la mention PEA."],
        ["coins", "Page du bot crypto", "Refaite pour les comptes abonnés : chiffres clés, anneau et prévisions en barres."]] },
  ] },
  { v: "2.5.1", art: [["vif", "Bot crypto"], ["mois", "Pépites"]], go: ["#/reglages/moncompte", "Ouvrir mon compte"], parts: [
    { cat: "Crypto", t: "Un bot crypto en argent fictif",
      p: "Pour les comptes abonnés et développeurs. Aucun ordre réel n'est envoyé.",
      l: [["coins", "Son portefeuille", "Positions, ordres et valeur, à côté du bitcoin gardé."],
        ["trend", "Ses prévisions", "Une trentaine de cryptos à 1, 7 et 30 jours, avec le bilan de celles qui se vérifient."],
        ["alert", "Cryptos à éviter", "Celles qui viennent de bondir avec un volume anormal."]] },
    { cat: "Analyse", t: "Les pépites de la semaine",
      p: "Pour les mêmes comptes : des petites et moyennes sociétés américaines à étudier.",
      l: [["list", "Trois horizons", "3 mois, 1 an et 3 ans, avec les raisons de chaque choix."],
        ["bars", "Résultats suivis", "Chaque idée est comparée à un ETF Monde. Sur 2011-2026, la méthode n'a pas fait mieux que lui."],
        ["bell", "Alertes", "Un ordre du bot, une de tes cryptos à éviter ou une nouvelle liste."]] },
  ] },
  { v: "2.4.0", art: [["theme", "Thème Topazzël"], ["modele", "Cartes en verre"]], go: ["#/reglages", "Choisir un thème"], parts: [
    { cat: "Apparence", t: "Topazzël en verre liquide",
      p: "Des panneaux de verre fumé, posés sur un dégradé du rouge sombre au blanc cassé.",
      l: [["palette", "Réfraction", "Les bords du verre dévient ce qui passe derrière, sur PC avec Edge, Chrome ou l'app."],
        ["sun", "Lumière", "Elle suit les arêtes des cartes, du menu et des boutons."],
        ["device", "Sur iPhone", "Le verre est translucide, avec les mêmes arêtes brillantes."]] },
  ] },
  { v: "2.3.0", art: [["modele", "Modèles de pages"], ["theme", "Thème Topazzël"]], go: ["#/reglages/liaisons", "Relier un compte"], parts: [
    { cat: "Comptes", t: "Plus de banques et de courtiers à relier",
      p: "Tout ce qui se relie est réuni sur une page, avec une recherche par nom et par pays.",
      l: [["bank", "Banques", "Douze pays de plus en Europe, et des banques britanniques, australiennes et néo-zélandaises."],
        ["trend", "Courtiers et cryptos", "Trading 212, eToro et sept plateformes crypto de plus, en lecture seule."],
        ["check", "Guides pas à pas", "Enable Banking et Interactive Brokers, du premier clic à la liaison."]] },
    { cat: "Pages", t: "Des modèles pour les pages vides",
      p: "Une page vide te propose huit modèles, celui qui correspond à son nom en premier.",
      l: [["grid", "Un modèle", "Les cartes se posent d'un coup, déjà bien rangées."],
        ["plus", "Tes propres cartes", "Ajoutes-en plusieurs à la suite, sans refermer la fenêtre."],
        ["trash", "Retirer une carte", "La croix fonctionne de nouveau, sur chaque carte."]] },
    { cat: "Apparence et veille", t: "Un nouveau thème, et la veille sans attente",
      p: "Topazzël : un dégradé du rouge à l'orange, avec des cartes claires.",
      l: [["palette", "Thème Topazzël", "Dans Réglages, à côté des quatre autres."],
        ["news", "Veille immédiate", "Les derniers titres s'affichent dès l'ouverture."],
        ["sync", "Nouveautés à côté", "Les nouveaux titres prennent leur place quand ils arrivent."]] },
    { cat: "Alertes et budget", t: "La cloche ne montre que tes alertes",
      p: "Ce qui te prévient se choisit toujours dans Réglages, Alertes.",
      l: [["bell", "Page Alertes", "Les alertes non lues sont en tête, avec un point."],
        ["sun", "Budget plaisir", "Une barre montre ce qui est dépensé, et le dépassement en rouge."],
        ["grid", "Liste de suivi", "Sur un grand écran, les avis restent dans leur case."]] },
  ] },
  { v: "2.2.0", art: [["role", "Rôle accordé"], ["maj", "Versions d'essai"]], go: ["#/reglages/moncompte", "Ouvrir mon compte"], parts: [
    { cat: "Compte", t: "Un rôle pour ton compte",
      p: "L'admin de Finanza peut t'accorder un rôle : abonné ou développeur.",
      l: [["user", "Dans Mon compte", "Le rôle s'affiche à côté de ton pseudo dès qu'il est accordé."],
        ["download", "Versions d'essai", "Les développeurs les reçoivent avant tout le monde."],
        ["lock", "Vie privée", "Tes données sont chiffrées sur ton appareil : l'admin ne peut pas les lire."]] },
  ] },
  { v: "2.1.3", art: [["code", "Nouvel appareil signalé"], ["reg", "Journal des connexions"]], go: ["#/reglages/securite", "Ouvrir la sécurité"], parts: [
    { up: true, cat: "Sécurité", t: "Ton code et tes appareils, mieux gardés",
      p: "Finanza te dit qui se connecte et refuse les demandes douteuses.",
      l: [["device", "Nouvel appareil", "Une alerte part dès qu'un appareil inconnu ouvre Finanza."],
        ["lock", "Changer de code", "Tes autres appareils sont déconnectés : le nouveau code leur est demandé."],
        ["shield", "Sauvegarde abîmée", "Elle est refusée, et tes données restent en place."]] },
  ] },
  { v: "2.1.0", art: [["cats", "84 catégories"], ["doss", "Fiches de paye"]], go: ["#/budget/analyse", "Voir l'analyse du mois"], parts: [
    { cat: "Budget", t: "Des catégories précises, trouvées toutes seules",
      p: "Finanza lit le libellé de chaque opération et reconnaît le commerce, le virement ou l'abonnement. Tes catégories, tes budgets et tes choix ne changent pas.",
      l: [["list", "84 catégories", "Une catégorie détaillée s'ajoute quand une opération en a besoin."],
        ["sync", "Virements entre tes comptes", "Reconnus, ils ne comptent plus en revenus ni en dépenses."],
        ["check", "Un choix, tout le commerce", "Change une catégorie : Finanza propose de classer pareil les autres opérations."]] },
    { cat: "Budget", t: "L'analyse du mois",
      p: "Le rythme de tes dépenses, jour après jour, face à d'habitude.",
      l: [["trend", "Fin de mois estimée", "Calculée avec tes mois précédents et tes dépenses planifiées."],
        ["bars", "Ce qui monte, ce qui baisse", "Catégorie par catégorie."],
        ["receipt", "Plus grosses dépenses", "Et les commerces où tu vas le plus souvent."]] },
    { cat: "Paie", t: "Un dossier pour tes fiches de paye",
      p: "Dépose le PDF dans Documents › Finanza › Fiches de paye : la fiche s'ajoute toute seule.",
      l: [["folder", "À portée de main", "La page Paie montre le dossier et l'ouvre d'un clic."],
        ["alert", "À vérifier", "Un fichier illisible est signalé, avec la raison."],
        ["shield", "Tes fichiers restent intacts", "Finanza les lit sans les déplacer ni les modifier."]] },
    { up: true, cat: "Partout", t: "Des pages plus calmes, des liaisons plus sûres",
      p: "Une page ouverte se met à jour sans clignoter et garde sa place.",
      l: [["chip", "IA locale au choix", "Des modèles gratuits plus forts, si ton PC a assez de mémoire."],
        ["bank", "Finary et banque", "Leur page s'ouvre dans ton navigateur, puis te ramène dans Finanza."],
        ["globe", "Taux de la BCE", "Lu sur un second chemin quand le premier ne répond pas."]] },
  ] },
  { v: "2.0.0", art: [["mois", "Plan du mois"], ["vif", "Cours en direct"]], go: ["#/plan", "Voir le plan du mois"], parts: [
    { cat: "Plan du mois", t: "Ta paye, répartie dès qu'elle arrive",
      p: "Finanza repère ta paye, garde ce qu'il faut pour tes charges et tes dépenses prévues, puis te dit ce que tu peux épargner et placer.",
      l: [["cal", "Dépenses planifiées", "Assurance, vacances, cadeaux : chaque paye met sa part de côté."],
        ["sync", "Abonnements repérés", "Une alerte te prévient quand un prix augmente."],
        ["list", "Bilan de la semaine", "Le dimanche soir : ce que tu as dépensé et ce qu'il reste."]] },
    { cat: "Placements", t: "Les cours en direct",
      p: "Actions, fonds, indices et cryptos évoluent sous tes yeux, sans clé ni abonnement.",
      l: [["trend", "La séance du jour", "Chaque fiche a sa courbe d'un jour et de cinq jours."],
        ["bell", "Seuil de sortie", "Calculé pour chaque action que tu détiens, avec une alerte s'il est atteint."],
        ["news", "Actualités et dividendes", "Les nouvelles de la société et la date de détachement, sur sa fiche."]] },
    { cat: "Analyse", t: "Des idées et un plan d'achat à toi",
      p: "Chaque jour, Finanza passe en revue les grandes sociétés américaines et européennes et te montre les mieux notées.",
      l: [["wallet", "Plan d'achat", "Ton budget du mois, réparti entre tes fonds et tes actions, frais compris."],
        ["coins", "Crypto", "Prix moyen de chaque portefeuille, marché, et un simulateur en argent fictif."],
        ["bank", "Finary et Interactive Brokers", "Reliés en lecture seule, ces comptes se tiennent à jour tout seuls."]] },
    { cat: "Compte", t: "Tes données te suivent d'un appareil à l'autre",
      p: "Avec un compte Finanza, facultatif, tu retrouves tout en te connectant, sans rien relier de nouveau.",
      l: [["shield", "Chiffrées sur ton ordinateur", "Le serveur garde un paquet fermé qu'il ne peut pas lire."],
        ["device", "Plusieurs appareils", "Ce que tu changes sur l'un arrive sur l'autre."],
        ["lock", "Code de secours", "Il rouvre ton compte si tu oublies ton mot de passe."]] },
    { cat: "Projection", t: "Une projection qui suit ton plan",
      p: "Chaque compte avance à son rythme, avec tes versements, l'inflation et les impôts de ton pays.",
      l: [["target", "Dates clés", "Le mois où tu atteins ton coussin, un palier ou un objectif."],
        ["globe", "Expatriation", "Le reste à vivre comparé entre plusieurs villes, loyer et impôts compris."],
        ["receipt", "Impôts", "Tes ventes et tes dividendes, rangés par case de la déclaration."]] },
    { up: true, cat: "Partout", t: "Plus complet, et toujours à ta main",
      p: "De nouvelles cartes pour l'Accueil, l'Épargne, les Placements et les Dépenses, à poser où tu veux.",
      l: [["image", "Photo de fond", "Le thème Verre accepte la photo de ton choix."],
        ["book", "Fiches de paye", "L'original reste sur ton PC et se rouvre d'un clic."],
        ["check", "À faire", "Ta liste et tes charges fixes, sur la page de ton choix."]] },
  ] },
  { v: "1.16.0", art: [["reg", "Réglages sur une page"], ["rel", "Relevés de banque"]], go: ["#/reglages", "Ouvrir les réglages"], parts: [
    { cat: "Réglages", t: "Tous les réglages sur une seule page",
      p: "Ce qui change souvent se règle sur place. Le reste affiche sa valeur du moment et s'ouvre d'un clic.",
      l: [["check", "Enregistré tout de suite", "Un interrupteur, une liste : plus de bouton à chercher."],
        ["bank", "Un écran par sujet", "La banque, les imports automatiques et les alertes ont chacun le leur."],
        ["device", "Plus court sur téléphone", "Moitié moins à faire défiler."]] },
    { cat: "Budget", t: "Le relevé de ta banque en CSV, Excel, OFX ou QIF",
      p: "Télécharge tes opérations depuis l'espace client de ta banque : Finanza reconnaît les colonnes, dans sept langues.",
      l: [["list", "Colonnes au choix", "Format inconnu ? Montre la date, le libellé et le montant : Finanza s'en souvient."],
        ["sync", "Import annulable", "Un mauvais fichier ? « Derniers imports » retire ses opérations."],
        ["shield", "Toujours sans doublon", "Même si tu changes de format de fichier d'un mois à l'autre."]] },
    { up: true, cat: "Placements", t: "Le fichier de ton courtier, en CSV ou en Excel",
      p: "Les colonnes sont reconnues dans les sept langues de Finanza.",
      l: [["trend", "Relevé Interactive Brokers", "Le relevé d'activité complet est lu tel quel."],
        ["bars", "Classeurs Excel", "Les fichiers .xlsx et .xls s'importent directement."],
        ["coins", "Prix de revient", "Repris du fichier, ou calculé depuis le montant investi."]] },
  ] },
  { v: "1.15.0", art: [["maj", "Mise à jour en arrière-plan"], ["code", "Code oublié"]], go: ["#/reglages/maj", "Régler les mises à jour"], parts: [
    { cat: "Mises à jour", t: "Finanza se met à jour sans te déranger",
      p: "Les nouvelles versions s'installent en arrière-plan, quand tu n'utilises pas Finanza. Cette fenêtre te montre ensuite ce qui a changé.",
      l: [["sync", "Rien ne se ferme", "Ta fenêtre reste ouverte et la page se recharge toute seule."],
        ["shield", "Retour automatique", "Si une version ne démarre pas, la précédente reprend sa place."],
        ["gear", "À ton rythme", "Tu peux aussi installer les mises à jour toi-même."]] },
    { cat: "Sécurité", t: "Code oublié ? Windows Hello prend le relais",
      p: "Sur l'écran de verrouillage de ton PC, touche « Code oublié ? » : Windows vérifie que c'est toi, puis tu choisis un nouveau code.",
      l: [["scan", "Visage, empreinte ou PIN", "Ce que tu utilises déjà pour ouvrir Windows."],
        ["wallet", "Rien n'est effacé", "Tes comptes, ton budget et tes réglages restent en place."],
        ["device", "Appareils protégés", "Tes autres appareils devront se reconnecter."]] },
    { up: true, cat: "Banque", t: "Ta banque, sans doublon",
      p: "Une opération saisie à la main ou importée d'un relevé n'est plus comptée une seconde fois quand ta banque l'envoie.",
      l: [["list", "Même compte ?", "Finanza te demande si un compte relié est l'un de ceux que tu suis déjà."],
        ["cal", "Accord à renouveler", "Finanza te prévient dix jours avant la fin de l'accès à ta banque."],
        ["coins", "Autres devises", "Un compte en devise étrangère est converti au cours du jour."]] },
    { up: true, cat: "Partout", t: "Des pages toujours à jour",
      p: "Une page laissée ouverte suit tes données toute seule, même quand le changement vient de ton téléphone.",
      l: [["trend", "Sans attente", "Un site de cours en panne ne ralentit plus Finanza."],
        ["expand", "Ouverture plus rapide", "La fenêtre s'affiche sans attendre la fin du chargement."],
        ["globe", "Six langues complètes", "Anglais, espagnol, allemand, italien, portugais et néerlandais."]] },
  ] },
];

/* Les dessins, aux couleurs du thème (220 × 128) */
const NV_ART = {
  modele: `<rect class="nv-c0" x="30" y="8" width="138" height="88" rx="11"/><rect class="nv-c1" x="44" y="20" width="138" height="92" rx="11"/><rect class="nv-f" x="56" y="32" width="70" height="30" rx="5"/><rect class="nv-t2" x="132" y="32" width="38" height="30" rx="5"/><rect class="nv-t2" x="56" y="68" width="38" height="32" rx="5"/><rect class="nv-t2" x="100" y="68" width="70" height="32" rx="5"/>
    <circle class="nv-bd" cx="182" cy="106" r="19"/><path class="nv-ok" d="M182 99v14m-7-7h14"/>`,
  theme: `<rect class="nv-c0" x="30" y="8" width="138" height="88" rx="11"/><rect class="nv-c1" x="44" y="20" width="138" height="92" rx="11"/><rect class="nv-t1" x="56" y="34" width="46" height="5" rx="2.5"/><circle class="nv-t2" cx="66" cy="66" r="10"/><circle class="nv-t2" cx="93" cy="66" r="10"/><circle class="nv-t2" cx="120" cy="66" r="10"/><circle class="nv-f" cx="147" cy="66" r="10"/><circle class="nv-li" pathLength="1" cx="147" cy="66" r="14.5"/><rect class="nv-t2" x="56" y="92" width="72" height="5" rx="2.5"/>
    <circle class="nv-bd" cx="182" cy="106" r="19"/><path class="nv-ok" d="m177.5 106.3 3.2 3.2 6-6.3"/>`,
  role: `<rect class="nv-c0" x="30" y="8" width="138" height="88" rx="11"/><rect class="nv-c1" x="44" y="20" width="138" height="92" rx="11"/>
    <circle class="nv-t2" cx="73" cy="51" r="16"/><g class="nv-ic nv-b" transform="translate(63.4 40.6) scale(.8)"><path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm-8 8a8 8 0 0 1 16 0"/></g>
    <rect class="nv-t1" x="99" y="38" width="42" height="5" rx="2.5"/><rect class="nv-f" x="99" y="52" width="58" height="14" rx="7"/><rect class="nv-t2" x="57" y="82" width="88" height="5" rx="2.5"/><rect class="nv-t2" x="57" y="95" width="60" height="5" rx="2.5"/>
    <circle class="nv-bd" cx="182" cy="106" r="19"/><path class="nv-ok" d="m177.5 106.3 3.2 3.2 6-6.3"/>`,
  cats: `<rect class="nv-c0" x="30" y="8" width="138" height="88" rx="11"/><rect class="nv-c1" x="44" y="20" width="138" height="92" rx="11"/><g class="nv-ic nv-b" transform="translate(54 29.5) scale(.72)"><path d="M5 9h11v5.5a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4ZM16 10.5h1.5a2.3 2.3 0 0 1 0 4.6H16M8.5 3.5v2M12.5 3.5v2"/></g><rect class="nv-t1" x="79" y="36" width="38" height="5" rx="2.5"/><rect class="nv-f" x="138" y="33" width="32" height="11" rx="5.5"/><g class="nv-ic nv-b" transform="translate(54 54.5) scale(.72)"><path d="M3 4.5h2.2l2.3 10.2h9.8l2-7.2H6"/><path d="M8.8 19h.01M16 19h.01"/></g><rect class="nv-t1" x="79" y="61" width="46" height="5" rx="2.5"/><rect class="nv-t2" x="146" y="58" width="24" height="11" rx="5.5"/><g class="nv-ic nv-b" transform="translate(54 79.5) scale(.72)"><path d="M4 16.5v-4l2-5.5h12l2 5.5v4ZM4.5 12h15M7 16.5V19M17 16.5V19"/></g><rect class="nv-t1" x="79" y="86" width="32" height="5" rx="2.5"/><rect class="nv-t2" x="134" y="83" width="26" height="11" rx="5.5"/><circle class="nv-bd" cx="182" cy="106" r="19"/><g class="nv-ok" transform="translate(170.6 94.4) scale(.95)"><path d="M3.5 11.7V5.5a2 2 0 0 1 2-2h6.2a2 2 0 0 1 1.4.6l6.8 6.8a2 2 0 0 1 0 2.8l-6.2 6.2a2 2 0 0 1-2.8 0L4.1 13.1a2 2 0 0 1-.6-1.4Z"/><path d="M8.2 8.2h.01"/></g>`,
  doss: `<path class="nv-c0" d="M44 46a9 9 0 0 1 9-9h30a7 7 0 0 1 5 2l8 8h62a9 9 0 0 1 9 9v46H44Z"/><rect class="nv-c1" x="70" y="9" width="72" height="84" rx="9"/><rect class="nv-f" x="81" y="20" width="13" height="13" rx="4"/><rect class="nv-t2" x="100" y="24" width="30" height="5" rx="2.5"/><rect class="nv-t1" x="81" y="42" width="49" height="5" rx="2.5"/><path class="nv-c1" d="M35.3 66.2A9 9 0 0 1 44.2 56h122.6a9 9 0 0 1 8.9 10.2l-5.3 38a9 9 0 0 1-8.9 7.800H49.500a9 9 0 0 1-8.9-7.800Z"/><circle class="nv-bd" cx="182" cy="106" r="19"/><path class="nv-ok" d="m177.5 106.3 3.2 3.2 6-6.3"/>`,
  mois: `<rect class="nv-c0" x="30" y="8" width="138" height="88" rx="11"/><rect class="nv-c1" x="44" y="20" width="138" height="92" rx="11"/><rect class="nv-f" x="56" y="31" width="13" height="13" rx="4"/><rect class="nv-t2" x="75" y="35" width="32" height="5" rx="2.5"/>
    <path class="nv-ok" d="m57 59 2.5 2.5 4-5m-6.5 21 2.5 2.5 4-5m-6.5 21 2.5 2.5 4-5"/><rect class="nv-t1" x="70" y="57" width="62" height="5" rx="2.5"/><rect class="nv-t2" x="70" y="76" width="44" height="5" rx="2.5"/><rect class="nv-t1" x="70" y="95" width="54" height="5" rx="2.5"/>
    <circle class="nv-bd" cx="182" cy="106" r="19"/><path class="nv-ok" d="m177.5 106.3 3.2 3.2 6-6.3"/>`,
  vif: `<rect class="nv-c0" x="30" y="8" width="138" height="88" rx="11"/><rect class="nv-c1" x="44" y="20" width="138" height="92" rx="11"/><rect class="nv-f" x="56" y="31" width="13" height="13" rx="4"/><rect class="nv-t2" x="75" y="35" width="32" height="5" rx="2.5"/>
    <path class="nv-ar" d="M56 98V88C70 85 78 91 92 79S114 76 128 65 142 60 154 48V98Z"/><path class="nv-li" pathLength="1" d="M56 88C70 85 78 91 92 79S114 76 128 65 142 60 154 48"/>
    <circle class="nv-f" cx="154" cy="48" r="3.6"/><path class="nv-ic" d="M161 41a10 10 0 0 1 0 14M147 41a10 10 0 0 0 0 14M166 36a17 17 0 0 1 0 24"/>
    <circle class="nv-bd" cx="182" cy="106" r="19"/><path class="nv-ok" d="M172 106h4.5l3-7 5 14 3-7h4.5"/>`,
  rel: `<rect class="nv-c0" x="30" y="8" width="138" height="88" rx="11"/><rect class="nv-c1" x="44" y="20" width="138" height="92" rx="11"/><rect class="nv-f" x="56" y="31" width="13" height="13" rx="4"/><rect class="nv-t1" x="56" y="52" width="54" height="5" rx="2.5"/><rect class="nv-t2" x="137" y="52" width="33" height="5" rx="2.5"/><rect class="nv-t1" x="56" y="65" width="54" height="5" rx="2.5"/><rect class="nv-t2" x="137" y="65" width="33" height="5" rx="2.5"/><rect class="nv-t1" x="56" y="78" width="54" height="5" rx="2.5"/><rect class="nv-t2" x="137" y="78" width="33" height="5" rx="2.5"/><rect class="nv-t1" x="56" y="91" width="54" height="5" rx="2.5"/><rect class="nv-t2" x="137" y="91" width="33" height="5" rx="2.5"/><circle class="nv-bd" cx="182" cy="106" r="19"/><path class="nv-ok" d="M182 98v13m-5-5 5 5 5-5"/>`,
  reg: `<rect class="nv-c1" x="34" y="12" width="152" height="100" rx="11"/>${[26, 46, 66, 86].map((y, i) => `<rect class="${i % 2 ? "nv-t2" : "nv-f"}" x="48" y="${y}" width="12" height="12" rx="4"/><rect class="nv-t1" x="67" y="${y + 3.5}" width="${[42, 52, 36, 46][i]}" height="5" rx="2.5"/>${i === 1
    ? `<rect class="nv-f" x="150" y="${y}" width="22" height="12" rx="6"/><circle class="nv-c1" cx="166" cy="${y + 6}" r="4"/>`
    : `<rect class="nv-t2" x="${[136, 0, 142, 136][i]}" y="${y + 3.5}" width="${[24, 0, 18, 24][i]}" height="5" rx="2.5"/>${i < 3 ? `<path class="nv-ic" d="m167 ${y + 3} 3 3-3 3"/>` : ""}`}`).join("")}
    <circle class="nv-bd" cx="182" cy="106" r="19"/><path class="nv-ok" d="m177.5 106.3 3.2 3.2 6-6.3"/>`,
  maj: `<rect class="nv-c0" x="30" y="8" width="138" height="88" rx="11"/><rect class="nv-c1" x="44" y="20" width="138" height="92" rx="11"/>
    <rect class="nv-f" x="56" y="31" width="13" height="13" rx="4"/><rect class="nv-t2" x="75" y="35" width="32" height="5" rx="2.5"/><rect class="nv-t1" x="56" y="54" width="46" height="8" rx="4"/>
    <path class="nv-ar" d="M56 100V94C68 92 76 95 88 88S110 86 122 78 148 76 170 62V100Z"/><path class="nv-li" pathLength="1" d="M56 94C68 92 76 95 88 88S110 86 122 78 148 76 170 62"/>
    <circle class="nv-bd" cx="182" cy="106" r="19"/><circle class="nv-r0" cx="182" cy="106" r="11"/><circle class="nv-r1" pathLength="1" cx="182" cy="106" r="11"/><path class="nv-ok" d="m177.5 106.3 3.2 3.2 6-6.3"/>`,
  code: `<rect class="nv-c1" x="58" y="8" width="104" height="104" rx="22"/>
    <g class="nv-ic" transform="translate(85 20) scale(2.08)"><path d="M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2M9 9.5v1M15 9.5v1M12 9.5V13h-1M9.5 16a3.5 3.5 0 0 0 5 0"/></g>
    ${[85, 95, 105, 115, 125, 135].map((x, i) => `<circle class="${i < 4 ? "nv-f" : "nv-t2"}" cx="${x}" cy="92" r="3"/>`).join("")}
    <circle class="nv-bd" cx="166" cy="104" r="19"/><g class="nv-ok" transform="translate(154.6 91.6) scale(.95)"><rect x="4.5" y="10.5" width="15" height="10.5" rx="2.5"/><path d="M8 10.5V7.5a4 4 0 0 1 7.7-1.5"/></g>`,
};

const nvNum = (v) => { const m = /^(\d+)\.(\d+)\.(\d+)/.exec(v || ""); return m ? m[1] * 1e6 + m[2] * 1e3 + +m[3] : 0; };
const nvSince = (v) => NV.filter((x) => nvNum(x.v) > nvNum(v) && nvNum(x.v) <= nvNum(state.version)).slice(0, 3);

function nvOpen(list, first) {
  const el = document.createElement("div"), back = document.activeElement, { art, go } = list[0];
  el.className = "gd-back nv-back";
  el.innerHTML = `<div class="nv" tabindex="-1" role="dialog" aria-modal="true" aria-labelledby="nv_t">
    <div class="nv-ban" aria-hidden="true"><svg class="nv-bg" viewBox="0 0 640 200" preserveAspectRatio="none"><path d="M0 168C60 160 96 176 150 150S250 142 312 116 420 122 480 84 580 66 640 30V200H0Z"/></svg>
      ${art.map(([k, t]) => `<figure><svg viewBox="0 0 220 128">${NV_ART[k]}</svg><figcaption>${t}</figcaption></figure>`).join("")}</div>
    <div class="nv-head"><h2 id="nv_t">${first ? "Finanza a été mis à jour" : "Nouveautés"}</h2><button class="icon-btn" type="button" data-nv-x aria-label="Fermer">${shIcon("close")}</button></div>
    <div class="nv-body" tabindex="0" role="document">${list.flatMap((x) => x.parts).map((s) => `<section><p class="nv-k"><span class="pill${s.up ? " up" : ""}">${s.up ? "Amélioré" : "Nouveau"}</span><span>${s.cat}</span></p>
      <h3>${s.t}</h3><p>${s.p}</p><ul>${s.l.map(([i, b, t]) => `<li><span class="gd-pi">${shIcon(i)}</span><span><b>${b}</b><small>${t}</small></span></li>`).join("")}</ul></section>`).join("")}</div>
    <div class="nv-foot">${go ? `<a class="btn secondary" href="${esc(go[0])}" data-nv-x>${go[1]}</a>` : ""}<button class="btn" type="button" data-nv-x>Continuer</button></div></div>`;
  const close = () => {
    el.remove(); document.documentElement.classList.remove("gd-on");
    if (first) send("/nouveautes/vu", "POST").catch(() => { /* hors ligne : elle reviendra une fois */ });
    if (back && back.isConnected) back.focus({ preventScroll: true });
  };
  el.addEventListener("click", (e) => { if (e.target === el || e.target.closest("[data-nv-x]")) close(); });
  el.addEventListener("keydown", (e) => {
    if (e.key === "Escape") return close();
    if (e.key !== "Tab") return;
    const f = [...el.querySelectorAll("button, a, .nv-body")], i = f.indexOf(document.activeElement), n = f.length;      // le clavier reste dans la fenêtre
    e.preventDefault(); f[(i + (e.shiftKey ? n - 1 : 1)) % n].focus();
  });
  document.body.appendChild(el);
  document.documentElement.classList.add("gd-on");
  el.querySelector(matchMedia("(hover: none)").matches ? ".nv" : ".nv-foot button").focus({ preventScroll: true });
}

async function nvBoot() {
  if (document.querySelector(".gd-back")) return;             // mise en route ouverte
  try { const l = nvSince((await api("/nouveautes")).seen); if (l.length) nvOpen(l, true); } catch { /* verrouillé ou hors ligne */ }
}
