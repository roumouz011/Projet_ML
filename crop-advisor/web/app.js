// Application web : dessine la carte, envoie les mesures à l'API Flask et affiche l'avis.

// Page servie par Flask -> même adresse ; page ouverte à part (file://) -> serveur sur le port 5050.
const BASE = location.protocol === "file:" ? "http://127.0.0.1:5050/" : "";
const API = `${BASE}api`;

// Profils d'exemple : valeurs médianes de 5 cultures dans le jeu de données
const EXEMPLES = {
  "Riz": { N: 80, P: 47, K: 40, temperature: 23.7, humidite: 82, ph: 6.4, pluie: 233 },
  "Orange": { N: 19, P: 16, K: 10, temperature: 22.9, humidite: 92, ph: 7.0, pluie: 111 },
  "Pois chiche": { N: 39, P: 68, K: 79, temperature: 18.9, humidite: 17, ph: 7.4, pluie: 80 },
  "Grenade": { N: 18, P: 20, K: 40, temperature: 22.4, humidite: 90, ph: 6.4, pluie: 108 },
  "Lentille": { N: 16, P: 68, K: 19, temperature: 24.9, humidite: 64, ph: 7.0, pluie: 47 },
};

const CHAMPS = ["N", "P", "K", "ph", "temperature", "humidite", "pluie"];
const CHAMPS_CLIMAT = ["temperature", "humidite", "pluie"];

// Couches de la carte : seuils des classes et couleurs (du plus clair au plus foncé)
const COUCHES = {
  pluie: {
    titre: "Pluie moyenne mensuelle",
    seuils: [10, 20, 30, 40],
    couleurs: ["#efe6cf", "#cfdcb2", "#9cc3a6", "#5f9e9a", "#2f6f86"],
    libelles: ["moins de 10 mm", "10 à 20 mm", "20 à 30 mm", "30 à 40 mm", "40 mm et plus"],
    source: "Normales 1991-2020 au chef-lieu (ERA5), cumul annuel ÷ 12",
  },
  temperature: {
    titre: "Température moyenne annuelle",
    seuils: [18, 19, 20, 21],
    couleurs: ["#f6eec3", "#f0d58f", "#e3ab62", "#cc7a45", "#a24c2e"],
    libelles: ["moins de 18 °C", "18 à 19 °C", "19 à 20 °C", "20 à 21 °C", "21 °C et plus"],
    source: "Normales 1991-2020 au chef-lieu (ERA5)",
  },
  aptitude: {
    titre: "Probabilité de la culture avec votre sol",
    seuils: [0.01, 0.10, 0.25, 0.50],
    couleurs: ["#f1efe6", "#dfe2c0", "#b9c98a", "#7f9f55", "#4a6b2f"],
    libelles: ["moins de 1 %", "1 à 10 %", "10 à 25 %", "25 à 50 %", "50 % et plus"],
    source: "Votre sol + le climat moyen de chaque gouvernorat, selon le modèle",
  },
};

// Petites icônes (toujours accompagnées d'un texte)
const ICONES = {
  goutte: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 3c3.5 4.5 6 7.7 6 11a6 6 0 0 1-12 0c0-3.3 2.5-6.5 6-11z"/></svg>',
  coche: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
  lieu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>',
};

const SVG = "http://www.w3.org/2000/svg";
const formulaire = document.getElementById("formulaire");
const bouton = document.getElementById("bouton");
const choixGouv = document.getElementById("choix-gouvernorat");
const origineClimat = document.getElementById("origine-climat");

// État de la page
let dernieresValeurs = null;   // gardées pour la simulation de sécheresse
let climats = {};              // code du gouvernorat -> climat moyen
let aptitude = null;           // réponse de POST /api/carte
let coucheActive = "pluie";
let gouvChoisi = null;
let credits = {};
const formes = {};             // code -> <path> de la carte
const etiquettes = {};         // code -> <text> du nom

