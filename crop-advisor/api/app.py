"""API Flask de l'assistant agricole « Quelle culture planter ? ».

Lancement :  python api/app.py   puis ouvrir http://127.0.0.1:5050

Routes :
  GET  /               -> application web (dossier web/)
  GET  /api/sante      -> état de l'API et du modèle
  GET  /api/cultures   -> informations sur les 22 cultures
  POST /api/predire    -> recommandation de culture (voir docs/API.md)
  GET  /api/gouvernorats -> climat moyen 1991-2020 des 24 gouvernorats
  POST /api/carte      -> probabilité d'une culture dans chaque gouvernorat
"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

try:  # lancé avec « python api/app.py »
    from cultures import CULTURES, LIBELLES, UNITES, VARIABLES
except ImportError:  # importé comme module « api.app » (tests)
    from api.cultures import CULTURES, LIBELLES, UNITES, VARIABLES

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_WEB = RACINE / "web"

# Chargement du modèle une seule fois, au démarrage.
# joblib utilise pickle : on ne charge que notre propre fichier, produit par le notebook.
PAQUET = joblib.load(RACINE / "models" / "modele_cultures.joblib")
MODELE = PAQUET["modele"]
ORDRE_VARIABLES = PAQUET["variables"]  # ordre des colonnes utilisé à l'entraînement

# Normales climatiques des 24 gouvernorats (préparées par scripts/normales_climat.py)
FICHIER_GOUVERNORATS = Path(__file__).resolve().parent / "gouvernorats.json"
GOUVERNORATS = json.loads(FICHIER_GOUVERNORATS.read_text(encoding="utf-8"))

# En dessous de cette probabilité, la culture proposée ne correspond pas vraiment au sol
SEUIL_ADEQUATION = 0.10

# Valeurs physiquement impossibles -> erreur 400
LIMITES_PHYSIQUES = {
    "N": (0, 400), "P": (0, 400), "K": (0, 400),
    "temperature": (-20, 60), "humidity": (0, 100), "ph": (0, 14), "rainfall": (0, 3000),
}

app = Flask(__name__, static_folder=None)
app.json.ensure_ascii = False  # accents lisibles dans les réponses JSON
CORS(app)  # autorise une page web ouverte depuis un autre domaine/port


def lire_entrees(donnees, variables=None):
    """Vérifie le JSON reçu. Renvoie (valeurs, erreurs).
    variables : liste des variables à lire (par défaut les 7)."""
    valeurs, erreurs = {}, {}
    for var_dataset, champ in VARIABLES.items():
        if variables is not None and var_dataset not in variables:
            continue
        brut = donnees.get(champ)
        if brut is None or brut == "":
            erreurs[champ] = "champ obligatoire"
            continue
        try:
            valeur = float(brut)
        except (TypeError, ValueError):
            erreurs[champ] = "doit être un nombre"
            continue
        if isinstance(brut, bool) or not np.isfinite(valeur):
            erreurs[champ] = "doit être un nombre"
            continue
        mini, maxi = LIMITES_PHYSIQUES[var_dataset]
        if not mini <= valeur <= maxi:
            erreurs[champ] = f"doit être compris entre {mini} et {maxi}"
            continue
        valeurs[var_dataset] = valeur
    return valeurs, erreurs


def fiche_culture(code, probabilite=None):
    """Informations d'une culture, prêtes à être envoyées au client."""
    fiche = dict(CULTURES[code])
    if probabilite is not None:
        fiche["probabilite"] = round(float(probabilite), 4)
    return fiche


def nombre(x):
    """Affiche un nombre à la française : 202.9 -> 202,9"""
    return f"{x:g}".replace(".", ",")


def conseils_sol(code, valeurs):
    """Compare chaque valeur saisie au profil moyen de la culture dans les données
    d'entraînement (moyenne ± 1,5 écart-type) et génère des conseils."""
    nom = CULTURES[code]["nom"]
    moyennes, ecarts = PAQUET["moyennes"][code], PAQUET["ecarts_types"][code]
    conseils = []
    for var in ORDRE_VARIABLES:
        valeur, moy, ecart = valeurs[var], moyennes[var], max(ecarts[var], 1e-6)
        if abs(valeur - moy) <= 1.5 * ecart:
            continue
        bas = valeur < moy
        feminin = var in ("temperature", "humidity", "rainfall")  # la température, l'humidité, la pluie
        sens = ("basse" if feminin else "bas") if bas else ("élevée" if feminin else "élevé")
        unite = UNITES[var]
        texte = (f"{LIBELLES[var]} {sens} pour : {nom.lower()} ({nombre(valeur)}{unite} contre "
                 f"{moy:.0f}{unite} en moyenne)")
        if var in ("N", "P", "K"):
            texte += " : apport d'engrais conseillé." if bas else " : réduire les apports d'engrais."
        elif var == "rainfall":
            texte += " : prévoir une irrigation d'appoint." if bas else " : veiller au drainage du sol."
        elif var == "ph":
            texte += (" : un amendement calcaire peut remonter le pH." if bas
                      else " : un apport de matière organique peut l'abaisser.")
        else:
            texte += "."
        conseils.append(texte)
    if not conseils:
        conseils.append(f"Votre sol et votre climat correspondent bien au profil de : {nom.lower()}.")
    return conseils


