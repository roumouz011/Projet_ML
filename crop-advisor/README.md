# Assistant agricole : « Quelle culture planter ? »

Mini-projet Machine Learning, ISI Kef, L3 Informatique.

À partir de 7 mesures du sol et du climat (azote, phosphore, potassium, pH, température, humidité, pluie), un modèle de **forêt aléatoire** recommande la culture la plus adaptée parmi 22. Une **API Flask** expose le modèle et une **application web** (HTML/CSS/JavaScript) permet de saisir les mesures et d'afficher la culture recommandée, les 3 meilleures options et des conseils.

Une **carte des 24 gouvernorats de Tunisie** complète l'application : un clic sur un gouvernorat remplit la température, l'humidité et la pluie avec ses normales climatiques 1991-2020 ; après une recommandation, la carte se colore selon la probabilité de la culture proposée dans chaque gouvernorat, avec le sol saisi.

## Contenu

```
data/Crop_recommendation.csv        jeu de données (Kaggle, 2 200 sols, 22 cultures)
notebooks/01_analyse_et_modele.ipynb analyse, construction et évaluation du modèle
models/modele_cultures.joblib       modèle entraîné (sauvegardé par le notebook)
reports/figures/                    graphiques produits par le notebook
reports/metrics.json                métriques sur le jeu de test
api/app.py                          API Flask (et serveur de l'application web)
api/cultures.py                     informations affichées pour chaque culture
api/gouvernorats.json               climat moyen 1991-2020 des 24 gouvernorats
scripts/normales_climat.py          télécharge ces normales (ERA5 via Open-Meteo)
scripts/preparer_carte.py           prépare la carte des gouvernorats (web/data/tunisie.json)
web/                                application web (index.html, style.css, app.js, photos)
docs/API.md                         documentation technique de l'API
docs/postman_collection.json        requêtes de test pour Postman
docs/exemples/                      réponses réelles de l'API obtenues avec curl
tests/test_api.py                   tests automatiques de l'API
rapport/                            rapport du projet (PDF et Word)
run.bat                             lancement en un double-clic sous Windows
```

## Installation

Python 3.12 recommandé (3.11 minimum).

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

## Lancer l'application

```bash
python api/app.py
```

Puis ouvrir **http://127.0.0.1:5050** dans le navigateur. Sous Windows, un double-clic sur `run.bat` fait l'installation au premier lancement, démarre l'API et ouvre le navigateur.

## Ré-entraîner le modèle

Ouvrir `notebooks/01_analyse_et_modele.ipynb` dans Jupyter (ou VS Code) et exécuter toutes les cellules, ou :

```bash
jupyter nbconvert --to notebook --execute --inplace notebooks/01_analyse_et_modele.ipynb
```

Le notebook réécrit `models/modele_cultures.joblib`, les figures et `reports/metrics.json`.

## Tests

```bash
python -m pytest tests
```

## Résultats

Forêt aléatoire (300 arbres, profondeur maximale 15), sur 440 sols de test jamais vus pendant l'entraînement :

| Exactitude | Précision (macro) | Rappel (macro) | F1-score (macro) | Exactitude top 3 |
|---|---|---|---|---|
| 99,3 % | 99,4 % | 99,3 % | 99,3 % | 100 % |

## Sources

- Données : *Crop Recommendation Dataset*, Atharva Ingle, Kaggle : https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset (fichier identique à celui du dépôt de l'auteur, https://github.com/Gladiator07/Harvestify). Les données proviennent d'Inde et ne contiennent ni blé, ni olivier, ni palmier dattier.
- Photos : Wikimedia Commons, licences libres, détail dans `web/images/CREDITS.md`.
- Climat des gouvernorats : réanalyse ERA5 (ECMWF/Copernicus) via l'API d'archives Open-Meteo, licence CC BY 4.0, normales 1991-2020 au chef-lieu. La pluie est divisée par 12 (moyenne mensuelle), car les valeurs de pluie du jeu de données sont à l'échelle d'un mois.
- Limites des gouvernorats : geoBoundaries, données © contributeurs OpenStreetMap, licence ODbL 1.0. Pays voisins : Natural Earth (domaine public).
- Polices : Archivo et Source Serif 4, licence SIL Open Font License.
