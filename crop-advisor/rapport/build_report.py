"""Génère le rapport du mini-projet (Word .docx, puis PDF si Microsoft Word est installé).

Usage : python rapport/build_report.py
Les chiffres viennent du modèle sauvegardé, du jeu de données et de reports/metrics.json :
relancer le notebook puis ce script suffit à mettre le rapport à jour.
"""
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import GaussianNB

RACINE = Path(__file__).resolve().parent.parent
sys.path.append(str(RACINE))
from api.cultures import CULTURES, LIBELLES  # noqa: E402

FIG = RACINE / "reports" / "figures"
SORTIE_DOCX = RACINE / "rapport" / "Rapport_MiniProjet_ML.docx"
SORTIE_PDF = RACINE / "rapport" / "Rapport_MiniProjet_ML.pdf"
VERT = RGBColor(0x2F, 0x52, 0x2B)

# ---------------------------------------------------------------- données
metriques = json.loads((RACINE / "reports" / "metrics.json").read_text(encoding="utf-8"))
# Fichier produit par notre propre notebook (joblib utilise pickle : ne charger que ses propres fichiers)
paquet = joblib.load(RACINE / "models" / "modele_cultures.joblib")
modele = paquet["modele"]
variables = paquet["variables"]
df = pd.read_csv(RACINE / "data" / "Crop_recommendation.csv")
X, y = df[variables], df["label"]
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)
y_pred = modele.predict(X_test)
proba = modele.predict_proba(X_test)
rapport_classes = classification_report(y_test, y_pred, output_dict=True)
par_classe = pd.DataFrame({c: rapport_classes[c] for c in modele.classes_}).T
erreurs = [(CULTURES[a]["nom"], CULTURES[b]["nom"]) for a, b in zip(y_test, y_pred) if a != b]
importance = pd.Series(modele.feature_importances_, index=variables).sort_values(ascending=False)

nb = GaussianNB().fit(X_train, y_train)
profils = pd.DataFrame([[40, 50, 40, 22, 60, 7.0, 50], [30, 30, 30, 32, 40, 7.5, 30],
                        [60, 60, 60, 18, 85, 6.5, 150], [120, 20, 150, 15, 30, 5.0, 250]],
                       columns=variables,
                       index=["Sol moyen", "Sol sec et chaud", "Sol frais et humide", "Profil incohérent"])


def top3(m, ligne):
    p = m.predict_proba(ligne.to_frame().T)[0]
    return ", ".join(f"{CULTURES[m.classes_[i]]['nom']} {p[i]:.0%}".replace("%", " %")
                     for i in np.argsort(p)[::-1][:3])


def pct(x, d=1):
    return f"{x * 100:.{d}f} %".replace(".", ",")


def num(x, d=4):
    return f"{x:.{d}f}".replace(".", ",")


T = metriques["test"]
CV = {r["Modèle"]: r for r in metriques["comparaison_cv"]}

# ---------------------------------------------------------------- mise en forme
doc = Document()
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21)
sec.left_margin = sec.right_margin = Cm(2.3)
sec.top_margin = sec.bottom_margin = Cm(2.2)

styles = doc.styles
styles["Normal"].font.name = "Calibri"
styles["Normal"].font.size = Pt(11)
styles["Normal"].paragraph_format.space_after = Pt(6)
styles["Normal"].paragraph_format.line_spacing = 1.15
for nom, taille in [("Heading 1", 16), ("Heading 2", 13), ("Heading 3", 11.5)]:
    s = styles[nom]
    s.font.name = "Cambria"
    s.font.size = Pt(taille)
    s.font.bold = True
    s.font.color.rgb = VERT
    s.element.rPr.rFonts.set(qn("w:asciiTheme"), "")
    s.element.rPr.rFonts.set(qn("w:hAnsiTheme"), "")
    s.paragraph_format.space_before = Pt(14 if nom == "Heading 1" else 10)
    s.paragraph_format.space_after = Pt(6)
    s.paragraph_format.keep_with_next = True

numero_figure = [0]
numero_tableau = [0]


def titre(texte, niveau=1):
    return doc.add_heading(texte, level=niveau)


def para(texte="", gras_debut=None, italique=False, align=None):
    p = doc.add_paragraph()
    if gras_debut:
        p.add_run(gras_debut).bold = True
    r = p.add_run(texte)
    r.italic = italique
    if align:
        p.alignment = align
    return p


def puces(lignes, style="List Bullet"):
    for ligne in lignes:
        p = doc.add_paragraph(style=style)
        if isinstance(ligne, tuple):
            p.add_run(ligne[0]).bold = True
            p.add_run(ligne[1])
        else:
            p.add_run(ligne)


def legende(texte, prefixe):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"{prefixe} : {texte}")
    r.italic = True
    r.font.size = Pt(9.5)
    r.font.color.rgb = RGBColor(0x55, 0x63, 0x5A)
    p.paragraph_format.space_after = Pt(10)


def figure(fichier, texte, largeur=15.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(FIG / fichier), width=Cm(largeur))
    numero_figure[0] += 1
    legende(texte, f"Figure {numero_figure[0]}")


def ombrer(cellule, couleur):
    tcPr = cellule._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), couleur)
    tcPr.append(shd)


def tableau(entetes, lignes, texte=None, largeurs=None, taille=9.5):
    if texte:
        numero_tableau[0] += 1
        p = doc.add_paragraph()
        p.paragraph_format.keep_with_next = True
        r = p.add_run(f"Tableau {numero_tableau[0]} : {texte}")
        r.italic = True
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(0x55, 0x63, 0x5A)
    t = doc.add_table(rows=1, cols=len(entetes))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, e in enumerate(entetes):
        c = t.rows[0].cells[i]
        c.text = ""
        run = c.paragraphs[0].add_run(e)
        run.bold = True
        run.font.size = Pt(taille)
        ombrer(c, "E3ECDF")
    for ligne in lignes:
        cells = t.add_row().cells
        for i, v in enumerate(ligne):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(v))
            run.font.size = Pt(taille)
    # garder le tableau sur une seule page (petits tableaux)
    for row in t.rows[:-1]:
        for cell in row.cells:
            for par in cell.paragraphs:
                par.paragraph_format.keep_with_next = True
    if largeurs:
        for row in t.rows:
            for i, w in enumerate(largeurs):
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def code(texte):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.4)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.keep_together = True
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), "F2F4EF")
    pPr.append(shd)
    r = p.add_run(texte)
    r.font.name = "Consolas"
    r.font.size = Pt(8.5)
    return p


