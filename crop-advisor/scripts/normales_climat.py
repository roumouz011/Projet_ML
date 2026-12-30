"""Télécharge les normales climatiques 1991-2020 des 24 chefs-lieux de gouvernorat.

Source : réanalyse ERA5 via l'API d'archives d'Open-Meteo (https://open-meteo.com,
données sous licence CC BY 4.0). Pour chaque chef-lieu on récupère les valeurs
journalières 1991-2020 puis on calcule :
  - temperature : moyenne annuelle de la température à 2 m (°C)
  - humidite    : moyenne annuelle de l'humidité relative à 2 m (%)
  - pluie_annuelle : cumul annuel moyen des précipitations (mm)
  - pluie : pluie_annuelle / 12, soit une moyenne mensuelle (mm), car les valeurs
            de pluie du jeu de données (riz ~236 mm) correspondent à une échelle
            mensuelle et non annuelle.

Usage : python scripts/normales_climat.py  (écrit api/gouvernorats.json)
Le script ne sert qu'à préparer les données : l'application n'a pas besoin d'internet.
"""
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "api" / "gouvernorats.json"

# Code ISO 3166-2, nom, chef-lieu, latitude, longitude du chef-lieu
CHEFS_LIEUX = [
    ("TN-11", "Tunis", "Tunis", 36.806, 10.181),
    ("TN-12", "Ariana", "Ariana", 36.866, 10.164),
    ("TN-13", "Ben Arous", "Ben Arous", 36.754, 10.231),
    ("TN-14", "Manouba", "La Manouba", 36.808, 10.097),
    ("TN-21", "Nabeul", "Nabeul", 36.451, 10.735),
    ("TN-22", "Zaghouan", "Zaghouan", 36.402, 10.142),
    ("TN-23", "Bizerte", "Bizerte", 37.274, 9.873),
    ("TN-31", "Béja", "Béja", 36.725, 9.182),
    ("TN-32", "Jendouba", "Jendouba", 36.501, 8.780),
    ("TN-33", "Le Kef", "Le Kef", 36.174, 8.704),
    ("TN-34", "Siliana", "Siliana", 36.085, 9.371),
    ("TN-41", "Kairouan", "Kairouan", 35.678, 10.096),
    ("TN-42", "Kasserine", "Kasserine", 35.167, 8.836),
    ("TN-43", "Sidi Bouzid", "Sidi Bouzid", 35.038, 9.485),
    ("TN-51", "Sousse", "Sousse", 35.825, 10.636),
    ("TN-52", "Monastir", "Monastir", 35.778, 10.826),
    ("TN-53", "Mahdia", "Mahdia", 35.504, 11.062),
    ("TN-61", "Sfax", "Sfax", 34.740, 10.760),
    ("TN-71", "Gafsa", "Gafsa", 34.425, 8.784),
    ("TN-72", "Tozeur", "Tozeur", 33.920, 8.134),
    ("TN-73", "Kébili", "Kébili", 33.705, 8.969),
    ("TN-81", "Gabès", "Gabès", 33.881, 10.098),
    ("TN-82", "Médenine", "Médenine", 33.354, 10.505),
    ("TN-83", "Tataouine", "Tataouine", 32.929, 10.451),
]

URL = (
    "https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}"
    "&start_date=1991-01-01&end_date=2020-12-31"
    "&daily=temperature_2m_mean,relative_humidity_2m_mean,precipitation_sum"
    "&timezone=Africa%2FTunis"
)


def telecharger(lat, lon):
    for essai in range(8):
        try:
            with urllib.request.urlopen(URL.format(lat=lat, lon=lon), timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                attente = 65 * (essai + 1)
                print(f"  limite de débit, nouvelle tentative dans {attente} s")
                time.sleep(attente)
                continue
            raise
    raise RuntimeError("trop de tentatives")


def moyenne(valeurs):
    valeurs = [v for v in valeurs if v is not None]
    return sum(valeurs) / len(valeurs)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    resultats = {}
    if SORTIE.exists():  # reprise si le script a été interrompu
        for g in json.loads(SORTIE.read_text(encoding="utf-8"))["gouvernorats"]:
            resultats[g["code"]] = g
    for code, nom, chef_lieu, lat, lon in CHEFS_LIEUX:
        if code in resultats:
            continue
        print(f"{nom} ({lat}, {lon})")
        d = telecharger(lat, lon)["daily"]
        cumul_total = sum(v for v in d["precipitation_sum"] if v is not None)
        annees = 30
        pluie_annuelle = cumul_total / annees
        resultats[code] = {
            "code": code,
            "nom": nom,
            "chef_lieu": chef_lieu,
            "lat": lat,
            "lon": lon,
            "temperature": round(moyenne(d["temperature_2m_mean"]), 1),
            "humidite": round(moyenne(d["relative_humidity_2m_mean"]), 1),
            "pluie_annuelle": round(pluie_annuelle),
            "pluie": round(pluie_annuelle / 12, 1),
        }
        ecrire(resultats)
        time.sleep(20)
    ecrire(resultats)
    print("OK", len(resultats), "gouvernorats")


def ecrire(resultats):
    ordre = [c[0] for c in CHEFS_LIEUX]
    donnees = {
        "source": "Réanalyse ERA5 (ECMWF/Copernicus) via l'API d'archives Open-Meteo, CC BY 4.0",
        "periode": "1991-2020",
        "point": "coordonnées du chef-lieu de chaque gouvernorat",
        "note_pluie": "pluie = cumul annuel moyen / 12 (moyenne mensuelle), même échelle que le jeu de données",
        "gouvernorats": [resultats[c] for c in ordre if c in resultats],
    }
    SORTIE.write_text(json.dumps(donnees, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