// ---------------------------------------------------------------------------
// 1. Chargement des données et dessin de la carte
// ---------------------------------------------------------------------------
async function demarrer() {
  try {
    const [carte, gouv] = await Promise.all([
      fetch(`${BASE}data/tunisie.json`).then((r) => r.json()),
      fetch(`${API}/gouvernorats`).then((r) => r.json()),
    ]);
    for (const g of gouv.gouvernorats) climats[g.code] = g;
    dessinerCarte(carte);
    remplirListeGouvernorats(carte.gouvernorats);
    afficherCouche("pluie");
  } catch {
    afficherErreurGlobale({ message: "La carte n'a pas pu être chargée : l'API est-elle lancée (python api/app.py) ?" });
  }
  fetch(`${BASE}images/credits.json`).then((r) => r.json()).then((c) => { credits = c; }).catch(() => {});
}

function element(nom, attributs = {}, parent = null) {
  const el = document.createElementNS(SVG, nom);
  for (const [cle, valeur] of Object.entries(attributs)) el.setAttribute(cle, valeur);
  if (parent) parent.appendChild(el);
  return el;
}

function dessinerCarte(carte) {
  const svg = document.getElementById("svg-carte");
  const L = carte.largeur, H = carte.hauteur, M = 30; // M : marge pour la graduation
  svg.setAttribute("viewBox", `${-M} ${-M} ${L + 2 * M} ${H + 2 * M}`);
  document.getElementById("cadre").style.aspectRatio = `${(L + 2 * M) / (H + 2 * M)}`;

  const defs = element("defs", {}, svg);
  const clip = element("clipPath", { id: "dans-cadre" }, defs);
  element("rect", { x: 0, y: 0, width: L, height: H }, clip);
  // Hachures horizontales de la mer, comme sur les atlas imprimés
  const motif = element("pattern", { id: "hachures-mer", width: 6, height: 5, patternUnits: "userSpaceOnUse" }, defs);
  element("rect", { width: 6, height: 5, fill: "#a7cbdc" }, motif);
  element("line", { x1: 0, y1: 4.4, x2: 6, y2: 4.4, stroke: "#8bb7cb", "stroke-width": 1.1 }, motif);

  const fond = element("g", { "clip-path": "url(#dans-cadre)" }, svg);
  element("rect", { x: 0, y: 0, width: L, height: H, fill: "url(#hachures-mer)" }, fond);

  // Pays voisins
  for (const v of carte.voisins) {
    element("path", { d: v.d, fill: "#e7e3d8", stroke: "#6f6a5c", "stroke-width": 1.3 }, fond);
  }

  // Sous-couche de terre : contour Natural Earth de la Tunisie, puis les gouvernorats
  // élargis ; bouche les jours entre les contours des deux sources
  element("path", { d: carte.terre_tunisie, fill: "#e7e3d8", stroke: "#e7e3d8", "stroke-width": 2.5, "stroke-linejoin": "round" }, fond);
  for (const g of carte.gouvernorats) {
    element("path", { d: g.d, fill: "#e7e3d8", stroke: "#e7e3d8", "stroke-width": 3, "stroke-linejoin": "round" }, fond);
  }

  // Les 24 gouvernorats
  const groupe = element("g", {}, fond);
  for (const g of carte.gouvernorats) {
    const p = element("path", { d: g.d, class: "gouv", "data-code": g.code }, groupe);
    p.style.setProperty("--retard", `${Math.round(g.etiquette[1] * 0.55)}ms`); // balayage nord -> sud
    p.addEventListener("click", () => choisirGouvernorat(g.code));
    p.addEventListener("mousemove", (e) => montrerInfobulle(e, g.code));
    p.addEventListener("mouseleave", cacherInfobulle);
    formes[g.code] = p;
  }

  // Frontières terrestres avec l'Algérie et la Libye : trait noir en tirets-points
  element("path", { d: carte.frontieres, class: "frontiere" }, fond);

  // Toponymes : pays et mers
  for (const t of carte.toponymes) {
    const texte = element("text", {
      x: t.pos[0], y: t.pos[1], "text-anchor": "middle",
      class: t.type === "pays" ? "toponyme-pays" : "toponyme-mer",
    }, fond);
    if (t.rotation) texte.setAttribute("transform", `rotate(${t.rotation} ${t.pos[0]} ${t.pos[1]})`);
    // texte sur plusieurs lignes : une ligne par « \n »
    t.texte.split("\n").forEach((ligne, i) => {
      const morceau = element("tspan", { x: t.pos[0], dy: i === 0 ? 0 : "1.15em" }, texte);
      morceau.textContent = ligne;
    });
  }

  // Chefs-lieux (point où le climat est mesuré) et noms des gouvernorats
  const proj = carte.projection;
  const projeter = (lon, lat) => [
    (lon - proj.lon_min) * proj.k * proj.echelle,
    (proj.lat_max - lat) * proj.echelle,
  ];
  for (const g of carte.gouvernorats) {
    const c = climats[g.code];
    if (c) {
      const [x, y] = projeter(c.lon, c.lat);
      element("circle", { cx: x, cy: y, r: 2.6, class: "chef-lieu" }, fond);
    }
    const [ex, ey] = g.etiquette;
    let ancre = "middle";
    if (g.ancre) {
      element("line", { x1: g.ancre[0], y1: g.ancre[1], x2: ex, y2: ey, class: "trait-etiquette" }, fond);
      ancre = ex < g.ancre[0] ? "end" : "start";
    }
    const texte = element("text", {
      x: g.ancre ? ex + (ancre === "start" ? 3 : -3) : ex, y: ey + 4,
      "text-anchor": ancre, class: g.ancre ? "etiquette petite" : "etiquette", "data-code": g.code,
    }, fond);
    texte.textContent = g.nom;
    etiquettes[g.code] = texte;
  }

  dessinerCadre(svg, carte, projeter, L, H);
}