def saut_page():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def numeros_de_page(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    for typ, txt in [("begin", None), (None, "PAGE"), ("end", None)]:
        if typ:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), typ)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = txt
        run._r.append(el)
    run.font.size = Pt(9)


# ---------------------------------------------------------------- page de garde
entete = doc.add_table(rows=1, cols=3)
entete.alignment = WD_TABLE_ALIGNMENT.CENTER
gauche, milieu, droite = entete.rows[0].cells
gauche.text = "Institut Supérieur d'Informatique du Kef\nDépartement d'Informatique"
droite.text = "Filière : L3 Informatique\nAnnée universitaire : 2026-2027"
droite.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
for c in (gauche, droite):
    for r in c.paragraphs[0].runs:
        r.font.size = Pt(10)

for _ in range(5):
    doc.add_paragraph()
p = para("Mini-projet Machine Learning", align=WD_ALIGN_PARAGRAPH.CENTER)
p.runs[0].font.size = Pt(14)
p.runs[0].font.color.rgb = RGBColor(0x55, 0x63, 0x5A)
p = para("Assistant agricole : quelle culture planter ?", align=WD_ALIGN_PARAGRAPH.CENTER)
p.runs[0].font.size = Pt(26)
p.runs[0].bold = True
p.runs[0].font.name = "Cambria"
p.runs[0].font.color.rgb = VERT
p = para("Recommandation de culture par apprentissage automatique, de l'analyse des données "
         "au déploiement d'une API Flask et d'une application web",
         align=WD_ALIGN_PARAGRAPH.CENTER)
p.runs[0].font.size = Pt(12.5)
for _ in range(7):
    doc.add_paragraph()
p = para("Réalisé par : ", align=WD_ALIGN_PARAGRAPH.CENTER)
p.add_run("Maram Ben Jdira").bold = True
p = para("Enseignante : ", align=WD_ALIGN_PARAGRAPH.CENTER)
p.add_run("Mme Raouia Bouabdallah").bold = True
para("Matière : Machine Learning", align=WD_ALIGN_PARAGRAPH.CENTER)

# ---------------------------------------------------------------- sommaire
corps = doc.add_section(WD_SECTION.NEW_PAGE)
corps.footer.is_linked_to_previous = False
numeros_de_page(corps)
p = para("Sommaire")
p.runs[0].font.size = Pt(16)
p.runs[0].bold = True
p.runs[0].font.name = "Cambria"
p.runs[0].font.color.rgb = VERT
run = doc.add_paragraph().add_run()
for typ, txt in [("begin", None), (None, 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None)]:
    if typ:
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), typ)
    else:
        el = OxmlElement("w:instrText")
        el.set(qn("xml:space"), "preserve")
        el.text = txt
    run._r.append(el)
run.add_text("Clic droit puis « Mettre à jour les champs » pour afficher le sommaire.")
fin = OxmlElement("w:fldChar")
fin.set(qn("w:fldCharType"), "end")
run._r.append(fin)
saut_page()

# ---------------------------------------------------------------- 1. Introduction
titre("1. Introduction et objectif du projet")
para("La Tunisie connaît des sécheresses répétées qui pèsent sur l'eau disponible pour l'irrigation "
     "et sur les rendements agricoles. Choisir une culture adaptée à son sol et à son climat devient "
     "une décision encore plus importante : une culture trop gourmande en eau ou mal adaptée au sol "
     "expose l'agriculteur à de fortes pertes. Ce choix repose souvent sur l'habitude ou sur l'avis "
     "d'un conseiller, alors que les analyses de sol et les relevés climatiques contiennent déjà "
     "beaucoup d'information.")
para("L'objectif de ce mini-projet est de construire un système complet de Machine Learning qui, à "
     "partir de sept mesures du sol et du climat, recommande la culture la plus adaptée parmi 22. "
     "Le système couvre toute la chaîne demandée : analyse exploratoire des données, construction et "
     "évaluation d'un modèle, sauvegarde du modèle, API Flask qui le rend utilisable, et application "
     "web qui permet à un utilisateur de saisir ses mesures et de lire la recommandation.")
para("Il s'agit d'une tâche de ", gras_debut=None).add_run(
    "classification supervisée multiclasse").bold = True
doc.paragraphs[-1].add_run(" : la variable à prédire est une catégorie (le nom de la culture), et "
                           "chaque exemple du jeu de données est étiqueté avec la culture adaptée.")
para("L'application affiche la culture recommandée avec une photo, les trois meilleures options "
     "avec leur probabilité, un conseil agronomique, des conseils sur le sol calculés à partir des "
     "données, et une option pour ne proposer que des cultures présentes en Tunisie.")
para("Outils utilisés : Python, Pandas et NumPy (préparation des données), Seaborn et Matplotlib "
     "(visualisation), Scikit-learn (modélisation et évaluation), Joblib (sauvegarde du modèle), "
     "Flask (API), HTML, CSS et JavaScript (application web).")

# ---------------------------------------------------------------- 2. Données
titre("2. Description du jeu de données")
titre("2.1 Source et contenu", 2)
para("Le jeu de données utilisé est le Crop Recommendation Dataset publié sur Kaggle par Atharva "
     "Ingle. Il contient 2 200 observations : chacune décrit un sol et un climat, et indique la "
     "culture adaptée à ces conditions. Les données ont été constituées en Inde ; nous revenons sur "
     "cette limite en section 2.6.")
