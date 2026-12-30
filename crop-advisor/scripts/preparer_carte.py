"""Prépare la carte des 24 gouvernorats (web/data/tunisie.json) pour la page web.

Sources (à télécharger une fois, le résultat est enregistré dans le projet) :
  - Gouvernorats : geoBoundaries TUN ADM1, version simplifiée
    https://www.geoboundaries.org/api/current/gbOpen/TUN/ADM1/
    Données © contributeurs OpenStreetMap, licence ODbL 1.0.
  - Pays voisins (Algérie, Libye, Italie) : Natural Earth 1:10m Admin 0
    https://github.com/nvkelso/natural-earth-vector (domaine public).

Usage : python scripts/preparer_carte.py <gouvernorats.geojson> <pays.geojson>

Projection : équirectangulaire avec x multiplié par cos(33,8°), la latitude
moyenne de la Tunisie ; à cette échelle la déformation est invisible.
"""
import json
import math
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "web" / "data" / "tunisie.json"

LON_MIN, LON_MAX = 5.9, 12.0
LAT_MIN, LAT_MAX = 29.4, 37.6
K = math.cos(math.radians(33.8))
HAUTEUR = 1000.0
ECHELLE = HAUTEUR / (LAT_MAX - LAT_MIN)
LARGEUR = (LON_MAX - LON_MIN) * K * ECHELLE
TOLERANCE = 0.6  # en pixels du viewBox

NOMS = {  # noms français affichés, par code ISO
    "TN-11": "Tunis", "TN-12": "Ariana", "TN-13": "Ben Arous", "TN-14": "Manouba",
    "TN-21": "Nabeul", "TN-22": "Zaghouan", "TN-23": "Bizerte", "TN-31": "Béja",
    "TN-32": "Jendouba", "TN-33": "Le Kef", "TN-34": "Siliana", "TN-41": "Kairouan",
    "TN-42": "Kasserine", "TN-43": "Sidi Bouzid", "TN-51": "Sousse", "TN-52": "Monastir",
    "TN-53": "Mahdia", "TN-61": "Sfax", "TN-71": "Gafsa", "TN-72": "Tozeur",
    "TN-73": "Kébili", "TN-81": "Gabès", "TN-82": "Médenine", "TN-83": "Tataouine",
}
# Gouvernorats trop petits pour porter leur nom : étiquette déplacée en mer avec un trait
# (les quatre gouvernorats du Grand Tunis sont empilés dans le golfe de Tunis)
PETITS = {
    "TN-12": (10.55, 37.53), "TN-14": (10.55, 37.40), "TN-11": (10.55, 37.27),
    "TN-13": (10.55, 37.14), "TN-52": (11.1, 35.75),
}


def projeter(lon, lat):
    return ((lon - LON_MIN) * K * ECHELLE, (LAT_MAX - lat) * ECHELLE)


def rdp(points, tol):
    """Simplification de Douglas-Peucker."""
    if len(points) < 3:
        return points
    (x1, y1), (x2, y2) = points[0], points[-1]
    dx, dy = x2 - x1, y2 - y1
    norme = math.hypot(dx, dy) or 1e-9
    dmax, idx = 0.0, 0
    for i in range(1, len(points) - 1):
        x0, y0 = points[i]
        d = abs(dy * x0 - dx * y0 + x2 * y1 - y2 * x1) / norme
        if d > dmax:
            dmax, idx = d, i
    if dmax > tol:
        return rdp(points[: idx + 1], tol)[:-1] + rdp(points[idx:], tol)
    return [points[0], points[-1]]


def simplifier_anneau(anneau):
    pts = [projeter(lon, lat) for lon, lat in anneau]
    # coupe l'anneau en deux pour que RDP garde la forme fermée
    milieu = len(pts) // 2
    pts = rdp(pts[: milieu + 1], TOLERANCE)[:-1] + rdp(pts[milieu:], TOLERANCE)
    return pts


def decouper(anneau, xmin, ymin, xmax, ymax):
    """Découpe un anneau (déjà projeté) par le rectangle de la carte (Sutherland-Hodgman)."""
    def couper(pts, dedans, intersection):
        sortie = []
        for i, cur in enumerate(pts):
            prev = pts[i - 1]
            if dedans(cur):
                if not dedans(prev):
                    sortie.append(intersection(prev, cur))
                sortie.append(cur)
            elif dedans(prev):
                sortie.append(intersection(prev, cur))
        return sortie

    def inter_x(x):
        return lambda a, b: (x, a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))

    def inter_y(y):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]), y)

    pts = anneau
    for dedans, inter in (
        (lambda p: p[0] >= xmin, inter_x(xmin)),
        (lambda p: p[0] <= xmax, inter_x(xmax)),
        (lambda p: p[1] >= ymin, inter_y(ymin)),
        (lambda p: p[1] <= ymax, inter_y(ymax)),
    ):
        if not pts:
            break
        pts = couper(pts, dedans, inter)
    return pts


def chemin(anneaux):
    morceaux = []
    for pts in anneaux:
        if len(pts) < 3:
            continue
        morceaux.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z")
    return "".join(morceaux)


def polygones(geom):
    return geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]


def aire(pts):
    return abs(sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts)))) / 2


def dans_polygone(x, y, pts):
    dedans = False
    for i in range(len(pts)):
        (x1, y1), (x2, y2) = pts[i - 1], pts[i]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            dedans = not dedans
    return dedans


