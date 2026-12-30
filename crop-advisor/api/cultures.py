"""Informations affichées pour chacune des 22 cultures du jeu de données.

Les clés sont les étiquettes du dataset Kaggle (colonne `label`).
- latin      : nom scientifique (botanique)
- nom        : nom français affiché dans l'application
- eau        : besoin en eau général de la culture (faible / moyen / élevé),
               d'après les connaissances agronomiques courantes (pas d'après le modèle)
- tunisie    : True si la culture est cultivée en Tunisie
- regions    : principales régions tunisiennes de production (seulement quand une
               source publique le confirme, voir le rapport, annexe B)
- conseil    : un conseil court pour l'agriculteur
- image      : nom du fichier photo dans web/images/
"""

CULTURES = {
    "rice": {
        "latin": "Oryza sativa", "nom": "Riz", "eau": "élevé", "tunisie": False, "regions": "",
        "conseil": "Culture inondée, très gourmande en eau : à éviter en zone de sécheresse.",
    },
    "maize": {
        "latin": "Zea mays", "nom": "Maïs", "eau": "moyen", "tunisie": True, "regions": "",
        "conseil": "Semis au printemps ; irrigation nécessaire en été, surtout pendant la floraison.",
    },
    "chickpea": {
        "latin": "Cicer arietinum", "nom": "Pois chiche", "eau": "faible", "tunisie": True, "regions": "",
        "conseil": "Culture d'hiver peu exigeante en eau ; la Tunisie en importe beaucoup, "
                   "produire localement renforce la sécurité alimentaire.",
    },
    "kidneybeans": {
        "latin": "Phaseolus vulgaris", "nom": "Haricot rouge", "eau": "moyen", "tunisie": False, "regions": "",
        "conseil": "Sol bien drainé indispensable : la plante supporte mal l'excès d'eau.",
    },
    "pigeonpeas": {
        "latin": "Cajanus cajan", "nom": "Pois d'Angole", "eau": "faible", "tunisie": False, "regions": "",
        "conseil": "Légumineuse tropicale résistante à la sécheresse ; enrichit le sol en azote.",
    },
    "mothbeans": {
        "latin": "Vigna aconitifolia", "nom": "Haricot papillon", "eau": "faible", "tunisie": False, "regions": "",
        "conseil": "Très tolérant à la chaleur et au manque d'eau ; adapté aux sols sableux.",
    },
    "mungbean": {
        "latin": "Vigna radiata", "nom": "Haricot mungo", "eau": "faible", "tunisie": False, "regions": "",
        "conseil": "Cycle court (2 à 3 mois) ; bonne culture entre deux cultures principales.",
    },
    "blackgram": {
        "latin": "Vigna mungo", "nom": "Haricot urd", "eau": "moyen", "tunisie": False, "regions": "",
        "conseil": "Légumineuse à cycle court ; améliore la fertilité du sol en azote.",
    },
    "lentil": {
        "latin": "Lens culinaris", "nom": "Lentille", "eau": "faible", "tunisie": True, "regions": "",
        "conseil": "Culture d'hiver pluviale peu exigeante en eau ; fixe l'azote, "
                   "bon précédent avant une céréale.",
    },
    "pomegranate": {
        "latin": "Punica granatum", "nom": "Grenade", "eau": "faible", "tunisie": True,
        "regions": "Gabès, Béja (Testour), Nabeul, Kairouan",
        "conseil": "Arbre tolérant à la sécheresse ; une irrigation régulière limite "
                   "l'éclatement des fruits.",
    },
    "banana": {
        "latin": "Musa spp.", "nom": "Banane", "eau": "élevé", "tunisie": False, "regions": "",
        "conseil": "Climat chaud et humide, besoins en eau très élevés toute l'année.",
    },
    "mango": {
        "latin": "Mangifera indica", "nom": "Mangue", "eau": "moyen", "tunisie": False, "regions": "",
        "conseil": "Climat tropical ; une saison sèche avant la floraison favorise la fructification.",
    },
    "grapes": {
        "latin": "Vitis vinifera", "nom": "Raisin", "eau": "moyen", "tunisie": True, "regions": "",
        "conseil": "Vigne assez tolérante à la sécheresse ; surveiller les maladies "
                   "fongiques par temps humide.",
    },
    "watermelon": {
        "latin": "Citrullus lanatus", "nom": "Pastèque", "eau": "moyen", "tunisie": True, "regions": "Sidi Bouzid",
        "conseil": "Culture d'été sur sol léger ; le goutte-à-goutte économise l'eau.",
    },
    "muskmelon": {
        "latin": "Cucumis melo", "nom": "Melon", "eau": "moyen", "tunisie": True, "regions": "Sidi Bouzid",
        "conseil": "Culture d'été ; réduire l'irrigation à l'approche de la récolte "
                   "améliore le goût.",
    },
    "apple": {
        "latin": "Malus domestica", "nom": "Pomme", "eau": "moyen", "tunisie": True, "regions": "Kasserine",
        "conseil": "Besoin d'heures de froid en hiver ; adaptée aux zones d'altitude.",
    },
    "orange": {
        "latin": "Citrus sinensis", "nom": "Orange", "eau": "élevé", "tunisie": True, "regions": "Cap Bon (Nabeul)",
        "conseil": "Agrumes irrigués toute l'année : le goutte-à-goutte est fortement conseillé.",
    },
    "papaya": {
        "latin": "Carica papaya", "nom": "Papaye", "eau": "élevé", "tunisie": False, "regions": "",
        "conseil": "Plante tropicale sensible au froid et au gel.",
    },
    "coconut": {
        "latin": "Cocos nucifera", "nom": "Noix de coco", "eau": "élevé", "tunisie": False, "regions": "",
        "conseil": "Palmier tropical des zones côtières chaudes et humides.",
    },
    "cotton": {
        "latin": "Gossypium spp.", "nom": "Coton", "eau": "élevé", "tunisie": False, "regions": "",
        "conseil": "Longue saison chaude nécessaire ; besoins en eau importants.",
    },
    "jute": {
        "latin": "Corchorus spp.", "nom": "Jute", "eau": "élevé", "tunisie": False, "regions": "",
        "conseil": "Fibre textile des climats chauds et très humides.",
    },
    "coffee": {
        "latin": "Coffea arabica", "nom": "Café", "eau": "moyen", "tunisie": False, "regions": "",
        "conseil": "Préfère l'altitude, l'ombrage et un sol légèrement acide.",
    },
}

# Chaque culture a une photo du même nom dans web/images/ (ex. rice.jpg)
for code, info in CULTURES.items():
    info["code"] = code
    info["image"] = f"images/{code}.jpg"

# Noms des 7 variables d'entrée : nom dans le dataset -> nom dans l'API
VARIABLES = {
    "N": "N",
    "P": "P",
    "K": "K",
    "temperature": "temperature",
    "humidity": "humidite",
    "ph": "ph",
    "rainfall": "pluie",
}

# Libellés lisibles pour les conseils
LIBELLES = {
    "N": "Azote (N)",
    "P": "Phosphore (P)",
    "K": "Potassium (K)",
    "temperature": "Température",
    "humidity": "Humidité",
    "ph": "pH",
    "rainfall": "Pluie",
}

UNITES = {"N": "", "P": "", "K": "", "temperature": " °C", "humidity": " %", "ph": "", "rainfall": " mm"}