tableau(["Variable", "Signification", "Type", "Unité"], [
    ["N", "Teneur du sol en azote", "numérique (entier)", "rapport du sol"],
    ["P", "Teneur du sol en phosphore", "numérique (entier)", "rapport du sol"],
    ["K", "Teneur du sol en potassium", "numérique (entier)", "rapport du sol"],
    ["temperature", "Température moyenne", "numérique (réel)", "°C"],
    ["humidity", "Humidité relative de l'air", "numérique (réel)", "%"],
    ["ph", "pH du sol", "numérique (réel)", "0 à 14"],
    ["rainfall", "Pluviométrie", "numérique (réel)", "mm"],
    ["label", "Culture adaptée (variable cible)", "catégorielle, 22 classes", "-"],
], "variables du jeu de données", largeurs=[2.6, 6, 4.2, 3.2])

titre("2.2 Qualité des données", 2)
para("Le jeu de données ne contient aucune valeur manquante et aucune ligne en double : aucun "
     "nettoyage n'a été nécessaire. Les 22 cultures sont représentées par exactement 100 "
     "observations chacune : les classes sont parfaitement équilibrées, ce qui rend l'exactitude "
     "fiable comme métrique et permet une séparation stratifiée des données.")
desc = df[variables].describe().T
tableau(["Variable", "Moyenne", "Écart-type", "Min", "Médiane", "Max"],
        [[LIBELLES[v], num(desc.loc[v, "mean"], 1), num(desc.loc[v, "std"], 1), num(desc.loc[v, "min"], 1),
          num(desc.loc[v, "50%"], 1), num(desc.loc[v, "max"], 1)] for v in variables],
        "statistiques descriptives (2 200 observations)")
para("Les variables ont des échelles très différentes (le pH varie de 3,5 à 9,9, le potassium de 5 "
     "à 205). Les modèles basés sur des distances, comme KNN, devront donc être précédés d'une "
     "standardisation ; les modèles à base d'arbres n'en ont pas besoin.")

titre("2.3 Distribution des variables", 2)
figure("02_distributions.png", "distribution de chaque variable explicative")
puces([
    ("P et K sont bimodales : ", "la plupart des sols ont des valeurs faibles, mais un petit groupe "
     "a des valeurs très élevées (P supérieur à 120, K proche de 200). Ce groupe correspond au "
     "raisin et à la pomme."),
    ("La température et le pH ", "ont une distribution proche d'une loi normale."),
    ("L'humidité ", "est asymétrique : la majorité des observations dépassent 60 %."),
    ("La pluie ", "est étalée vers les fortes valeurs : quelques cultures demandent beaucoup d'eau."),
])

titre("2.4 Corrélations entre variables", 2)
figure("03_correlations.png", "matrice de corrélation de Pearson", largeur=11)
para("La seule corrélation forte est entre le phosphore et le potassium (r = 0,74) : les cultures "
     "qui demandent beaucoup de phosphore demandent aussi beaucoup de potassium. Toutes les autres "
     "corrélations sont faibles (|r| inférieur à 0,25), ce qui signifie que chaque variable apporte "
     "une information différente. La corrélation de Pearson ne mesure toutefois que les relations "
     "linéaires entre variables explicatives ; elle ne dit pas si une variable aide à prédire la "
     "culture. Les graphiques suivants répondent à cette question.")

titre("2.5 Relations entre les variables et la culture", 2)
figure("04_boxplots_par_culture.png", "pluie, humidité et potassium selon la culture")
puces([
    ("Pluie : ", "le riz (environ 236 mm), le jute et la noix de coco demandent le plus d'eau ; le "
     "melon, la pastèque, la lentille et le haricot mungo très peu."),
    ("Humidité : ", "le pois chiche se distingue par un air très sec (environ 17 %), alors que la "
     "noix de coco, la papaye et l'orange dépassent 90 %."),
    ("Potassium : ", "le raisin et la pomme ont des besoins très élevés (environ 200)."),
])
figure("05_profil_moyen_cultures.png", "profil moyen de chaque culture (couleur : écart à la moyenne "
       "générale en écarts-types ; nombres : moyennes réelles)", largeur=12)
para("Cette carte résume le jeu de données : chaque ligne est la signature d'une culture. Aucune "
     "variable seule ne sépare les 22 cultures, mais leur combinaison le fait. Le nuage de points "
     "ci-dessous montre, pour six cultures, des groupes bien séparés dont les frontières ne sont pas "
     "des droites : cela oriente vers des modèles non linéaires.")
figure("06_pairplot.png", "relations entre variables pour six cultures", largeur=13)

titre("2.6 Choix des variables et limites des données", 2)
para("Les sept variables sont conservées : chacune sépare au moins une culture des autres, leurs "
     "corrélations mutuelles sont faibles sauf P et K, et un test (section 3.4) montre que retirer K "
     "dégrade le modèle. Avec 7 variables pour 2 200 observations, le rapport est confortable.")
para("Limites importantes : les données viennent d'Inde. Elles ne contiennent ni blé, ni olivier, ni "
     "palmier dattier, qui sont des cultures majeures en Tunisie. Parmi les 22 cultures, neuf sont "
     "cultivées en Tunisie (orange, grenade, raisin, pastèque, melon, pomme, pois chiche, lentille, "
     "maïs) ; l'application les signale, mais le modèle n'a pas été validé sur des sols tunisiens.")

# ---------------------------------------------------------------- 3. Modélisation
titre("3. Modélisation et justification du modèle choisi")
titre("3.1 Séparation des données", 2)
para("Les données sont séparées en 80 % pour l'apprentissage (1 760 sols) et 20 % pour le test "
     "(440 sols). La séparation est stratifiée : chaque culture garde 80 observations en "
     "apprentissage et 20 en test. La graine aléatoire est fixée (random_state = 42) pour que les "
     "résultats soient reproductibles. Le jeu de test n'est utilisé qu'une fois, pour l'évaluation "
     "finale.")