def distance_bord(x, y, pts):
    meilleur = float("inf")
    for i in range(len(pts)):
        (x1, y1), (x2, y2) = pts[i - 1], pts[i]
        dx, dy = x2 - x1, y2 - y1
        t = max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / ((dx * dx + dy * dy) or 1e-9)))
        meilleur = min(meilleur, math.hypot(x - x1 - t * dx, y - y1 - t * dy))
    return meilleur


def point_etiquette(pts):
    """Point intérieur le plus éloigné des bords (approximation de « polylabel »)."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    meilleur, choix = -1, (sum(xs) / len(xs), sum(ys) / len(ys))
    n = 40
    for i in range(n + 1):
        for j in range(n + 1):
            x = min(xs) + (max(xs) - min(xs)) * i / n
            y = min(ys) + (max(ys) - min(ys)) * j / n
            if dans_polygone(x, y, pts):
                d = distance_bord(x, y, pts)
                if d > meilleur:
                    meilleur, choix = d, (x, y)
    return choix


def main(fichier_gouv, fichier_pays):
    gouv = json.loads(Path(fichier_gouv).read_text(encoding="utf-8"))
    pays = json.loads(Path(fichier_pays).read_text(encoding="utf-8"))

    sortie_gouv = []
    for f in gouv["features"]:
        code = f["properties"]["shapeISO"]
        anneaux = [simplifier_anneau(p[0]) for p in polygones(f["geometry"])]
        plus_grand = max(anneaux, key=aire)
        lx, ly = point_etiquette(plus_grand)
        entree = {"code": code, "nom": NOMS[code], "d": chemin(anneaux),
                  "etiquette": [round(lx, 1), round(ly, 1)]}
        if code in PETITS:
            ex, ey = projeter(*PETITS[code])
            entree["etiquette"] = [round(ex, 1), round(ey, 1)]
            entree["ancre"] = [round(lx, 1), round(ly, 1)]
        sortie_gouv.append(entree)
    sortie_gouv.sort(key=lambda g: g["code"])

    voisins = []
    for f in pays["features"]:
        iso = f["properties"].get("ADM0_A3")
        if iso not in ("DZA", "LBY", "ITA", "MLT"):
            continue
        anneaux = []
        for p in polygones(f["geometry"]):
            pts = decouper([projeter(lon, lat) for lon, lat in p[0]], -20, -20, LARGEUR + 20, HAUTEUR + 20)
            if len(pts) >= 3:
                milieu = len(pts) // 2
                pts = rdp(pts[: milieu + 1], TOLERANCE)[:-1] + rdp(pts[milieu:], TOLERANCE)
                if aire(pts) > 4:
                    anneaux.append(pts)
        if anneaux:
            voisins.append({"code": iso, "d": chemin(anneaux)})

    # Frontières terrestres : parties du contour de la Tunisie (Natural Earth) qui
    # partagent leurs sommets avec l'Algérie ou la Libye (dessinées en tirets-points)
    sommets_voisins = set()
    contour_tunisie = []
    for f in pays["features"]:
        iso = f["properties"].get("ADM0_A3")
        for poly in polygones(f["geometry"]):
            if iso in ("DZA", "LBY"):
                sommets_voisins.update((round(x, 6), round(y, 6)) for x, y in poly[0])
            elif iso == "TUN":
                contour_tunisie.append(poly[0])
    # Contour de la Tunisie selon Natural Earth : peint en couleur de terre sous les
    # gouvernorats, il bouche le jour entre les deux sources le long des frontières
    terre = []
    for anneau in contour_tunisie:
        pts = [projeter(lon, lat) for lon, lat in anneau]
        milieu = len(pts) // 2
        pts = rdp(pts[: milieu + 1], TOLERANCE / 2)[:-1] + rdp(pts[milieu:], TOLERANCE / 2)
        if aire(pts) > 4:
            terre.append(pts)
    frontieres = []
    for anneau in contour_tunisie:
        morceau = []
        for x, y in anneau:
            if (round(x, 6), round(y, 6)) in sommets_voisins:
                morceau.append(projeter(x, y))
            else:
                if len(morceau) >= 2:
                    frontieres.append(rdp(morceau, TOLERANCE))
                morceau = []
        if len(morceau) >= 2:
            frontieres.append(rdp(morceau, TOLERANCE))
    frontiere_d = "".join("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in m) for m in frontieres)

    def pt(lon, lat):
        return [round(v, 1) for v in projeter(lon, lat)]

    donnees = {
        "largeur": round(LARGEUR, 1),
        "hauteur": HAUTEUR,
        "projection": {"lon_min": LON_MIN, "lon_max": LON_MAX, "lat_min": LAT_MIN,
                       "lat_max": LAT_MAX, "k": round(K, 5), "echelle": round(ECHELLE, 4)},
        "km_par_unite": round(111.2 / ECHELLE, 4),
        "sources": "Gouvernorats : geoBoundaries (© contributeurs OpenStreetMap, ODbL). "
                   "Pays voisins : Natural Earth (domaine public).",
        "gouvernorats": sortie_gouv,
        "voisins": voisins,
        "frontieres": frontiere_d,
        "terre_tunisie": chemin(terre),
        "toponymes": [
            {"texte": "ALGÉRIE", "pos": pt(6.9, 34.9), "type": "pays"},
            {"texte": "LIBYE", "pos": pt(11.4, 31.6), "type": "pays"},
            {"texte": "Mer Méditerranée", "pos": pt(8.95, 37.43), "type": "mer"},
            {"texte": "Golfe de\nHammamet", "pos": pt(11.2, 36.25), "type": "mer"},
            {"texte": "Golfe de Gabès", "pos": pt(10.75, 34.2), "type": "mer"},
        ],
    }
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(donnees, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(SORTIE, SORTIE.stat().st_size, "octets")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
