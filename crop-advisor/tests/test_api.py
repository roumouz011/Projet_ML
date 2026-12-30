"""Tests automatiques de l'API (lancer avec : python -m pytest tests)."""
import pytest

from api.app import app
from api.cultures import CULTURES

# Première ligne du dataset : un sol de riz
SOL_RIZ = {"N": 90, "P": 42, "K": 43, "temperature": 20.88, "humidite": 82.0, "ph": 6.5, "pluie": 202.94}


@pytest.fixture
def client():
    return app.test_client()


def test_sante(client):
    reponse = client.get("/api/sante")
    assert reponse.status_code == 200
    assert reponse.get_json()["statut"] == "ok"


def test_liste_des_cultures(client):
    cultures = client.get("/api/cultures").get_json()
    assert len(cultures) == 22
    assert {"code", "nom", "eau", "tunisie", "image", "conseil"} <= set(cultures[0])


def test_prediction_sol_de_riz(client):
    donnees = client.post("/api/predire", json=SOL_RIZ).get_json()
    assert donnees["recommandation"]["code"] == "rice"
    assert len(donnees["top3"]) == 3
    probas = [c["probabilite"] for c in donnees["top3"]]
    assert probas == sorted(probas, reverse=True)
    assert donnees["conseils_sol"]
    assert donnees["avertissements"] == []


def test_champ_manquant(client):
    incomplet = {k: v for k, v in SOL_RIZ.items() if k != "ph"}
    reponse = client.post("/api/predire", json=incomplet)
    assert reponse.status_code == 400
    assert "ph" in reponse.get_json()["details"]


def test_valeur_impossible(client):
    reponse = client.post("/api/predire", json={**SOL_RIZ, "ph": 15})
    assert reponse.status_code == 400


def test_texte_au_lieu_d_un_nombre(client):
    reponse = client.post("/api/predire", json={**SOL_RIZ, "N": "beaucoup"})
    assert reponse.status_code == 400


def test_corps_non_json(client):
    reponse = client.post("/api/predire", data="pas du json")
    assert reponse.status_code == 400


def test_valeur_hors_donnees_d_entrainement(client):
    donnees = client.post("/api/predire", json={**SOL_RIZ, "temperature": 50}).get_json()
    assert any("Température" in a for a in donnees["avertissements"])


def test_filtre_tunisie(client):
    donnees = client.post("/api/predire", json={**SOL_RIZ, "filtre_tunisie": True}).get_json()
    assert all(CULTURES[c["code"]]["tunisie"] for c in donnees["top3"])
    assert "note" in donnees  # le riz n'est pas cultivé en Tunisie


def test_gouvernorats(client):
    donnees = client.get("/api/gouvernorats").get_json()
    gouv = donnees["gouvernorats"]
    assert len(gouv) == 24
    for g in gouv:
        assert {"code", "nom", "temperature", "humidite", "pluie"} <= set(g)
        assert 0 <= g["humidite"] <= 100


def test_carte_donne_une_probabilite_par_gouvernorat(client):
    sol = {"N": 90, "P": 42, "K": 43, "ph": 6.5, "culture": "rice"}
    donnees = client.post("/api/carte", json=sol).get_json()
    assert donnees["culture"]["code"] == "rice"
    assert len(donnees["gouvernorats"]) == 24
    for g in donnees["gouvernorats"]:
        assert 0 <= g["probabilite"] <= 1
        assert g["meilleure"]["code"] in CULTURES


def test_carte_culture_inconnue(client):
    reponse = client.post("/api/carte", json={"N": 90, "P": 42, "K": 43, "ph": 6.5, "culture": "ble"})
    assert reponse.status_code == 400
    assert "culture" in reponse.get_json()["details"]


def test_carte_avec_filtre_tunisie(client):
    sol = {"N": 90, "P": 42, "K": 43, "ph": 6.5, "culture": "rice", "filtre_tunisie": True}
    donnees = client.post("/api/carte", json=sol).get_json()
    assert all(CULTURES[g["meilleure"]["code"]]["tunisie"] for g in donnees["gouvernorats"])