titre("3.2 Modèles candidats", 2)
para("La cible étant une catégorie, la régression linéaire ou polynomiale ne convient pas : elle "
     "prédit un nombre, pas une classe. Cinq classifieurs ont été comparés :")
tableau(["Modèle", "Principe", "Prétraitement", "Hyperparamètres testés"], [
    ["KNN", "vote des k sols les plus proches", "standardisation", "k de 1 à 25 ; poids uniformes ou selon la distance"],
    ["Arbre de décision", "suite de questions « variable > seuil ? »", "aucun", "profondeur max. ; taille min. des feuilles"],
    ["Forêt aléatoire", "vote de nombreux arbres entraînés sur des échantillons différents", "aucun",
     "nombre d'arbres (100, 300) ; profondeur max. ; taille min. des feuilles"],
    ["Naive Bayes gaussien", "théorème de Bayes, une loi normale par variable et par classe", "aucun", "aucun"],
    ["Régression logistique", "modèle linéaire donnant une probabilité par classe", "standardisation",
     "régularisation C (0,1 à 100)"],
], "modèles comparés", largeurs=[3.2, 5, 2.8, 5.4], taille=9)
para("Pour chaque modèle, les hyperparamètres ont été choisis par recherche sur grille (GridSearchCV) "
     "avec une validation croisée stratifiée à 5 plis, uniquement sur l'ensemble d'apprentissage. "
     "Une règle de choix a été fixée avant de regarder les résultats : le meilleur F1-macro en "
     "validation croisée ; si deux modèles sont à moins de 0,5 point, le plus faible log-loss "
     "l'emporte, car l'application affiche des probabilités et leur qualité compte.")

titre("3.3 Comparaison et choix du modèle", 2)
tableau(["Modèle", "Exactitude (CV)", "F1-macro (CV)", "Log-loss (CV)"],
        [[r["Modèle"], pct(r["Exactitude (CV)"], 2), pct(r["F1-macro (CV)"], 2), num(r["Log-loss (CV)"], 3)]
         for r in metriques["comparaison_cv"]],
        "résultats en validation croisée à 5 plis (ensemble d'apprentissage)")
figure("07_comparaison_modeles.png", "F1-macro en validation croisée", largeur=12)
para("Tous les modèles dépassent 96 %, ce qui confirme que les cultures sont bien séparées dans les "
     f"données. La forêt aléatoire ({pct(CV['Forêt aléatoire']['F1-macro (CV)'], 2)}) et le Naive Bayes "
     f"({pct(CV['Naive Bayes']['F1-macro (CV)'], 2)}) sont en tête, à moins de 0,1 point l'un de "
     "l'autre. Selon la règle fixée, le Naive Bayes l'emporterait grâce à son log-loss plus faible.")
para("Ce log-loss est cependant calculé sur des sols qui ressemblent aux données d'entraînement, alors "
     "qu'un agriculteur peut saisir n'importe quelles valeurs. Avant de choisir, les deux meilleurs "
     "modèles ont été testés sur quatre profils inventés qui ne ressemblent à aucune culture du "
     "jeu de données :")
tableau(["Profil saisi", "Forêt aléatoire (top 3)", "Naive Bayes (top 3)"],
        [[i, top3(modele, profils.loc[i]), top3(nb, profils.loc[i])] for i in profils.index],
        "comportement des deux meilleurs modèles sur des sols hors du jeu de données",
        largeurs=[3.4, 6.6, 6.6], taille=8.5)
para("Le Naive Bayes est sûr à presque 100 % même pour un profil incohérent, ce qui serait trompeur "
     "pour un agriculteur. Cette sur-confiance vient de son hypothèse d'indépendance des variables "
     "et de ses lois normales très étroites. La forêt aléatoire, elle, répartit sa probabilité entre "
     "plusieurs cultures quand le sol ne ressemble à rien de connu : elle exprime son incertitude.")
p = para("Choix final : ")
p.runs[0].bold = True
p.add_run("la forêt aléatoire (Random Forest). ").bold = True
p.add_run("Ses scores sont pratiquement identiques à ceux du Naive Bayes, ses probabilités sont plus "
          "honnêtes hors des données connues, et elle indique l'importance de chaque variable. "
          "L'application affichant un top 3 avec des probabilités, ce critère est déterminant.")

titre("3.4 Faut-il garder le potassium ?", 2)
para("P et K étant corrélés à 0,74, nous avons vérifié si K était redondant. En validation croisée, "
     "la forêt aléatoire obtient un F1-macro de 99,43 % avec les 7 variables et de 98,92 % sans K. "
     "Retirer K dégrade le modèle : malgré sa corrélation avec P, le potassium aide à distinguer "
     "certaines cultures. Les 7 variables sont conservées.")

titre("3.5 Paramètres du modèle retenu", 2)
h = paquet["infos"]["hyperparametres"]
tableau(["Hyperparamètre", "Valeur", "Interprétation"], [
    ["n_estimators", h["n_estimators"], "la forêt vote avec 300 arbres ; plus d'arbres rend le vote "
     "plus stable et les probabilités plus lisses"],
    ["max_depth", h["max_depth"], "chaque arbre pose au plus 15 questions successives ; la plupart "
     "atteignent cette limite (profondeur moyenne 14,6, environ 75 feuilles par arbre)"],
    ["min_samples_leaf", h["min_samples_leaf"], "une feuille peut contenir une seule observation ; le "
     "risque de sur-apprentissage d'un arbre seul est compensé par le vote des 300 arbres"],
    ["random_state", 42, "graine fixée pour des résultats reproductibles"],
], "hyperparamètres retenus par la recherche sur grille", largeurs=[3.4, 1.8, 11.4], taille=9)
para("Chaque arbre est entraîné sur un échantillon bootstrap (tirage avec remise) des données "
     "d'apprentissage, et ne considère qu'un sous-ensemble aléatoire de variables à chaque nœud. "
     "La probabilité d'une culture, utilisée pour le top 3 de l'application, est la moyenne sur les "
     "300 arbres de la proportion de cette culture dans la feuille atteinte.")