// Cadre gradué (segments noirs et blancs tous les 30'), échelle et flèche du nord
function dessinerCadre(svg, carte, projeter, L, H) {
  const p = carte.projection, B = 7; // B : épaisseur de la bande graduée
  const g = element("g", {}, svg);
  for (let lon = p.lon_min, i = 0; lon < p.lon_max - 1e-9; lon += 0.5, i++) {
    const x1 = projeter(lon, 0)[0], x2 = projeter(Math.min(lon + 0.5, p.lon_max), 0)[0];
    const fill = i % 2 ? "#fff" : "#1b1b19";
    element("rect", { x: x1, y: -B, width: x2 - x1, height: B, fill }, g);
    element("rect", { x: x1, y: H, width: x2 - x1, height: B, fill }, g);
  }
  for (let lat = p.lat_max, i = 0; lat > p.lat_min + 1e-9; lat -= 0.5, i++) {
    const y1 = projeter(0, lat)[1], y2 = projeter(0, Math.max(lat - 0.5, p.lat_min))[1];
    const fill = i % 2 ? "#fff" : "#1b1b19";
    element("rect", { x: -B, y: y1, width: B, height: y2 - y1, fill }, g);
    element("rect", { x: L, y: y1, width: B, height: y2 - y1, fill }, g);
  }
  element("rect", { x: -B, y: -B, width: L + 2 * B, height: H + 2 * B, fill: "none", stroke: "#1b1b19", "stroke-width": 1.2 }, g);
  element("rect", { x: 0, y: 0, width: L, height: H, fill: "none", stroke: "#1b1b19", "stroke-width": 1.2 }, g);

  for (let lon = Math.ceil(p.lon_min); lon <= p.lon_max; lon++) {
    const x = projeter(lon, 0)[0];
    const t = element("text", { x, y: -B - 6, "text-anchor": "middle", class: "graduation-texte" }, g);
    t.textContent = `${lon}° E`;
  }
  for (let lat = Math.ceil(p.lat_min); lat <= Math.floor(p.lat_max); lat++) {
    const y = projeter(0, lat)[1];
    const t = element("text", { x: -B - 6, y, "text-anchor": "middle", class: "graduation-texte", transform: `rotate(-90 ${-B - 6} ${y})` }, g);
    t.textContent = `${lat}° N`;
  }

  // Échelle : 100 km, en bas à droite (sur la Libye)
  const longueur = 100 / carte.km_par_unite;
  const ex = L - longueur - 28, ey = H - 34;
  for (let i = 0; i < 4; i++) {
    element("rect", { x: ex + (i * longueur) / 4, y: ey, width: longueur / 4, height: 5, fill: i % 2 ? "#fff" : "#1b1b19", stroke: "#1b1b19", "stroke-width": 0.8 }, g);
  }
  for (const [x, txt] of [[ex, "0"], [ex + longueur / 2, "50"], [ex + longueur, "100 km"]]) {
    const t = element("text", { x, y: ey - 5, "text-anchor": "middle", class: "graduation-texte" }, g);
    t.textContent = txt;
  }
  // Flèche du nord
  const nx = L - 44, ny = H - 92;
  element("path", { d: `M${nx},${ny - 26} L${nx + 8},${ny + 6} L${nx},${ny} Z`, fill: "#1b1b19" }, g);
  element("path", { d: `M${nx},${ny - 26} L${nx - 8},${ny + 6} L${nx},${ny} Z`, fill: "#fff", stroke: "#1b1b19", "stroke-width": 0.8 }, g);
  const n = element("text", { x: nx, y: ny - 32, "text-anchor": "middle", class: "graduation-texte" }, g);
  n.textContent = "N";
}

