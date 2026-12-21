"""Schémas d'architecture du rapport (SVG dans le style du site, rendus en PNG par le navigateur Edge).

    pip install playwright        (Edge doit être installé)
    python rapport/schemas.py     ->  rapport/img/schema_architecture.png, schema_en_ligne.png
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

D = Path(__file__).parent / "img"
MARINE, BLEU, VERT, GRIS, BORD, TXT, TXT2 = "#003977", "#2560A8", "#007E26", "#F2F4F7", "#C9CFD8", "#252525", "#54595F"
PAS = 22            # interligne des lignes de texte


def hauteur(n_lignes, entete=False):
    return (60 if entete else 76) + PAS * n_lignes + 6


def boite(x, y, w, titre, lignes=(), fond="#FFFFFF", entete=None, etiquette=None, centre=True, h=None):
    h = h or hauteur(len(lignes), bool(entete))
    s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{fond}" stroke="{BORD}" stroke-width="1.5"/>'
    if entete:
        s += (f'<path d="M{x} {y+4} a4 4 0 0 1 4 -4 h{w-8} a4 4 0 0 1 4 4 v36 h-{w} z" fill="{entete}"/>'
              f'<text x="{x+w/2}" y="{y+27}" text-anchor="middle" font-size="19" font-weight="700" '
              f'fill="#FFFFFF">{titre}</text>')
        ty = y + 64
    else:
        s += (f'<text x="{x+16}" y="{y+25}" font-size="13" font-weight="700" letter-spacing="0.6" '
              f'fill="{VERT}">{etiquette}</text>'
              f'<text x="{x+16}" y="{y+51}" font-size="19" font-weight="700" fill="{BLEU}">{titre}</text>')
        ty = y + 76
    for l in lignes:
        milieu = entete and centre
        ancre = 'text-anchor="middle"' if milieu else ""
        s += (f'<text x="{x+w/2 if milieu else x+16}" y="{ty}" font-size="16" fill="{TXT2}" {ancre} '
              f'xml:space="preserve">{l}</text>')
        ty += PAS
    return s


def fleche(x1, y1, x2, y2, texte=None, tx=None, ty=None, pointille=False, ancre="start"):
    d = ' stroke-dasharray="7 5"' if pointille else ""
    s = f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{TXT2}" stroke-width="2" marker-end="url(#f)"{d}/>'
    if texte:
        s += f'<text x="{tx}" y="{ty}" font-size="15" fill="{TXT}" text-anchor="{ancre}">{texte}</text>'
    return s


DEFS = (f'<defs><marker id="f" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{TXT2}"/></marker></defs>')


def svg(w, h, contenu):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'font-family="Arial, sans-serif">{DEFS}{contenu}</svg>')


# ------------------------------------------------------------------ 1. services et circulation des données
s = boite(330, 8, 340, "journalofficiel.dj", ["API WordPress publique, texte intégral"], fond=GRIS, etiquette="SOURCE")
s += fleche(500, 112, 500, 156, "collecte chaque jour à 7 h", 512, 140)
s += boite(110, 158, 780, "Chaîne de traitement (paquet veille_jo)", [
    "Type : règle sur le titre   ·   Thème : TF-IDF + SVM calibré (13 thèmes, seuil 0,35)",
    "Résumé : article 1er (règles)   ·   Numéro, date, textes modifiés : expressions régulières",
    "Base SQLite : 58 240 textes et leurs prédictions"], etiquette="COLLECTEUR + MODÈLE")
s += fleche(500, 306, 500, 352)
s += boite(345, 354, 310, "API FastAPI", ["/textes  /predire  /stats  /retour", "/collecter  /alertes  /metrics"],
           entete=MARINE)
s += boite(10, 354, 275, "Réentraînement", ["corrections des lecteurs", "promu si le F1 ne baisse pas"],
           etiquette="BOUCLE MLOPS")
s += boite(715, 354, 275, "CamemBERT", ["résumé extractif", "service local, port 8100"], etiquette="OPTION LOCALE")
s += fleche(343, 410, 287, 410, pointille=True)
s += fleche(657, 410, 713, 410, pointille=True)
s += (f'<path d="M95 352 C 60 320, 60 250, 106 240" fill="none" stroke="{TXT2}" stroke-width="2" '
      f'stroke-dasharray="7 5" marker-end="url(#f)"/>')
y3 = 545
s += fleche(430, 470, 170, y3 - 2); s += fleche(500, 470, 500, y3 - 2); s += fleche(570, 470, 830, y3 - 2)
s += boite(10, y3, 310, "Site Streamlit", ["Fil, recherche, filtres", "Tester le modèle (PDF, Word)", "Statistiques"],
           etiquette="DIFFUSION")
s += boite(345, y3, 310, "Bot et chaîne Telegram", ["Alertes avec #thème #type", "Abonnements par thème",
                                                    "Textes nominatifs exclus"], etiquette="DIFFUSION")
s += boite(680, y3, 310, "Prometheus → Grafana", ["Requêtes, latence, collectes", "Dérive : confiance récente",
                                                  "Part de « Incertain »"], etiquette="SUPERVISION")
s += (f'<text x="10" y="{y3 + 172}" font-size="15" fill="{TXT2}">Docker Compose : 7 services (api, interface, '
      f'collecteur, bot, resumeur, prometheus, grafana). Pointillés : boucles optionnelles.</text>')
schema1 = svg(1000, y3 + 184, s)

# ------------------------------------------------------------------ 2. déploiement en ligne
s = boite(10, 20, 250, "git push (main)", ["code, modèle et tests"], fond=GRIS, etiquette="DÉVELOPPEURS")
s += boite(10, 225, 250, "collecte.yml", ["chaque jour à 7 h", "appelle /api/collecter"], fond=GRIS,
           etiquette="GITHUB ACTIONS")
s += boite(10, 400, 250, "journalofficiel.dj", ["nouveaux textes du jour"], fond=GRIS, etiquette="SOURCE")
s += boite(320, 8, 360, "ci.yml : tests et images", ["66 tests (règles, API, modèle)", "image locale : l'API démarre",
                                                     "image en ligne : site + API (nginx)"],
           etiquette="INTÉGRATION CONTINUE")
s += boite(320, 225, 360, "Render (offre gratuite)", [
    "Conteneur en_ligne/Dockerfile", "nginx  /  → site Streamlit", "nginx  /api/  → API FastAPI",
    "Modèle allégé (numpy) : ≈ 270 Mo", "sur les 512 Mo disponibles", "S'endort après 15 min sans visite"],
    entete=MARINE, centre=False, h=275)
s += boite(740, 225, 250, "@veille_jo_dj", ["une annonce par texte", "15 messages au plus"],
           etiquette="CHAÎNE TELEGRAM")
s += boite(740, 400, 250, "Hugging Face", ["base : 12 517 textes", "lue au démarrage"], fond=GRIS,
           etiquette="DÉPÔT DE DONNÉES")
s += fleche(262, 70, 318, 70)
s += fleche(500, 162, 500, 223, "si tout est vert", 512, 198)
s += fleche(262, 290, 318, 290)
s += fleche(262, 450, 318, 450)
s += fleche(682, 290, 738, 290)
s += fleche(738, 450, 682, 450)
schema2 = svg(1000, 535, s)

if __name__ == "__main__":
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="msedge", headless=True)
        pg = nav.new_page(device_scale_factor=2.5)
        for nom, contenu in (("schema_architecture", schema1), ("schema_en_ligne", schema2)):
            pg.set_content(f'<html><body style="margin:0;background:#fff"><div id="x" style="display:inline-block">'
                           f'{contenu}</div></body></html>')
            pg.wait_for_timeout(300)
            pg.locator("#x").screenshot(path=str(D / f"{nom}.png"))
        nav.close()
    print("ok")