figure("08_importance_variables.png", "importance des variables (impureté et permutation)", largeur=13)
para("L'importance par impureté mesure combien chaque variable réduit le mélange des classes dans "
     "les arbres ; l'importance par permutation mesure la baisse d'exactitude sur le test quand on "
     "mélange au hasard les valeurs d'une variable. Les deux méthodes placent l'humidité et la pluie "
     "parmi les variables les plus utiles, et le pH et la température parmi les moins utiles. Elles "
     "diffèrent sur l'azote, deuxième par permutation : sans lui, le modèle confond des cultures aux "
     "besoins en azote différents.")
figure("09_arbre_illustration.png", "arbre de décision limité à 3 niveaux, utilisé seulement pour "
       "illustrer le type de règles apprises")
para("Une forêt de 300 arbres ne se lit pas directement. Cet arbre à 3 niveaux, entraîné à part, "
     "montre le type de règles apprises : si la pluie est inférieure à 30 mm, la culture est le "
     "melon ; sinon, si l'humidité est inférieure à 28 %, c'est le pois chiche ou le haricot rouge ; "
     "sinon, si le phosphore dépasse 107,5, c'est la pomme. Avec seulement 8 feuilles, il ne peut pas "
     "distinguer 22 cultures : il en faut beaucoup plus, d'où l'intérêt de la forêt.")

# ---------------------------------------------------------------- 4. Évaluation
titre("4. Évaluation du modèle et interprétation")
titre("4.1 Métriques sur le jeu de test", 2)
tableau(["Métrique", "Valeur", "Signification"], [
    ["Exactitude", pct(T["Exactitude (accuracy)"]), "part des sols pour lesquels la culture prédite est la bonne"],
    ["Précision (macro)", pct(T["Précision (macro)"]), "quand le modèle prédit une culture, part de bonnes "
     "prédictions, en moyenne sur les 22 cultures"],
    ["Rappel (macro)", pct(T["Rappel (macro)"]), "part des sols de chaque culture retrouvés, en moyenne"],
    ["F1-score (macro)", pct(T["F1-score (macro)"]), "moyenne harmonique de la précision et du rappel"],
    ["Exactitude top 3", pct(T["Exactitude top 3"]), "part des sols dont la bonne culture figure dans "
     "les 3 propositions de l'application"],
], f"métriques sur les {metriques['taille_test']} sols du jeu de test", largeurs=[3.6, 2.2, 10.8], taille=9.5)
para(f"Le modèle se trompe sur {metriques['erreurs_test']} sols sur {metriques['taille_test']}. La "
     "moyenne macro donne le même poids à chaque culture ; les classes étant équilibrées, elle est "
     "presque identique à la moyenne pondérée.")
moins_bonnes = par_classe.sort_values("f1-score").head(6)
tableau(["Culture", "Précision", "Rappel", "F1-score"],
        [[CULTURES[c]["nom"], num(r["precision"], 3), num(r["recall"], 3), num(r["f1-score"], 3)]
         for c, r in moins_bonnes.iterrows()],
        "les six cultures au F1-score le plus faible (les 16 autres ont un F1-score de 1)",
        largeurs=[4, 3, 3, 3])
figure("12_f1_par_culture.png", "F1-score par culture sur le jeu de test", largeur=12)

titre("4.2 Matrice de confusion", 2)
figure("10_matrice_confusion.png", "matrice de confusion sur le jeu de test (cases vides = 0)", largeur=15)
para("Presque tous les sols sont sur la diagonale. Les erreurs concernent des cultures aux profils "
     "proches : " + " ; ".join(f"{a.lower()} prédit {b.lower()}" for a, b in erreurs) + ". Le riz et le "
     "jute sont deux cultures de climat chaud et très humide avec une forte pluie ; la lentille, le "
     "haricot urd, le haricot papillon et le maïs ont des besoins en azote, phosphore et potassium "
     "qui se chevauchent. Ces confusions sont plausibles d'un point de vue agronomique.")

titre("4.3 Graphique résiduel adapté à la classification", 2)
para("Le sujet demande un graphique résiduel. Le résidu classique, valeur réelle moins valeur "
     "prédite, n'a de sens qu'en régression, où la cible est un nombre : ici la cible est une "
     "catégorie, et l'on ne peut pas soustraire « riz » de « jute ». Nous utilisons son équivalent "
     "en classification, le résidu probabiliste : pour chaque sol du test, 1 moins la probabilité "
     "donnée à la vraie culture. Un résidu de 0 signifie que le modèle est certain et juste ; un "
     "résidu proche de 1 signifie qu'il est très confiant dans une mauvaise culture.")
figure("11_residus_probabilistes.png", "résidus probabilistes sur le jeu de test")
indices = [list(modele.classes_).index(c) for c in y_test]
residus = 1 - proba[np.arange(len(y_test)), indices]
para(f"Le résidu médian est de {num(np.median(residus), 3)} et 90 % des sols ont un résidu inférieur à "
     f"{num(np.quantile(residus, 0.9), 3)} : le modèle donne presque toujours une forte probabilité à la "
     f"bonne culture. Seuls {int((residus > 0.5).sum())} sols ont un résidu supérieur à 0,5 ; ce sont "
     "les erreurs de la matrice de confusion. Il n'y a pas de structure inquiétante : les erreurs sont "
     "rares et limitées à des paires de cultures voisines.")