function remplirListeGouvernorats(liste) {
  const tries = [...liste].sort((a, b) => a.nom.localeCompare(b.nom, "fr"));
  for (const g of tries) {
    const option = document.createElement("option");
    option.value = g.code;
    option.textContent = g.nom;
    choixGouv.appendChild(option);
  }
  choixGouv.addEventListener("change", () => {
    if (choixGouv.value) choisirGouvernorat(choixGouv.value);
  });
}

// ---------------------------------------------------------------------------
// 2. Couches de la carte (pluie, température, aptitude)
// ---------------------------------------------------------------------------
function valeurCouche(code, couche) {
  if (couche === "aptitude") {
    const g = aptitude && aptitude.gouvernorats.find((x) => x.code === code);
    return g ? g.probabilite : null;
  }
  return climats[code] ? climats[code][couche] : null;
}

function couleurPour(valeur, couche) {
  const c = COUCHES[couche];
  let i = 0;
  while (i < c.seuils.length && valeur >= c.seuils[i]) i++;
  return c.couleurs[i];
}

function afficherCouche(couche) {
  coucheActive = couche;
  const c = COUCHES[couche];
  for (const [code, forme] of Object.entries(formes)) {
    const v = valeurCouche(code, couche);
    forme.style.fill = v === null ? "#e7e3d8" : couleurPour(v, couche);
  }
  document.querySelectorAll(".couches button").forEach((b) => {
    b.setAttribute("aria-pressed", String(b.dataset.couche === couche));
  });
  document.getElementById("carte-titre").textContent =
    couche === "aptitude" && aptitude ? `Probabilité : ${aptitude.culture.nom.toLowerCase()}, avec votre sol` : c.titre;
  document.getElementById("legende-source").textContent = c.source;
  document.getElementById("classes").innerHTML = c.couleurs.map((couleur, i) =>
    `<li><span class="boite" style="background:${couleur}"></span>${c.libelles[i]}</li>`).join("");
}

document.querySelectorAll(".couches button").forEach((b) => {
  b.addEventListener("click", () => afficherCouche(b.dataset.couche));
});

// Infobulle au survol d'un gouvernorat
function montrerInfobulle(evenement, code) {
  const bulle = document.getElementById("infobulle");
  const cadre = document.getElementById("cadre").getBoundingClientRect();
  const c = climats[code];
  let detail = "";
  if (coucheActive === "pluie" && c) detail = `${fr(c.pluie)} mm par mois (${fr(c.pluie_annuelle)} mm par an)`;
  if (coucheActive === "temperature" && c) detail = `${fr(c.temperature)} °C en moyenne, humidité ${fr(c.humidite)} %`;
  if (coucheActive === "aptitude" && aptitude) {
    const g = aptitude.gouvernorats.find((x) => x.code === code);
    detail = `${aptitude.culture.nom} : ${pourcentage(g.probabilite)}<br>Meilleure ici : ${echapper(g.meilleure.nom.toLowerCase())} (${pourcentage(g.meilleure.probabilite)})`;
  }
  bulle.innerHTML = `<strong>${echapper(c ? c.nom : code)}</strong>${detail}`;
  bulle.hidden = false;
  let x = evenement.clientX - cadre.left + 14;
  let y = evenement.clientY - cadre.top + 14;
  if (x + bulle.offsetWidth > cadre.width) x = evenement.clientX - cadre.left - bulle.offsetWidth - 10;
  if (y + bulle.offsetHeight > cadre.height) y = evenement.clientY - cadre.top - bulle.offsetHeight - 10;
  bulle.style.left = `${x}px`;
  bulle.style.top = `${y}px`;
}

