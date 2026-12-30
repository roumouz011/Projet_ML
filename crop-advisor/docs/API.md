# Documentation technique de l'API

L'API est une application **Flask** (`api/app.py`). Elle charge le modèle entraîné (`models/modele_cultures.joblib`) une seule fois au démarrage, puis répond en **JSON**.

- Adresse locale : `http://127.0.0.1:5050`
- Lancement : `python api/app.py`
- Format : requêtes et réponses en JSON, encodage UTF-8
- CORS activé : une page web servie depuis une autre adresse peut appeler l'API

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/sante` | Vérifier que l'API et le modèle sont chargés |
| GET | `/api/cultures` | Liste des 22 cultures connues du modèle |
| POST | `/api/predire` | Recommander une culture à partir des mesures du sol et du climat |
| GET | `/api/gouvernorats` | Climat moyen 1991-2020 des 24 gouvernorats (sert à remplir le climat depuis la carte) |
| POST | `/api/carte` | Probabilité d'une culture dans chaque gouvernorat, pour un sol donné |
| GET | `/` | Application web (fichiers du dossier `web/`) |

---

## GET /api/sante

Réponse `200` :

```json
{
  "modele": "Forêt aléatoire (RandomForestClassifier)",
  "nombre_cultures": 22,
  "statut": "ok",
  "version_sklearn": "1.9.1"
}
```

## GET /api/cultures

Réponse `200` : une liste de 22 objets *culture* (même format que `recommandation` ci-dessous, sans `probabilite`).

## POST /api/predire

### Entrée

En-tête : `Content-Type: application/json`

| Champ | Type | Unité | Obligatoire | Accepté | Domaine d'entraînement |
|---|---|---|---|---|---|
| `N` | nombre | rapport du sol | oui | 0 à 400 | 0 à 140 |
| `P` | nombre | rapport du sol | oui | 0 à 400 | 5 à 145 |
| `K` | nombre | rapport du sol | oui | 0 à 400 | 5 à 205 |
| `temperature` | nombre | °C | oui | -20 à 60 | 8,8 à 43,7 |
| `humidite` | nombre | % | oui | 0 à 100 | 14,3 à 100 |
| `ph` | nombre | – | oui | 0 à 14 | 3,5 à 9,9 |
| `pluie` | nombre | mm | oui | 0 à 3000 | 20,2 à 298,6 |
| `filtre_tunisie` | booléen | – | non (défaut `false`) | `true` / `false` | – |

- Une valeur hors de la colonne **Accepté** (impossible physiquement) provoque une erreur `400`.
- Une valeur acceptée mais hors du **domaine d'entraînement** donne quand même une prédiction, avec un message dans `avertissements` : le modèle n'a jamais vu de telles valeurs.
- Avec `filtre_tunisie: true`, le classement ne garde que les cultures présentes en Tunisie. Les probabilités affichées restent celles du modèle (elles ne sont pas recalculées).

Exemple :

```json
{"N": 19, "P": 16, "K": 10, "temperature": 22.9, "humidite": 92, "ph": 7.0, "pluie": 111}
```

### Sortie (réponse `200`)

| Champ | Type | Contenu |
|---|---|---|
| `recommandation` | objet *culture* | la culture la plus probable (après filtre éventuel) |
| `top3` | liste de 3 objets *culture* | les 3 cultures les plus probables, de la plus probable à la moins probable |
| `conseils_sol` | liste de textes | comparaison des mesures saisies avec le profil moyen de la culture recommandée dans les données d'entraînement (écart de plus de 1,5 écart-type) |
| `avertissements` | liste de textes | mesures en dehors du domaine d'entraînement (vide si tout va bien) |
| `filtre_tunisie` | booléen | rappel de l'option utilisée |
| `adequation_faible` | booléen | `true` si la culture recommandée a une probabilité inférieure à 10 % |
| `note` | texte (optionnel) | présent quand le filtre Tunisie a changé la recommandation |

Objet *culture* :

| Champ | Type | Exemple |
|---|---|---|
| `code` | texte | `"orange"` (étiquette du dataset) |
| `nom` | texte | `"Orange"` |
| `latin` | texte | `"Citrus sinensis"` |
| `probabilite` | nombre entre 0 et 1 | `0.9602` |
| `eau` | texte | `"faible"`, `"moyen"` ou `"élevé"` |
| `tunisie` | booléen | `true` |
| `regions` | texte | `"Cap Bon (Nabeul)"` (vide si non renseigné) |
| `conseil` | texte | conseil agronomique court |
| `image` | texte | `"images/orange.jpg"` (chemin relatif à l'application web) |

Réponse réelle pour l'exemple ci-dessus (extrait, fichier complet : `docs/exemples/predire_orange.json`) :

```json
{
  "adequation_faible": false,
  "avertissements": [],
  "conseils_sol": ["Votre sol et votre climat correspondent bien au profil de : orange."],
  "filtre_tunisie": false,
  "recommandation": {
    "code": "orange", "nom": "Orange", "latin": "Citrus sinensis", "probabilite": 0.9602,
    "eau": "élevé", "tunisie": true, "regions": "Cap Bon (Nabeul)",
    "conseil": "Agrumes irrigués toute l'année : le goutte-à-goutte est fortement conseillé.",
    "image": "images/orange.jpg"
  },
  "top3": [
    {"code": "orange", "nom": "Orange", "probabilite": 0.9602, "...": "..."},
    {"code": "pomegranate", "nom": "Grenade", "probabilite": 0.0365, "...": "..."},
    {"code": "coffee", "nom": "Café", "probabilite": 0.0033, "...": "..."}
  ]
}
```

### Erreurs

| Code | Cas | Corps de la réponse |
|---|---|---|
| `400` | corps absent ou qui n'est pas un objet JSON | `{"erreur": "Le corps de la requête doit être un objet JSON."}` |
| `400` | champ manquant, non numérique ou impossible | `{"erreur": "Données invalides.", "details": {"<champ>": "<raison>"}}` |
| `404` | route inconnue | page d'erreur Flask |
| `405` | mauvaise méthode (ex. GET sur `/api/predire`) | page d'erreur Flask |

Exemple réel (`ph` = 15 et `pluie` absent, fichier `docs/exemples/erreur_400.json`) :

```json
{
  "details": {"ph": "doit être compris entre 0 et 14", "pluie": "champ obligatoire"},
  "erreur": "Données invalides."
}
```

---

## GET /api/gouvernorats

Renvoie le climat moyen de chaque gouvernorat, calculé une fois par `scripts/normales_climat.py` et enregistré dans `api/gouvernorats.json` (l'API n'a pas besoin d'internet).

- Source : réanalyse ERA5 (ECMWF/Copernicus) via l'API d'archives Open-Meteo, licence CC BY 4.0.
- Période : 1991-2020 (normale climatique de référence), au point du chef-lieu.
- `temperature` : moyenne annuelle (°C) ; `humidite` : humidité relative moyenne (%) ; `pluie_annuelle` : cumul annuel moyen (mm) ; `pluie` = `pluie_annuelle` / 12.

Pourquoi diviser la pluie par 12 : le jeu de données ne précise pas l'unité de temps de `rainfall`, mais ses valeurs (riz ~236 mm, pois chiche ~80 mm) correspondent à une échelle mensuelle. Une pluie annuelle (400 mm à Tunis) serait hors de l'échelle des données.

Extrait de la réponse `200` (`docs/exemples/gouvernorats.json`) :

```json
{
  "source": "Réanalyse ERA5 (ECMWF/Copernicus) via l'API d'archives Open-Meteo, CC BY 4.0",
  "periode": "1991-2020",
  "point": "coordonnées du chef-lieu de chaque gouvernorat",
  "note_pluie": "pluie = cumul annuel moyen / 12 (moyenne mensuelle), même échelle que le jeu de données",
  "gouvernorats": [
    {
      "chef_lieu": "Le Kef",
      "code": "TN-33",
      "humidite": 61.8,
      "lat": 36.174,
      "lon": 8.704,
      "nom": "Le Kef",
      "pluie": 31.8,
      "pluie_annuelle": 381,
      "temperature": 15.9
    },
    "... (24 gouvernorats)"
  ]
}
```

## POST /api/carte

Pour un **sol** donné, calcule dans chacun des 24 gouvernorats la probabilité d'une culture, en complétant le sol par le climat moyen du gouvernorat. C'est ce qui colore la carte après une recommandation.

Entrée :

| Champ | Type | Obligatoire | Rôle |
|---|---|---|---|
| `N`, `P`, `K`, `ph` | nombre | oui | le sol (mêmes règles que `/api/predire`) |
| `culture` | texte | oui | code de la culture (champ `code` de `/api/cultures`, ex. `"rice"`) |
| `filtre_tunisie` | booléen | non | limite `meilleure` aux cultures présentes en Tunisie |

Sortie : `culture` (fiche de la culture), `filtre_tunisie`, et `gouvernorats`, une liste de 24 objets `{code, nom, probabilite, meilleure}`, où `probabilite` est celle de la culture demandée et `meilleure` la culture la plus probable dans ce gouvernorat avec ce sol.

Exemple (sol de riz, `docs/exemples/carte_riz.json`, extrait) :

```json
{
  "culture": {
    "code": "rice",
    "nom": "Riz"
  },
  "filtre_tunisie": false,
  "gouvernorats": [
    {
      "code": "TN-23",
      "meilleure": {
        "code": "watermelon",
        "nom": "Pastèque",
        "probabilite": 0.32
      },
      "nom": "Bizerte",
      "probabilite": 0.1233
    },
    {
      "code": "TN-12",
      "meilleure": {
        "code": "watermelon",
        "nom": "Pastèque",
        "probabilite": 0.2167
      },
      "nom": "Ariana",
      "probabilite": 0.0867
    },
    "... (24 gouvernorats)"
  ]
}
```

Erreurs : `400` si un champ du sol est invalide ou si `culture` est inconnue (`{"erreur": "Données invalides.", "details": {"culture": "culture inconnue (voir GET /api/cultures, champ code)"}}`).

Limite : le sol de chaque gouvernorat n'est **pas** connu (aucune donnée publique par gouvernorat). La carte répond donc à la question « avec mon sol, où le climat conviendrait-il ? », pas « que pousse-t-il dans ce gouvernorat ? ».

---

## Tester l'API

### Avec curl

Sous Windows (PowerShell ou CMD), utiliser `curl.exe` et échapper les guillemets ; le plus simple est Git Bash ou le terminal de VS Code :

```bash
curl http://127.0.0.1:5050/api/sante

curl -X POST http://127.0.0.1:5050/api/predire \
  -H "Content-Type: application/json" \
  -d '{"N":19,"P":16,"K":10,"temperature":22.9,"humidite":92,"ph":7.0,"pluie":111}'

curl -X POST http://127.0.0.1:5050/api/predire \
  -H "Content-Type: application/json" \
  -d '{"N":90,"P":42,"K":43,"temperature":20.9,"humidite":82,"ph":15}'
```

Les réponses obtenues sont enregistrées dans `docs/exemples/`.

### Avec Postman

Importer `docs/postman_collection.json` (menu *Import*). La collection contient 7 requêtes prêtes à l'emploi : santé, liste des cultures, prédiction (profil orange), prédiction avec filtre Tunisie, une requête invalide qui doit renvoyer `400`, le climat des gouvernorats et la carte d'aptitude du riz.

### Tests automatiques

```bash
python -m pytest tests
```

13 tests vérifient les routes, la prédiction d'un sol connu du dataset, les erreurs `400`, les avertissements, le filtre Tunisie, le climat des 24 gouvernorats et la carte d'aptitude.