titre("4.4 Sur-apprentissage et interprétation", 2)
para(f"L'exactitude est de 100 % sur l'ensemble d'apprentissage (normal pour une forêt aléatoire), de "
     f"{pct(CV['Forêt aléatoire']['Exactitude (CV)'], 2)} en validation croisée et de "
     f"{pct(T['Exactitude (accuracy)'], 2)} sur le test. Les deux dernières, calculées sur des données "
     "jamais vues, sont élevées et proches l'une de l'autre : il n'y a pas de sur-apprentissage notable.")
para("Ces scores très élevés s'expliquent aussi par la nature du jeu de données : propre, équilibré et "
     "très séparé, chaque culture occupant une zone distincte. Des mesures réelles de terrain seront "
     "plus bruitées, et le modèle ne connaît ni le type de sol, ni la saison, ni l'accès à "
     "l'irrigation. Le modèle est donc fiable pour démontrer la démarche et recommander une culture "
     "parmi les 22 connues, mais un usage réel en Tunisie demanderait des données locales.")

# ---------------------------------------------------------------- 5. Déploiement
titre("5. Déploiement du modèle : API et application web")
titre("5.1 Architecture", 2)
para("Le notebook sauvegarde le modèle avec Joblib dans models/modele_cultures.joblib. Le fichier "
     "contient le modèle entraîné et les informations dont l'API a besoin : l'ordre des variables, la "
     "liste des cultures, la moyenne et l'écart-type de chaque variable par culture (pour les "
     "conseils), et les bornes des données d'entraînement (pour les avertissements).")
code("Navigateur (web/index.html, style.css, app.js)\n"
     "      |   POST /api/predire  {N, P, K, temperature, humidite, ph, pluie}\n"
     "      v\n"
     "API Flask (api/app.py, port 5050)\n"
     "      |   validation -> predict_proba -> top 3, conseils, avertissements\n"
     "      v\n"
     "Modèle Joblib (models/modele_cultures.joblib) + infos cultures (api/cultures.py)\n"
     "\n"
     "Carte : GET /api/gouvernorats (climat 1991-2020 des 24 gouvernorats, api/gouvernorats.json)\n"
     "        POST /api/carte {N, P, K, ph, culture} -> probabilité de la culture par gouvernorat")
para("Une seule commande, python api/app.py, démarre l'API et sert aussi l'application web à "
     "l'adresse http://127.0.0.1:5050. Le CORS est activé, ce qui permet aussi d'ouvrir la page web "
     "séparément.")

titre("5.2 L'API Flask", 2)
tableau(["Méthode", "Route", "Rôle"], [
    ["GET", "/api/sante", "vérifier que l'API et le modèle sont chargés"],
    ["GET", "/api/cultures", "liste des 22 cultures avec leurs informations"],
    ["POST", "/api/predire", "recommander une culture à partir des 7 mesures"],
    ["GET", "/api/gouvernorats", "climat moyen 1991-2020 des 24 gouvernorats"],
    ["POST", "/api/carte", "probabilité d'une culture dans chaque gouvernorat, pour un sol donné"],
    ["GET", "/", "application web"],
], "routes de l'API", largeurs=[2, 3.6, 11])
para("Entrée de /api/predire : un objet JSON avec les champs N, P, K, temperature (°C), humidite (%), "
     "ph et pluie (mm), tous obligatoires, plus filtre_tunisie (booléen, facultatif). Sortie : la "
     "culture recommandée, le top 3 avec les probabilités, les conseils sur le sol et les "
     "avertissements. La documentation complète, avec le détail de chaque champ, se trouve dans "
     "docs/API.md.")
puces([
    ("Validation : ", "un champ manquant, non numérique ou physiquement impossible (pH hors de 0 à "
     "14, humidité au-dessus de 100 %, pluie négative) renvoie une erreur 400 avec le détail par champ."),
    ("Avertissements : ", "une valeur possible mais hors des données d'entraînement (par exemple "
     "une température de 50 °C) est acceptée, avec un message qui prévient que la recommandation est "
     "moins fiable."),
    ("Conseils sur le sol : ", "chaque mesure est comparée au profil moyen de la culture recommandée "
     "dans les données d'entraînement ; un écart de plus de 1,5 écart-type produit un conseil (par "
     "exemple un apport d'engrais azoté, ou une irrigation d'appoint si la pluie est trop faible)."),
    ("Filtre Tunisie : ", "avec filtre_tunisie à true, seules les cultures présentes en Tunisie sont "
     "classées. Les probabilités restent celles du modèle. Si même la meilleure culture tunisienne a "
     "une probabilité inférieure à 10 %, l'API le signale au lieu de présenter une recommandation "
     "trompeuse."),
])
titre("5.3 Tests de l'API", 2)
para("L'API a été testée avec curl, avec Postman (collection fournie dans docs/postman_collection.json) "
     "et avec 13 tests automatiques (pytest). Exemple d'appel avec curl et extrait de la réponse réelle :")
code("curl -X POST http://127.0.0.1:5050/api/predire -H \"Content-Type: application/json\" \\\n"
     "     -d '{\"N\":19,\"P\":16,\"K\":10,\"temperature\":22.9,\"humidite\":92,\"ph\":7.0,\"pluie\":111}'").paragraph_format.keep_with_next = True
exemple = json.loads((RACINE / "docs" / "exemples" / "predire_orange.json").read_text(encoding="utf-8"))
extrait = {"recommandation": {k: exemple["recommandation"][k] for k in ["code", "nom", "probabilite", "eau", "tunisie", "regions"]},
           "top3": [f"{c['nom']} : {c['probabilite']}" for c in exemple["top3"]],
           "conseils_sol": exemple["conseils_sol"], "avertissements": exemple["avertissements"]}