function cacherInfobulle() {
  document.getElementById("infobulle").hidden = true;
}

// ---------------------------------------------------------------------------
// 3. Choisir un gouvernorat : remplit le climat avec ses normales 1991-2020
// ---------------------------------------------------------------------------
function choisirGouvernorat(code) {
  const c = climats[code];
  if (!c) return;
  marquerGouvernorat(code);
  choixGouv.value = code;
  for (const champ of CHAMPS_CLIMAT) {
    animerValeur(formulaire.elements[champ], c[champ]);
    formulaire.elements[champ].classList.add("rempli");
  }
  origineClimat.innerHTML = `Normales 1991-2020 au chef-lieu de <strong>${echapper(c.chef_lieu)}</strong> (ERA5). Pluie : ${fr(c.pluie_annuelle)} mm par an ÷ 12.`;
  effacerErreurs();
}

function marquerGouvernorat(code) {
  if (gouvChoisi) {
    formes[gouvChoisi].classList.remove("choisi");
    etiquettes[gouvChoisi].classList.remove("choisie");
  }
  gouvChoisi = code;
  if (code) {
    formes[code].classList.add("choisi");
    formes[code].parentNode.appendChild(formes[code]); // au premier plan pour que le contour soit entier
    etiquettes[code].classList.add("choisie");
  }
}

// Les chiffres défilent jusqu'à leur valeur (une seule fois, 400 ms)
function animerValeur(input, cible) {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { input.value = cible; return; }
  const depart = Number(input.value) || 0;
  const debut = performance.now();
  const decimales = String(cible).includes(".") ? 1 : 0;
  function etape(maintenant) {
    const t = Math.min((maintenant - debut) / 400, 1);
    const adouci = 1 - Math.pow(1 - t, 3);
    input.value = (depart + (cible - depart) * adouci).toFixed(decimales);
    if (t < 1) requestAnimationFrame(etape);
    else input.value = cible;
  }
  requestAnimationFrame(etape);
}

// Si on modifie le climat à la main, on le dit
for (const champ of CHAMPS_CLIMAT) {
  formulaire.elements[champ].addEventListener("input", () => {
    for (const c of CHAMPS_CLIMAT) formulaire.elements[c].classList.remove("rempli");
    if (gouvChoisi) {
      origineClimat.innerHTML = `Climat modifié à la main (base : ${echapper(climats[gouvChoisi].nom)}).`;
    }
  });
}

// ---------------------------------------------------------------------------
// 4. Profils d'exemple
// ---------------------------------------------------------------------------
const zoneExemples = document.getElementById("exemples");
for (const [nom, valeurs] of Object.entries(EXEMPLES)) {
  const puce = document.createElement("button");
  puce.type = "button";
  puce.className = "puce";
  puce.textContent = nom;
  puce.addEventListener("click", () => {
    for (const champ of CHAMPS) {
      formulaire.elements[champ].value = valeurs[champ];
      formulaire.elements[champ].classList.remove("rempli");
    }
    marquerGouvernorat(null);
    choixGouv.value = "";
    origineClimat.textContent = `Profil « ${nom} » du jeu de données : ce n'est pas un lieu réel.`;
    effacerErreurs();
  });
  zoneExemples.appendChild(puce);
}

// ---------------------------------------------------------------------------
// 5. Envoi du formulaire -> POST /api/predire, puis POST /api/carte
// ---------------------------------------------------------------------------
formulaire.addEventListener("submit", async (evenement) => {
  evenement.preventDefault();
  effacerErreurs();

  const valeurs = {};
  let valide = true;
  for (const champ of CHAMPS) {
    const brut = formulaire.elements[champ].value.trim().replace(",", ".");
    if (brut === "" || isNaN(Number(brut))) {
      afficherErreurChamp(champ, brut === "" ? "Champ obligatoire" : "Nombre attendu");
      valide = false;
    } else {
      valeurs[champ] = Number(brut);
    }
  }
  if (!valide) return;

  valeurs.filtre_tunisie = document.getElementById("filtre-tunisie").checked;
  bouton.disabled = true;
  bouton.textContent = "Analyse en cours…";
  try {
    const resultat = await appelerApi("predire", valeurs);
    dernieresValeurs = valeurs;
    afficherResultat(resultat);
    await colorerAptitude(valeurs, resultat.recommandation);
  } catch (erreur) {
    afficherErreurGlobale(erreur);
  } finally {
    bouton.disabled = false;
    bouton.textContent = "Recommander une culture";
  }
});