def avertissements_domaine(valeurs):
    """Signale les valeurs en dehors de celles vues pendant l'entraînement."""
    messages = []
    for var in ORDRE_VARIABLES:
        mini, maxi = PAQUET["min"][var], PAQUET["max"][var]
        if not mini <= valeurs[var] <= maxi:
            messages.append(f"{LIBELLES[var]} = {nombre(valeurs[var])}{UNITES[var]} est en dehors des données "
                            f"d'entraînement ({nombre(round(mini, 1))} à {nombre(round(maxi, 1))}) : "
                            f"la recommandation est moins fiable.")
    return messages


@app.get("/api/sante")
def sante():
    return jsonify({"statut": "ok", "modele": PAQUET["infos"]["nom"],
                    "version_sklearn": PAQUET["infos"]["version_sklearn"],
                    "nombre_cultures": len(PAQUET["classes"])})


@app.get("/api/cultures")
def cultures():
    return jsonify([fiche_culture(code) for code in PAQUET["classes"]])


@app.post("/api/predire")
def predire():
    donnees = request.get_json(silent=True)
    if not isinstance(donnees, dict):
        return jsonify({"erreur": "Le corps de la requête doit être un objet JSON."}), 400

    valeurs, erreurs = lire_entrees(donnees)
    if erreurs:
        return jsonify({"erreur": "Données invalides.", "details": erreurs}), 400

    # Prédiction : une ligne avec les colonnes dans l'ordre de l'entraînement
    ligne = pd.DataFrame([[valeurs[v] for v in ORDRE_VARIABLES]], columns=ORDRE_VARIABLES)
    probas = MODELE.predict_proba(ligne)[0]
    classement = [PAQUET["classes"][i] for i in np.argsort(probas)[::-1]]
    proba_de = dict(zip(PAQUET["classes"], probas))
    meilleure_globale = classement[0]  # meilleure culture sans filtre

    filtre_tunisie = bool(donnees.get("filtre_tunisie", False))
    if filtre_tunisie:
        classement = [c for c in classement if CULTURES[c]["tunisie"]]

    meilleure = classement[0]
    reponse = {
        "recommandation": fiche_culture(meilleure, proba_de[meilleure]),
        "top3": [fiche_culture(c, proba_de[c]) for c in classement[:3]],
        "conseils_sol": conseils_sol(meilleure, valeurs),
        "avertissements": avertissements_domaine(valeurs),
        "filtre_tunisie": filtre_tunisie,
        # True si même la meilleure culture proposée a une probabilité très faible
        "adequation_faible": bool(proba_de[meilleure] < SEUIL_ADEQUATION),
    }
    if meilleure != meilleure_globale:
        reponse["note"] = (f"Sans le filtre, le modèle recommanderait : "
                           f"{CULTURES[meilleure_globale]['nom'].lower()} "
                           f"({proba_de[meilleure_globale] * 100:.0f} %).")
        if reponse["adequation_faible"]:
            reponse["note"] = ("Aucune culture présente en Tunisie ne correspond à ce sol. "
                               + reponse["note"])
    return jsonify(reponse)


@app.get("/api/gouvernorats")
def gouvernorats():
    return jsonify(GOUVERNORATS)


@app.post("/api/carte")
def carte():
    """Pour un sol donné (N, P, K, pH), calcule dans chaque gouvernorat la probabilité
    de la culture demandée, en utilisant le climat moyen du gouvernorat."""
    donnees = request.get_json(silent=True)
    if not isinstance(donnees, dict):
        return jsonify({"erreur": "Le corps de la requête doit être un objet JSON."}), 400

    valeurs, erreurs = lire_entrees(donnees, ["N", "P", "K", "ph"])
    culture = donnees.get("culture")
    if culture not in PAQUET["classes"]:
        erreurs["culture"] = "culture inconnue (voir GET /api/cultures, champ code)"
    if erreurs:
        return jsonify({"erreur": "Données invalides.", "details": erreurs}), 400

    # Une ligne par gouvernorat : le sol saisi + le climat du gouvernorat
    lignes = pd.DataFrame([
        {**valeurs, "temperature": g["temperature"], "humidity": g["humidite"], "rainfall": g["pluie"]}
        for g in GOUVERNORATS["gouvernorats"]
    ])[ORDRE_VARIABLES]
    probas = MODELE.predict_proba(lignes)
    indice = PAQUET["classes"].index(culture)
    filtre_tunisie = bool(donnees.get("filtre_tunisie", False))

    resultats = []
    for g, p in zip(GOUVERNORATS["gouvernorats"], probas):
        classement = [PAQUET["classes"][i] for i in np.argsort(p)[::-1]]
        if filtre_tunisie:
            classement = [c for c in classement if CULTURES[c]["tunisie"]]
        meilleure = classement[0]
        resultats.append({
            "code": g["code"], "nom": g["nom"],
            "probabilite": round(float(p[indice]), 4),
            "meilleure": {"code": meilleure, "nom": CULTURES[meilleure]["nom"],
                          "probabilite": round(float(p[PAQUET["classes"].index(meilleure)]), 4)},
        })
    return jsonify({"culture": fiche_culture(culture), "filtre_tunisie": filtre_tunisie,
                    "gouvernorats": resultats})


# --- Application web (fichiers statiques du dossier web/) ---
@app.get("/")
def accueil():
    return send_from_directory(DOSSIER_WEB, "index.html")


@app.get("/<path:fichier>")
def fichiers_web(fichier):
    return send_from_directory(DOSSIER_WEB, fichier)


if __name__ == "__main__":
    print("Application disponible sur http://127.0.0.1:5050")
    app.run(host="127.0.0.1", port=5050, debug=False)