code(json.dumps(extrait, ensure_ascii=False, indent=2))
para("Exemple de requête invalide (pH égal à 15 et pluie absente), réponse avec le code 400 :")
erreur = json.loads((RACINE / "docs" / "exemples" / "erreur_400.json").read_text(encoding="utf-8"))
code(json.dumps(erreur, ensure_ascii=False, indent=2))
tableau(["Test automatique", "Ce qui est vérifié"], [
    ["test_sante", "la route /api/sante répond 200 avec le statut ok"],
    ["test_liste_des_cultures", "22 cultures, avec les champs attendus"],
    ["test_prediction_sol_de_riz", "un sol du jeu de données est reconnu comme du riz ; top 3 trié"],
    ["test_champ_manquant", "erreur 400 qui nomme le champ manquant"],
    ["test_valeur_impossible", "erreur 400 pour un pH de 15"],
    ["test_texte_au_lieu_d_un_nombre", "erreur 400 pour un texte"],
    ["test_corps_non_json", "erreur 400 pour un corps qui n'est pas du JSON"],
    ["test_valeur_hors_donnees_d_entrainement", "avertissement pour une température de 50 °C"],
    ["test_filtre_tunisie", "le top 3 ne contient que des cultures présentes en Tunisie"],
    ["test_gouvernorats", "24 gouvernorats avec température, humidité et pluie"],
    ["test_carte_donne_une_probabilite_par_gouvernorat", "24 probabilités entre 0 et 1 pour le riz"],
    ["test_carte_culture_inconnue", "erreur 400 pour une culture absente du modèle (« ble »)"],
    ["test_carte_avec_filtre_tunisie", "avec le filtre, la meilleure culture de chaque gouvernorat est tunisienne"],
], "tests automatiques de l'API (13 tests réussis)", largeurs=[6.4, 10.2], taille=9)

titre("5.4 L'application web", 2)
para("L'application web (HTML, CSS et JavaScript sans bibliothèque) envoie les mesures à l'API avec "
     "fetch et affiche la réponse. Sa mise en page reprend celle d'une planche d'atlas : la carte de la "
     "Tunisie au centre dans un cadre gradué en degrés, le relevé (formulaire) dans la marge de gauche "
     "et l'avis (résultat) dans la marge de droite. Le formulaire regroupe les mesures du sol (N, P, K, "
     "pH) et du climat (température, humidité, pluie), avec l'unité et la plage connue sous chaque "
     "champ. Cinq boutons remplissent le formulaire avec le profil médian d'une culture du jeu de "
     "données, ce qui facilite la démonstration.")
figure("app_1_accueil.png", "écran d'accueil : relevé, carte des pluies moyennes et avis", largeur=15.5)
figure("app_2_orange.png", "recommandation pour un profil d'agrumes : photo, nom, probabilité, besoin "
       "en eau, régions tunisiennes de production, top 3 et conseils", largeur=15.5)
para("Le résultat présente la culture recommandée avec sa photo (auteur et licence en légende), son nom "
     "scientifique, sa probabilité, son besoin en eau, ses régions de production en Tunisie quand elles "
     "sont connues, un conseil, les trois meilleures options avec une barre de probabilité et les "
     "conseils calculés pour le sol saisi. Le bouton « Simuler une sécheresse » relance la prédiction "
     "avec 30 % de pluie en moins et indique si la recommandation tient.")
figure("app_3_filtre.png", "filtre Tunisie sur un sol de riz : aucune culture tunisienne ne "
       "convient, l'application le dit clairement", largeur=15.5)
figure("app_4_erreur.png", "erreur de validation renvoyée par l'API et affichée sous le champ", largeur=8)
para("Les erreurs sont affichées sous le champ concerné, que la vérification soit faite par la page "
     "(champ vide, texte) ou par l'API (valeur impossible). Si l'API ne répond pas, un message "
     "explique comment la lancer. Sur téléphone, les colonnes s'empilent : titre, carte, relevé, avis.")

titre("5.5 La carte des gouvernorats", 2)
para("La carte répond à deux besoins de l'agriculteur : remplir le climat sans le connaître par cœur, et "
     "voir où, en Tunisie, la culture proposée conviendrait avec son sol.")
puces([
    ("Remplir le climat : ", "un clic sur un gouvernorat (ou le choix dans une liste, pour le clavier) "
     "remplit la température, l'humidité et la pluie avec les normales climatiques 1991-2020 de son "
     "chef-lieu. Ces normales viennent de la réanalyse ERA5 (ECMWF/Copernicus), téléchargée une fois "
     "par l'API d'archives d'Open-Meteo (script scripts/normales_climat.py) et enregistrée dans le "
     "projet : la démo fonctionne sans internet."),
    ("Carte d'aptitude : ", "après une recommandation, la page appelle /api/carte avec le sol saisi "
     "et la culture proposée. L'API complète ce sol par le climat de chacun des 24 gouvernorats, "
     "calcule les 24 probabilités en un seul appel à predict_proba, et la carte se colore en cinq "
     "classes (moins de 1 %, 1 à 10 %, 10 à 25 %, 25 à 50 %, 50 % et plus). Les trois meilleurs "
     "gouvernorats sont aussi écrits en toutes lettres sous l'avis."),
    ("Couches : ", "avant toute recommandation, la carte montre la pluie moyenne mensuelle ou la "
     "température moyenne des gouvernorats, deux données réelles."),
])
figure("app_5_carte.png", "sol de légumineuse et climat du Kef : la lentille est recommandée, et la "
       "carte montre les gouvernorats où ce sol lui conviendrait le mieux", largeur=15.5)
para("Deux choix de méthode sont à signaler :")
puces([
    ("Unité de la pluie : ", "le jeu de données ne précise pas la période de sa variable rainfall. Ses "
     "valeurs (236 mm en moyenne pour le riz, 80 mm pour le pois chiche) correspondent à une échelle "
     "mensuelle ; un cumul annuel tunisien (environ 400 mm à Tunis) serait hors de l'échelle des "
     "données. La carte utilise donc le cumul annuel moyen divisé par 12. C'est une hypothèse, "
     "indiquée dans l'interface."),
    ("Pas de sol par gouvernorat : ", "aucune donnée publique ne donne N, P, K et pH par gouvernorat. "
     "La carte ne remplit donc que le climat, et la carte d'aptitude répond à la question « avec mon "
     "sol, où le climat conviendrait-il ? », pas à « que pousse-t-il dans ce gouvernorat ? »."),
])
para("Les contours des gouvernorats viennent de geoBoundaries (données OpenStreetMap, licence ODbL) et "
     "ceux des pays voisins de Natural Earth (domaine public). Le script scripts/preparer_carte.py les "
     "simplifie (algorithme de Douglas-Peucker) et les projette, pour un fichier de 45 Ko dessiné en "
     "SVG par la page.")