// Appel POST à l'API ; renvoie le JSON ou lève une erreur lisible
async function appelerApi(route, corps) {
  let reponse;
  try {
    reponse = await fetch(`${API}/${route}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(corps),
    });
  } catch {
    throw { message: "L'API ne répond pas. Lancez-la avec « python api/app.py » puis réessayez." };
  }
  const donnees = await reponse.json();
  if (!reponse.ok) throw donnees;
  return donnees;
}

// La carte se colore selon la probabilité de la culture proposée dans chaque gouvernorat
async function colorerAptitude(valeurs, culture) {
  aptitude = await appelerApi("carte", {
    N: valeurs.N, P: valeurs.P, K: valeurs.K, ph: valeurs.ph,
    culture: culture.code, filtre_tunisie: valeurs.filtre_tunisie,
  });
  document.querySelector('[data-couche="aptitude"]').disabled = false;
  // Le seul moment animé de la page : la carte se recolore du nord au sud
  const svg = document.getElementById("svg-carte");
  svg.classList.add("balayage");
  afficherCouche("aptitude");
  setTimeout(() => svg.classList.remove("balayage"), 1400);

  const tries = [...aptitude.gouvernorats].sort((a, b) => b.probabilite - a.probabilite);
  const zone = document.getElementById("regions-carte");
  const nom = culture.nom.toLowerCase();
  if (tries[0].probabilite < 0.10) {
    zone.innerHTML = `Sur la carte : avec ce sol, aucun gouvernorat ne convient vraiment pour ${echapper(nom)} (au mieux ${pourcentage(tries[0].probabilite)} à ${echapper(tries[0].nom)}).`;
  } else {
    const meilleurs = tries.slice(0, 3).filter((g) => g.probabilite >= 0.10)
      .map((g) => `<strong>${echapper(g.nom)}</strong> (${pourcentage(g.probabilite)})`);
    zone.innerHTML = `Sur la carte : avec ce sol, ${echapper(nom)} conviendrait le mieux à ${meilleurs.join(", ")}.`;
  }
  zone.hidden = false;
}

// ---------------------------------------------------------------------------
// 6. Affichage de l'avis
// ---------------------------------------------------------------------------
function afficherResultat(r) {
  const c = r.recommandation;
  document.getElementById("vide").hidden = true;
  document.getElementById("fiche").hidden = false;

  const photo = document.getElementById("photo");
  photo.src = `${BASE}${c.image}`;
  photo.alt = `Photo : ${c.nom}`;
  const credit = credits[c.code];
  document.getElementById("legende-photo").textContent = credit
    ? `${c.nom}. Photo : ${credit.auteur.replace(/^User:/, "")}, ${credit.licence}, Wikimedia Commons.`
    : c.nom;
  document.getElementById("nom-culture").textContent = c.nom;
  document.getElementById("latin").textContent = c.latin;
  document.getElementById("probabilite").textContent = pourcentage(c.probabilite);
  document.getElementById("conseil").textContent = c.conseil;

  const statuts = [`<li class="statut">${ICONES.goutte}Besoin en eau : ${c.eau}</li>`];
  if (c.tunisie) statuts.push(`<li class="statut tunisie">${ICONES.coche}Cultivée en Tunisie</li>`);
  if (c.regions) statuts.push(`<li class="statut">${ICONES.lieu}${echapper(c.regions)}</li>`);
  document.getElementById("statuts").innerHTML = statuts.join("");

  // Si même la meilleure option a une probabilité très faible, on le dit clairement
  let texteNote = r.note || "";
  if (r.adequation_faible) {
    texteNote = `Meilleure option disponible, mais peu adaptée à ce sol (moins de 10 %). ${texteNote}`;
  }
  const note = document.getElementById("note");
  note.hidden = !texteNote;
  note.textContent = texteNote.trim();
  note.classList.toggle("alerte", r.adequation_faible);

  remplirListe("conseils-sol", r.conseils_sol);
  document.getElementById("bloc-avertissements").hidden = r.avertissements.length === 0;
  remplirListe("avertissements", r.avertissements);

  document.getElementById("top3").innerHTML = r.top3.map((o, i) => `
    <li class="option">
      <span class="rang">${i + 1}</span>
      <img src="${BASE}${o.image}" alt="">
      <span class="option-nom">${echapper(o.nom)}<span class="petit">${o.tunisie ? "cultivée en Tunisie" : ""}</span></span>
      <span class="barre" aria-hidden="true"><span style="width:${Math.max(o.probabilite * 100, 1)}%"></span></span>
      <span class="option-proba">${pourcentage(o.probabilite)}</span>
    </li>`).join("");

  document.getElementById("regions-carte").hidden = true;
  document.getElementById("secheresse-resultat").hidden = true;
  if (window.matchMedia("(max-width: 1180px)").matches) {
    document.getElementById("resultat").scrollIntoView({ behavior: "smooth" });
  }
}

// --- Simulation de sécheresse : même sol, 30 % de pluie en moins ---
document.getElementById("bouton-secheresse").addEventListener("click", async () => {
  if (!dernieresValeurs) return;
  const zone = document.getElementById("secheresse-resultat");
  const sec = { ...dernieresValeurs, pluie: Math.round(dernieresValeurs.pluie * 0.7 * 10) / 10 };
  try {
    const r = await appelerApi("predire", sec);
    const avant = document.getElementById("nom-culture").textContent;
    const apres = r.recommandation.nom;
    zone.textContent = apres === avant
      ? `Avec ${fr(sec.pluie)} mm de pluie au lieu de ${fr(dernieresValeurs.pluie)} mm, la recommandation reste : ${apres.toLowerCase()} (${pourcentage(r.recommandation.probabilite)}).`
      : `Avec ${fr(sec.pluie)} mm de pluie au lieu de ${fr(dernieresValeurs.pluie)} mm, le modèle recommanderait plutôt : ${apres.toLowerCase()} (${pourcentage(r.recommandation.probabilite)}).`;
  } catch (erreur) {
    zone.textContent = erreur.message || erreur.erreur || "La simulation a échoué.";
  }
  zone.hidden = false;
});

// ---------------------------------------------------------------------------
// Outils
// ---------------------------------------------------------------------------
const fr = (x) => x.toLocaleString("fr-FR"); // 77.7 -> 77,7

function pourcentage(p) {
  if (p > 0 && p < 0.01) return "< 1 %";
  return `${Math.round(p * 100)} %`;
}

function remplirListe(id, elements) {
  const liste = document.getElementById(id);
  liste.innerHTML = "";
  for (const texte of elements) {
    const li = document.createElement("li");
    li.textContent = texte;
    liste.appendChild(li);
  }
}

function echapper(texte) {
  const div = document.createElement("div");
  div.textContent = texte;
  return div.innerHTML;
}

function afficherErreurChamp(champ, message) {
  const input = formulaire.elements[champ];
  input.setAttribute("aria-invalid", "true");
  const span = document.createElement("span");
  span.className = "erreur";
  span.textContent = message;
  input.closest(".champ").appendChild(span);
}

function afficherErreurGlobale(erreur) {
  // Erreurs de validation renvoyées par l'API : affichées sous chaque champ
  if (erreur.details) {
    for (const [champ, message] of Object.entries(erreur.details)) {
      if (formulaire.elements[champ]) afficherErreurChamp(champ, message.charAt(0).toUpperCase() + message.slice(1));
    }
    return;
  }
  const zone = document.getElementById("erreur-globale");
  zone.textContent = erreur.message || erreur.erreur || "Une erreur inattendue est survenue.";
  zone.hidden = false;
}

function effacerErreurs() {
  formulaire.querySelectorAll(".erreur").forEach((e) => e.remove());
  formulaire.querySelectorAll("[aria-invalid]").forEach((e) => e.removeAttribute("aria-invalid"));
  document.getElementById("erreur-globale").hidden = true;
}

demarrer();