# ---------------------------------------------------------------- 6. Conclusion
titre("6. Conclusion et pistes d'amélioration")
para("Ce projet a permis de construire un système complet de recommandation de cultures : analyse "
     "des données, comparaison de cinq modèles, choix argumenté d'une forêt aléatoire, évaluation "
     f"({pct(T['Exactitude (accuracy)'])} d'exactitude et {pct(T['Exactitude top 3'], 0)} en top 3 sur le "
     "test), API Flask documentée et testée, et application web avec une carte des 24 gouvernorats qui relie la recommandation au climat réel de la Tunisie. Le projet a aussi montré qu'un bon "
     "score ne suffit pas pour choisir un modèle : le Naive Bayes avait les meilleurs scores, mais son "
     "excès de confiance sur des sols inconnus l'aurait rendu trompeur pour un agriculteur.")
para("Pistes d'amélioration :")
puces([
    ("Données tunisiennes : ", "entraîner le modèle sur des analyses de sol et des relevés "
     "climatiques tunisiens, et ajouter le blé, l'olivier, le palmier dattier et les cultures "
     "maraîchères."),
    ("Nouvelles variables : ", "type de sol, salinité de l'eau, saison de semis, accès à l'irrigation "
     "et prix de vente, qui comptent autant que la chimie du sol dans le choix d'une culture."),
    ("Recommandation selon l'eau disponible : ", "classer les cultures en tenant compte du volume "
     "d'eau d'irrigation dont dispose l'agriculteur."),
    ("Interface : ", "version en arabe, utilisation sur téléphone sans connexion, saisie directe d'un "
     "bulletin d'analyse de sol."),
    ("Déploiement : ", "héberger l'API sur un serveur avec un serveur de production (Gunicorn) pour "
     "la rendre accessible en ligne."),
])

# ---------------------------------------------------------------- Annexes
titre("Annexe A. Organisation du code et lancement")
code("data/Crop_recommendation.csv          jeu de données\n"
     "notebooks/01_analyse_et_modele.ipynb  analyse, modèle, évaluation\n"
     "models/modele_cultures.joblib         modèle entraîné\n"
     "reports/figures/, reports/metrics.json  graphiques et métriques\n"
     "api/app.py, api/cultures.py           API Flask et informations sur les cultures\n"
     "api/gouvernorats.json                 climat 1991-2020 des 24 gouvernorats\n"
     "scripts/                              préparation du climat et de la carte\n"
     "web/                                  application web\n"
     "docs/API.md, docs/postman_collection.json  documentation et tests de l'API\n"
     "tests/test_api.py                     tests automatiques")
code("pip install -r requirements.txt\n"
     "python api/app.py          # puis ouvrir http://127.0.0.1:5050\n"
     "python -m pytest tests     # tests automatiques")

titre("Annexe B. Sources")
puces([
    "Jeu de données : Atharva Ingle, Crop Recommendation Dataset, Kaggle, "
    "https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset",
    "Scikit-learn : Pedregosa et al., Scikit-learn: Machine Learning in Python, JMLR 12, 2011, "
    "https://scikit-learn.org",
    "Agrumes et Cap Bon : le gouvernorat de Nabeul assure environ 70 à 75 % de la production nationale "
    "d'agrumes (presse tunisienne, campagnes 2025-2026 et 2026-2027 : Business News, Webdo, La Presse).",
    "Grenade : principaux pôles de production Gabès, Béja (Testour), Nabeul et Kairouan ; grenade de "
    "Gabès en appellation d'origine contrôlée depuis 2022 (Tuniscope, octobre 2026).",
    "Pomme : Kasserine, premier gouvernorat producteur (Tunisie Numérique, La Presse, 2025-2026).",
    "Pastèque et melon : cultivés à Sidi Bouzid, où 820 hectares ont été touchés par la chaleur en août 2026 (AllAfrica / La Presse).",
    "Légumineuses : la Tunisie importe une grande partie de ses pois chiches et lentilles (FAO, Étude "
    "des légumineuses alimentaires et fourragères en Tunisie, 2021).",
    "Photos des cultures : Wikimedia Commons, licences libres ; auteurs et licences dans "
    "web/images/CREDITS.md.",
    "Climat : Hersbach et al., The ERA5 global reanalysis, Quarterly Journal of the Royal "
    "Meteorological Society, 2020 ; données obtenues par l'API d'archives Open-Meteo "
    "(https://open-meteo.com), licence CC BY 4.0.",
    "Limites des gouvernorats : geoBoundaries (Runfola et al., 2020), données © contributeurs "
    "OpenStreetMap, licence ODbL 1.0. Pays voisins : Natural Earth, domaine public.",
])

doc.save(SORTIE_DOCX)
print("Rapport Word :", SORTIE_DOCX)

# ---------------------------------------------------------------- PDF (Windows + Word)
try:
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    try:
        d = word.Documents.Open(str(SORTIE_DOCX))
        d.TablesOfContents(1).Update()
        d.Save()
        d.ExportAsFixedFormat(str(SORTIE_PDF), 17)  # 17 = PDF
        d.Close(False)
    finally:
        word.Quit()
    print("Rapport PDF :", SORTIE_PDF)
except Exception as e:  # pas de Word : ouvrir le .docx et l'exporter en PDF à la main
    print("PDF non généré automatiquement :", e)
