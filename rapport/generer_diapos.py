"""Diapositives de soutenance du projet Veille JO (PowerPoint), 9 diapositives : l'essentiel du travail.

    pip install python-pptx lxml
    python rapport/generer_diapos.py          ->  rapport/Soutenance_Veille_JO.pptx

Style : fond blanc, titres en gras, quatre couleurs dans un ordre fixe (bleu, turquoise, violet, orange),
icônes blanches dans des ronds de couleur. Icônes : Tabler Icons (licence MIT), dans rapport/img/icones.
Graphiques, schémas et textes sont des objets PowerPoint modifiables ; les notes de l'orateur sont sous chaque
diapositive.
"""
import math
import re
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ICI = Path(__file__).parent
IMG = ICI / "img"
ICONES = IMG / "icones"
SORTIE = ICI / "Soutenance_Veille_JO.pptx"

BLEU, TURQUOISE, VIOLET, ORANGE = "4F6DB8", "3DBBCF", "8C7BC6", "F3A23A"
COULEURS = [BLEU, TURQUOISE, VIOLET, ORANGE]
NOIR, GRIS_T, GRIS_CARTE, BORD, ANNEAU, TRAIT = "1F2329", "6B7280", "F5F6F8", "E5E7EB", "EEF0F3", "C9CDD3"
L, H = 13.333, 7.5


def rgb(h):
    return RGBColor.from_string(h)


def fr(t):
    """Espaces insécables : « 58 240 », « 98,8 % », « Finances », « : »."""
    t = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", "\u00a0", t)
    t = re.sub(r"(?<=\d) (?=%|Mo\b|ms\b|s\b|h\b|min\b)", "\u00a0", t)
    t = t.replace("« ", "«\u00a0").replace(" »", "\u00a0»")
    return re.sub(r" (?=[:;?!](?:\s|$))", "\u00a0", t)


# ------------------------------------------------------------------ thème du fichier
def appliquer_theme(prs):
    partie = prs.slide_master.part.part_related_by(RT.THEME)
    racine = etree.fromstring(partie.blob)
    a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    couleurs = {"dk1": NOIR, "lt1": "FFFFFF", "dk2": "2B3A55", "lt2": GRIS_CARTE, "accent1": BLEU,
                "accent2": TURQUOISE, "accent3": VIOLET, "accent4": ORANGE, "accent5": "84B9F3",
                "accent6": GRIS_T, "hlink": BLEU, "folHlink": VIOLET}
    schema = racine.find(f".//{a}clrScheme")
    schema.set("name", "Veille JO")
    for nom, valeur in couleurs.items():
        noeud = schema.find(f"{a}{nom}")
        for enfant in list(noeud):
            noeud.remove(enfant)
        etree.SubElement(noeud, f"{a}srgbClr", val=valeur)
    polices = racine.find(f".//{a}fontScheme")
    polices.set("name", "Veille JO")
    for groupe in ("majorFont", "minorFont"):
        polices.find(f"{a}{groupe}/{a}latin").set("typeface", "Arial")
    partie._blob = etree.tostring(racine, xml_declaration=True, encoding="UTF-8", standalone=True)


# ------------------------------------------------------------------ briques
def texte(d, x, y, w, h, contenu, taille=14, couleur=NOIR, gras=False, align=PP_ALIGN.LEFT, ancre=MSO_ANCHOR.TOP,
          nom=None, interligne=1.08, espace_apres=0):
    """contenu : une chaîne, ou une liste de paragraphes ; un paragraphe est une chaîne ou une liste de
    morceaux (texte, {options})."""
    boite = d.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if nom:
        boite.name = nom
    tf = boite.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = ancre
    for k, par in enumerate(contenu if isinstance(contenu, list) else [contenu]):
        para = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
        para.alignment = align
        para.line_spacing = interligne
        para.space_after = Pt(espace_apres)
        for m in (par if isinstance(par, list) else [(par, {})]):
            t, o = (m, {}) if isinstance(m, str) else m
            run = para.add_run()
            run.text = fr(t)
            f = run.font
            f.name = "Arial"
            f.size = Pt(o.get("taille", taille))
            f.bold = o.get("gras", gras)
            f.color.rgb = rgb(o.get("couleur", couleur))
    return boite


def ombre(forme, alpha=14, flou=0.16, dist=0.04):
    sppr = forme._element.spPr
    for ancien in sppr.findall(qn("a:effectLst")):
        sppr.remove(ancien)
    eff = etree.SubElement(sppr, qn("a:effectLst"))
    sh = etree.SubElement(eff, qn("a:outerShdw"), blurRad=str(int(Inches(flou))), dist=str(int(Inches(dist))),
                          dir="5400000", algn="t", rotWithShape="0")
    c = etree.SubElement(sh, qn("a:srgbClr"), val=NOIR)
    etree.SubElement(c, qn("a:alpha"), val=str(alpha * 1000))


def forme(d, type_, x, y, w, h, fond="FFFFFF", bord=None, epaisseur=1.0, rayon=None, avec_ombre=False, nom=None):
    s = d.shapes.add_shape(type_, Inches(x), Inches(y), Inches(w), Inches(h))
    if nom:
        s.name = nom
    if rayon is not None:
        s.adjustments[0] = rayon
    if fond:
        s.fill.solid(); s.fill.fore_color.rgb = rgb(fond)
    else:
        s.fill.background()
    if bord:
        s.line.color.rgb = rgb(bord); s.line.width = Pt(epaisseur)
    else:
        s.line.fill.background()
    if avec_ombre:
        ombre(s)
    else:
        s.shadow.inherit = False
    return s


def carte(d, x, y, w, h, fond=GRIS_CARTE, nom="carte", avec_ombre=True, rayon=0.06):
    return forme(d, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fond=fond, rayon=rayon, avec_ombre=avec_ombre, nom=nom)


def rond(d, cx, cy, diametre, fond, bord=None, epaisseur=2.0, avec_ombre=False, nom="rond"):
    r = diametre / 2
    return forme(d, MSO_SHAPE.OVAL, cx - r, cy - r, diametre, diametre, fond=fond, bord=bord, epaisseur=epaisseur,
                 avec_ombre=avec_ombre, nom=nom)


def icone(d, nom, cx, cy, taille, couleur="blanc"):
    p = d.shapes.add_picture(str(ICONES / f"{nom}_{couleur}.png"), Inches(cx - taille / 2), Inches(cy - taille / 2),
                             width=Inches(taille), height=Inches(taille))
    p.name = f"icône {nom}"
    return p


def rond_icone(d, cx, cy, diametre, couleur, nom_icone, anneau=True):
    if anneau:
        rond(d, cx, cy, diametre + 0.26, ANNEAU, nom="anneau")
    rond(d, cx, cy, diametre, couleur, avec_ombre=True, nom=f"rond {nom_icone}")
    icone(d, nom_icone, cx, cy, diametre * 0.52)


def pastille(d, cx, y, w, h, couleur, valeur, taille=22):
    forme(d, MSO_SHAPE.ROUNDED_RECTANGLE, cx - w / 2, y, w, h, fond=couleur, rayon=0.5, avec_ombre=True,
          nom=f"pastille {valeur}")
    texte(d, cx - w / 2, y, w, h, valeur, taille=taille, couleur="FFFFFF", gras=True, align=PP_ALIGN.CENTER,
          ancre=MSO_ANCHOR.MIDDLE)


def trait(d, x1, y1, x2, y2, couleur=TRAIT, epaisseur=1.25, fleche=False, pointille=False):
    c = d.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(couleur); c.line.width = Pt(epaisseur)
    if pointille:
        from pptx.enum.dml import MSO_LINE_DASH_STYLE
        c.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    if fleche:
        ln = c.line._get_or_add_ln()
        q = etree.SubElement(ln, qn("a:tailEnd")); q.set("type", "triangle"); q.set("w", "med"); q.set("len", "med")
    style = c._element.find(qn("p:style"))
    if style is not None:
        c._element.remove(style)
    c.name = "trait"
    return c


def capture(d, nom, x, y, w=None, h=None):
    """Capture d'écran aux coins arrondis, avec une ombre douce."""
    kw = {"width": Inches(w)} if w else {"height": Inches(h)}
    p = d.shapes.add_picture(str(IMG / nom), Inches(x), Inches(y), **kw)
    p.name = nom
    p.auto_shape_type = MSO_SHAPE.ROUNDED_RECTANGLE
    geom = p._element.spPr.find(qn("a:prstGeom"))
    av = geom.find(qn("a:avLst"))
    if av is None:
        av = etree.SubElement(geom, qn("a:avLst"))
    etree.SubElement(av, qn("a:gd"), name="adj", fmla="val 2500")
    p.line.color.rgb = rgb(BORD); p.line.width = Pt(0.75)
    ombre(p, alpha=16, flou=0.22, dist=0.05)
    return p


def titre(d, t, sous_titre=None, centre=False):
    align = PP_ALIGN.CENTER if centre else PP_ALIGN.LEFT
    texte(d, 0.7, 0.5, L - 1.4, 0.62, t, taille=32, gras=True, align=align, nom="titre")
    if sous_titre:
        texte(d, 0.7 if not centre else 1.6, 1.2, L - 1.4 if not centre else L - 3.2, 0.62, sous_titre, taille=15,
              couleur=GRIS_T, align=align, nom="sous-titre")


def notes(d, contenu):
    d.notes_slide.notes_text_frame.text = contenu


def arc(d, cx, cy, diametre, debut, fin, epaisseur, couleur, nom):
    """Segment d'anneau ; angles en degrés, sens horaire, 0° = 3 heures (convention PowerPoint)."""
    r = diametre / 2
    s = d.shapes.add_shape(MSO_SHAPE.BLOCK_ARC, Inches(cx - r), Inches(cy - r), Inches(diametre), Inches(diametre))
    s.name = nom
    s.adjustments[0] = (debut % 360) * 0.6          # python-pptx : valeur = degrés × 60000 / 100000
    s.adjustments[1] = (fin % 360) * 0.6
    s.adjustments[2] = epaisseur / diametre
    s.fill.solid(); s.fill.fore_color.rgb = rgb(couleur)
    s.line.fill.background()
    s.shadow.inherit = False
    return s


# ------------------------------------------------------------------ diapositives
def construire():
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(L), Inches(H)
    appliquer_theme(prs)
    prs.core_properties.title = "Veille JO – soutenance"
    prs.core_properties.author = "Mahamoud Isman Robleh, Abdourazak Aden Abdillahi"
    vierge = prs.slide_layouts[6]

    # 1. titre --------------------------------------------------------------------------------------------------
    d = prs.slides.add_slide(vierge)
    d.shapes.add_picture(str(IMG / "marque.png"), Inches(0.7), Inches(0.55), height=Inches(0.62)).name = "logo"
    texte(d, 0.7, 1.6, 6.4, 1.0, "Veille JO", taille=60, gras=True, nom="titre")
    texte(d, 0.7, 2.7, 6.2, 1.0, "Veille automatique du Journal officiel de Djibouti : collecte, classement, "
          "résumé et alertes", taille=21, couleur=GRIS_T)
    for k, (mot, ic) in enumerate([("Collecte", "cloud-download"), ("Classement", "category"),
                                   ("Résumé", "notes"), ("Alertes", "brand-telegram")]):
        cx = 1.1 + k * 1.6
        rond_icone(d, cx, 4.62, 0.72, COULEURS[k], ic, anneau=False)
        texte(d, cx - 0.75, 5.1, 1.5, 0.3, mot, taille=13, gras=True, align=PP_ALIGN.CENTER)
    for k, (etiquette, valeur) in enumerate([("BINÔME", ["Mahamoud Isman Robleh", "Abdourazak Aden Abdillahi"]),
                                             ("ENSEIGNANT", ["M. Mephu"]),
                                             ("MASTER 2 IA SECTORIELLE", ["Université de Djibouti", "Décembre 2026"])]):
        x = 0.7 + [0, 2.95, 4.55][k]
        texte(d, x, 6.0, 2.8, 0.25, etiquette, taille=11, gras=True, couleur=COULEURS[k])
        texte(d, x, 6.3, 2.9, 0.6, valeur, taille=13, couleur=NOIR)
    capture(d, "site_fil.png", 7.45, 1.55, w=5.2)
    pastille(d, 10.05, 0.92, 3.3, 0.48, TURQUOISE, "En ligne : veille-jo.onrender.com", taille=13)
    texte(d, 7.45, 5.0, 5.2, 0.5, "Service non officiel : seul le texte publié au Journal officiel fait foi.",
          taille=12, couleur=GRIS_T, align=PP_ALIGN.CENTER)
    notes(d, "Bonjour. Nous présentons Veille JO : un service qui lit chaque jour le Journal officiel de Djibouti, "
             "classe les nouveaux textes, les résume et prévient les personnes intéressées. Tout est en ligne : le "
             "site, l'API et la chaîne Telegram fonctionnent sans notre ordinateur.")

    # 2. problème et solution -----------------------------------------------------------------------------------
    d = prs.slides.add_slide(vierge)
    titre(d, "Le problème et notre solution", "Le Journal officiel publie une centaine de textes par mois : personne "
          "ne peut tout lire, et rien ne prévient le lecteur.", centre=True)
    etapes = [("Collecte", "cloud-download", "Chaque matin, les nouveaux textes de journalofficiel.dj, par son API "
                                             "publique."),
              ("Classement", "category", "Le type par une règle sur le titre, le thème par un modèle (13 thèmes)."),
              ("Résumé", "notes", "L'article 1er, qui porte la décision : rien n'est inventé."),
              ("Diffusion", "brand-telegram", "Le site web et une chaîne Telegram, avec un mot-clé par thème.")]
    w, ecart = 2.75, 0.3
    x0 = (L - 4 * w - 3 * ecart) / 2
    for k, (t, ic, c) in enumerate(etapes):
        x, y = x0 + k * (w + ecart), 2.3
        carte(d, x, y, w, 3.75, nom=f"carte {t}")
        forme(d, MSO_SHAPE.ROUNDED_RECTANGLE, x + 0.45, y - 0.05, w - 0.9, 0.1, fond=COULEURS[k], rayon=0.5,
              nom="bande")
        forme(d, MSO_SHAPE.ROUNDED_RECTANGLE, x + w / 2 - 0.5, y + 0.4, 1.0, 1.0, fond=COULEURS[k], rayon=0.18,
              avec_ombre=True, nom=f"badge {t}")
        icone(d, ic, x + w / 2, y + 0.9, 0.55)
        texte(d, x + 0.2, y + 1.65, w - 0.4, 0.4, f"0{k + 1}  {t}", taille=18, gras=True, align=PP_ALIGN.CENTER)
        texte(d, x + 0.25, y + 2.2, w - 0.5, 1.4, c, taille=14, couleur=GRIS_T, align=PP_ALIGN.CENTER)
    texte(d, 0.7, 6.45, L - 1.4, 0.4, "Service non officiel : chaque carte et chaque alerte renvoient au texte publié "
          "au Journal officiel.", taille=13, couleur=GRIS_T, align=PP_ALIGN.CENTER)
    notes(d, "Le site officiel compte plus de 58 000 textes et en publie environ 1 200 par an, mais rien n'alerte un "
             "lecteur. Veille JO fait quatre choses chaque matin : collecter, classer, résumer, diffuser. Le type "
             "et le résumé sont faits par des règles, le thème par un modèle d'apprentissage.")

    # 3. résultats en chiffres ----------------------------------------------------------------------------------
    d = prs.slides.add_slide(vierge)
    titre(d, "Nos résultats en chiffres", "Mesurés sur les données du Journal officiel, avec un jeu de test séparé.",
          centre=True)
    chiffres = [("58 240", "Textes traités", "collectés, classés et résumés ; 12 517 sont en ligne", "database"),
                ("0,838", "F1 macro du thème", "13 thèmes, sur 2 456 textes de test", "target"),
                ("0,995", "F1 macro du type", "une simple règle sur le titre", "file-text"),
                ("66", "Tests automatiques", "avant chaque mise en ligne", "list-check")]
    largeur = 2.95
    x0 = (L - 4 * largeur) / 2
    for k, (valeur, libelle, detail, ic) in enumerate(chiffres):
        cx = x0 + largeur / 2 + k * largeur
        rond_icone(d, cx, 3.15, 1.05, COULEURS[k], ic)
        trait(d, cx, 3.85, cx, 4.5)
        rond(d, cx, 3.85, 0.1, TRAIT, nom="point")
        pastille(d, cx, 4.5, 2.35, 0.62, COULEURS[k], valeur, taille=24)
        texte(d, cx - 1.4, 5.35, 2.8, 0.35, libelle, taille=17, gras=True, align=PP_ALIGN.CENTER)
        texte(d, cx - 1.3, 5.75, 2.6, 0.9, detail, taille=14, couleur=GRIS_T, align=PP_ALIGN.CENTER)
    notes(d, "Quelques chiffres. 58 240 textes ont été collectés et traités. Le modèle de thème atteint un F1 macro "
             "de 0,838 sur 13 thèmes, et la règle du type 0,995. Et chaque modification passe 66 tests "
             "automatiques avant d'être mise en ligne.")

    # 4. choix des modèles --------------------------------------------------------------------------------------
    d = prs.slides.add_slide(vierge)
    titre(d, "Le choix des modèles", "Thème : cinq modèles comparés sur les mêmes données (F1 macro sur le jeu de "
          "test).")
    autres = [("0,807", "Naive Bayes", "le plus rapide, mais le moins précis"),
              ("0,831", "Régression logistique", "donne une probabilité, mais moins précise"),
              ("0,856", "SVM linéaire", "le meilleur score, mais sans probabilité")]
    for k, (v, nom, detail) in enumerate(autres):
        cx = 1.85 + k * 2.45
        rond(d, cx, 3.05, 2.2, ANNEAU, nom="anneau")
        rond(d, cx, 3.05, 1.8, "FFFFFF", bord=COULEURS[k], epaisseur=2.5, avec_ombre=True, nom=f"cercle {nom}")
        texte(d, cx - 0.8, 2.75, 1.6, 0.45, v, taille=24, gras=True, align=PP_ALIGN.CENTER)
        texte(d, cx - 0.8, 3.2, 1.6, 0.3, "F1 macro", taille=12, couleur=COULEURS[k], align=PP_ALIGN.CENTER)
        texte(d, cx - 1.15, 4.35, 2.3, 0.35, nom, taille=15, gras=True, align=PP_ALIGN.CENTER)
        texte(d, cx - 1.1, 4.72, 2.2, 0.8, detail, taille=13, couleur=GRIS_T, align=PP_ALIGN.CENTER)
    g = forme(d, MSO_SHAPE.ROUNDED_RECTANGLE, 8.6, 1.95, 4.05, 3.75, rayon=0.08, avec_ombre=True,
              nom="modèle retenu")
    g.fill.gradient(); g.fill.gradient_angle = 90
    arrets = g.fill.gradient_stops
    arrets[0].color.rgb = rgb(BLEU); arrets[0].position = 0.0
    arrets[1].color.rgb = rgb(ORANGE); arrets[1].position = 1.0
    texte(d, 8.85, 2.2, 3.55, 0.75, "0,840", taille=44, gras=True, couleur="FFFFFF", align=PP_ALIGN.CENTER)
    texte(d, 8.85, 3.0, 3.55, 0.4, "SVM calibré : retenu", taille=19, gras=True, couleur="FFFFFF",
          align=PP_ALIGN.CENTER)
    forme(d, MSO_SHAPE.RECTANGLE, 10.35, 3.55, 0.55, 0.04, fond="FFFFFF", nom="séparateur")
    texte(d, 8.95, 3.8, 3.35, 1.8, "Le seul à donner une probabilité fiable : confiance affichée, « Incertain » "
          "sous 0,35, suivi de la dérive.", taille=14, couleur="FFFFFF", align=PP_ALIGN.CENTER)
    for k, (ic, t, c) in enumerate([("file-text", "Type de texte", "une règle sur le titre suffit : F1 0,995"),
                                    ("notes", "Résumé", "règles plutôt que CamemBERT : article 1er couvert à "
                                                        "100 % contre 60 %")]):
        x = 0.7 + k * 6.1
        rond_icone(d, x + 0.33, 6.38, 0.62, COULEURS[k + 1], ic, anneau=False)
        texte(d, x + 0.85, 6.1, 5.0, 0.6, [[(t + " : ", {"gras": True}), (c, {"couleur": GRIS_T})]], taille=14,
              ancre=MSO_ANCHOR.MIDDLE)
    notes(d, "Pour le thème, nous avons comparé cinq modèles dans les mêmes conditions. Le SVM linéaire brut a le "
             "meilleur score, mais il ne donne pas de probabilité. Nous avons gardé sa version calibrée : 1,6 point "
             "de moins, mais une confiance, la réponse « Incertain » et la surveillance de la dérive. Pour le type, "
             "une règle suffit ; pour le résumé, les règles battent CamemBERT, qui ne retient l'article 1er que "
             "dans 60 % des cas et pèse 440 Mo.")

    # 5. architecture -------------------------------------------------------------------------------------------
    d = prs.slides.add_slide(vierge)
    titre(d, "Architecture", "Un paquet Python commun ; Docker Compose lance les 7 services d'une seule commande.")
    cx, cy, dist = 6.67, 4.35, 1.9
    rond(d, cx, cy, 2.05, ANNEAU, nom="anneau central")
    rond(d, cx, cy, 1.6, "FFFFFF", bord=BORD, epaisseur=1.0, avec_ombre=True, nom="API")
    icone(d, "api", cx, cy - 0.25, 0.55, couleur="gris")
    texte(d, cx - 0.75, cy + 0.12, 1.5, 0.3, "API FastAPI", taille=13, gras=True, align=PP_ALIGN.CENTER)
    satellites = [(0, -1, "database", "Collecteur + modèle", "Chaque jour à 7 h : type, thème, résumé, base SQLite",
                   (cx + 0.75, cy - dist - 0.38, 3.7, PP_ALIGN.LEFT)),
                  (1, 0, "world", "Site Streamlit", "Fil d'actualité, recherche, test d'un PDF du Journal officiel",
                   (cx + dist + 0.7, cy - 0.38, 3.0, PP_ALIGN.LEFT)),
                  (0, 1, "brand-telegram", "Bot et chaîne Telegram", "Alertes #thème #type, une seule fois par texte",
                   (cx - 0.75 - 3.7, cy + dist - 0.38, 3.7, PP_ALIGN.RIGHT)),
                  (-1, 0, "chart-line", "Prometheus + Grafana", "Latence, collectes et dérive du modèle",
                   (cx - dist - 0.7 - 3.0, cy - 0.38, 3.0, PP_ALIGN.RIGHT))]
    for k, (dx, dy, ic, t, c, (tx, ty, tw, al)) in enumerate(satellites):
        sx, sy = cx + dx * dist, cy + dy * dist
        trait(d, cx + dx * 1.05, cy + dy * 1.05, sx - dx * 0.58, sy - dy * 0.58, fleche=True)
        rond_icone(d, sx, sy, 1.0, COULEURS[k], ic, anneau=False)
        texte(d, tx, ty, tw, 0.35, t, taille=16, gras=True, align=al)
        texte(d, tx, ty + 0.38, tw, 0.7, c, taille=13, couleur=GRIS_T, align=al)
    carte(d, 9.55, 5.9, 3.1, 0.95, nom="CamemBERT")
    texte(d, 9.75, 6.0, 2.8, 0.75, [[("Option locale : ", {"gras": True}), ("résumé CamemBERT, service séparé "
                                                                             "(port 8100)", {"couleur": GRIS_T})]],
          taille=12.5, ancre=MSO_ANCHOR.MIDDLE)
    notes(d, "Tout le code des notebooks est passé dans un paquet Python commun. Au centre, l'API FastAPI. Autour, "
             "le collecteur planifié qui classe et résume, le site Streamlit, le bot et la chaîne Telegram, et la "
             "supervision Prometheus et Grafana. En local, un service CamemBERT s'ajoute pour un second résumé.")

    # 6. déploiement --------------------------------------------------------------------------------------------
    d = prs.slides.add_slide(vierge)
    titre(d, "Déploiement : gratuit et automatique", "Render, Hugging Face et GitHub Actions en offre gratuite : "
          "0 € par mois.", centre=True)
    cote, ecart = 1.55, 0.12
    x0, y0 = L / 2 - cote - ecart / 2, 4.3 - cote - ecart / 2
    quadrants = [("list-check", "Tester avant de publier", "GitHub Actions lance 66 tests et construit 2 images "
                  "Docker ; Render ne redéploie que si tout est vert."),
                 ("server", "Tenir dans 512 Mo", "Modèle exporté en numpy, sans scikit-learn : le site, l'API et "
                  "nginx tiennent dans environ 270 Mo."),
                 ("database", "Survivre aux redémarrages", "Le disque gratuit est effacé : la base (12 517 textes) "
                  "est rechargée depuis Hugging Face."),
                 ("clock", "Collecter chaque matin", "GitHub Actions réveille le site à 7 h ; chaque texte n'est "
                  "annoncé qu'une fois.")]
    for k, (ic, t, c) in enumerate(quadrants):
        col, lig = k % 2, k // 2
        x, y = x0 + col * (cote + ecart), y0 + lig * (cote + ecart)
        forme(d, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, cote, cote, fond=COULEURS[k], rayon=0.1, avec_ombre=True,
              nom=t)
        icone(d, ic, x + cote / 2, y + cote / 2, 0.72)
        bx = x if col == 0 else x + cote
        rond(d, bx, y + cote / 2, 0.52, "FFFFFF", avec_ombre=True, nom=f"numéro {k + 1}")
        texte(d, bx - 0.26, y + cote / 2 - 0.26, 0.52, 0.52, f"0{k + 1}", taille=13, gras=True, couleur=COULEURS[k],
              align=PP_ALIGN.CENTER, ancre=MSO_ANCHOR.MIDDLE)
        if col == 0:
            tx, al = x - 0.55 - 3.95, PP_ALIGN.RIGHT
        else:
            tx, al = x + cote + 0.55, PP_ALIGN.LEFT
        texte(d, tx, y + 0.12, 3.95, 0.35, t, taille=16, gras=True, align=al)
        texte(d, tx, y + 0.5, 3.95, 1.1, c, taille=13, couleur=GRIS_T, align=al)
    notes(d, "Le déploiement repose sur quatre idées. Un : rien n'est mis en ligne sans passer les tests. Deux : le "
             "modèle a été allégé pour tenir dans 512 Mo. Trois : le disque gratuit est effacé à chaque redémarrage, "
             "donc la base est stockée sur Hugging Face. Quatre : GitHub Actions lance la collecte chaque matin et "
             "garde la mémoire des alertes, pour qu'aucun texte ne soit annoncé deux fois.")

    # 7. boucle MLOps -------------------------------------------------------------------------------------------
    d = prs.slides.add_slide(vierge)
    titre(d, "Superviser et réentraîner", "Un nouveau modèle n'est mis en production que s'il ne fait pas moins "
          "bien que l'ancien.", centre=True)
    cx, cy, diam, ep = 6.67, 4.35, 3.3, 0.66
    rond(d, cx, cy, diam + 0.55, None, bord=TRAIT, epaisseur=1.25, nom="contour")
    segments = [("Collecter", "cloud-download", "Chaque matin, les nouveaux textes du Journal officiel.", 270, 360),
                ("Prédire", "brain", "Type, thème avec sa confiance, résumé, puis l'alerte.", 0, 90),
                ("Superviser", "chart-line", "Grafana suit la latence, les collectes et la dérive : confiance des "
                                             "100 derniers textes.", 90, 180),
                ("Réentraîner", "refresh", "Corrections des lecteurs ; promu seulement si le F1 ne baisse pas, avec "
                                           "retour arrière possible.", 180, 270)]
    r_milieu = diam / 2 - ep / 2
    for k, (t, ic, c, a1, a2) in enumerate(segments):
        arc(d, cx, cy, diam, a1 + 1.8, a2 - 1.8, ep, COULEURS[k], nom=f"segment {t}")
        milieu = math.radians((a1 + a2) / 2)
        icone(d, ic, cx + r_milieu * math.cos(milieu), cy + r_milieu * math.sin(milieu), 0.4)
        # légende reliée au segment
        ex = cx + (diam / 2 + 0.28) * math.cos(milieu)
        ey = cy + (diam / 2 + 0.28) * math.sin(milieu)
        droite = math.cos(milieu) > 0
        coude_x = ex + (0.45 if droite else -0.45)
        coude_y = ey + (-0.35 if math.sin(milieu) < 0 else 0.35)
        bout_x = coude_x + (0.75 if droite else -0.75)
        trait(d, ex, ey, coude_x, coude_y, couleur="3A3F47", epaisseur=1.0)
        trait(d, coude_x, coude_y, bout_x, coude_y, couleur="3A3F47", epaisseur=1.0)
        tx = bout_x + 0.12 if droite else bout_x - 0.12 - 3.3
        al = PP_ALIGN.LEFT if droite else PP_ALIGN.RIGHT
        texte(d, tx, coude_y - 0.2, 3.3, 0.35, t, taille=17, gras=True, align=al, couleur=COULEURS[k])
        texte(d, tx, coude_y + 0.18, 3.3, 1.0, c, taille=13, couleur=GRIS_T, align=al)
    rond(d, cx, cy, 1.55, "FFFFFF", avec_ombre=True, nom="centre")
    icone(d, "refresh", cx, cy - 0.22, 0.45, couleur="gris")
    texte(d, cx - 0.7, cy + 0.12, 1.4, 0.3, "Boucle MLOps", taille=13, gras=True, align=PP_ALIGN.CENTER)
    notes(d, "La boucle de vie du modèle. On collecte, on prédit, on supervise, on réentraîne. La supervision suit "
             "la dérive : si la confiance des derniers textes baisse, de nouveaux sujets apparaissent. Les "
             "corrections des lecteurs servent au réentraînement, et un nouveau modèle n'est promu que s'il ne fait "
             "pas moins bien, sur le même jeu de test.")

    # 8. le produit en ligne ------------------------------------------------------------------------------------
    d = prs.slides.add_slide(vierge)
    titre(d, "Le produit en ligne", "Le site, l'API et la chaîne Telegram : utilisables dès aujourd'hui.")
    carte(d, 0.7, 1.95, 7.75, 4.95, nom="cadre site")
    capture(d, "site_fil.png", 1.125, 2.15, w=6.9)
    texte(d, 0.95, 6.5, 7.25, 0.3, "Fil d'actualité : recherche, filtres, lien vers le texte officiel",
          taille=12, couleur=GRIS_T, align=PP_ALIGN.CENTER)
    carte(d, 8.75, 1.95, 3.9, 4.95, nom="cadre Telegram")
    capture(d, "telegram_alerte.png", 8.95, 2.2, w=3.5)
    liens = [("world", "veille-jo.onrender.com"), ("brand-telegram", "t.me/veille_jo_dj"),
             ("api", "…/api/docs"), ("git-branch", "github.com/abdourazakaden/veille-jo")]
    for k, (ic, lien) in enumerate(liens):
        y = 4.95 + k * 0.47
        rond_icone(d, 9.17, y + 0.17, 0.36, COULEURS[k], ic, anneau=False)
        texte(d, 9.48, y, 3.1, 0.34, lien, taille=11.5, ancre=MSO_ANCHOR.MIDDLE)
    notes(d, "Voici le produit : le site en ligne, avec son fil d'actualité, et une alerte publiée dans la chaîne "
             "Telegram. Nous allons le montrer en direct : dépôt d'un PDF du Journal officiel, puis une alerte de "
             "bout en bout, puis Grafana et GitHub Actions. Penser à réveiller le site cinq minutes avant.")

    # 9. bilan et suite -----------------------------------------------------------------------------------------
    d = prs.slides.add_slide(vierge)
    titre(d, "Bilan et suite")
    lignes = [("target", "Atteint", "Type 98,8 %, thème 0,838, collecte chaque matin, 0,33 ms par texte, "
                                    "déploiement continu."),
              ("alert-triangle", "À compléter", "Note humaine des résumés ; fiabilité de la collecte à mesurer sur "
                                                "plusieurs semaines."),
              ("bulb", "Ensuite", "Annoter 150 textes, plusieurs thèmes par texte, abonnements persistants, "
                                  "WhatsApp.")]
    for k, (ic, t, c) in enumerate(lignes):
        y = 1.75 + k * 1.6
        couleur = COULEURS[k]
        rond_icone(d, 1.2, y + 0.62, 0.9, couleur, ic, anneau=False)
        texte(d, 2.0, y + 0.18, 5.2, 0.38, t, taille=18, gras=True)
        texte(d, 2.0, y + 0.6, 5.2, 0.9, c, taille=14, couleur=GRIS_T)
        if k < 2:
            trait(d, 0.75, y + 1.47, 7.3, y + 1.47, couleur="D6DAE0", epaisseur=1.0)
    cx, cy = 10.3, 3.95
    for k, (diam, f) in enumerate([(4.0, "E4E7EB"), (3.15, "FFFFFF"), (2.35, "E4E7EB"), (1.55, "FFFFFF")]):
        rond(d, cx, cy, diam, f, nom=f"cible {k}")
    rond(d, cx, cy, 0.8, BLEU, avec_ombre=True, nom="centre de la cible")
    trait(d, 12.35, 1.75, cx + 0.18, cy - 0.2, couleur=TURQUOISE, epaisseur=4.0, fleche=True)
    forme(d, MSO_SHAPE.CHEVRON, 12.2, 1.55, 0.5, 0.42, fond=TURQUOISE, nom="empennage").rotation = 137
    texte(d, 8.0, 6.25, 4.6, 0.45, "Merci ! Des questions ?", taille=22, gras=True, align=PP_ALIGN.CENTER)
    notes(d, "En résumé : les objectifs de type, de thème, de fraîcheur et de temps de traitement sont atteints, et "
             "le déploiement est entièrement automatique. Il reste à faire noter les résumés par des humains et à "
             "mesurer la fiabilité de la collecte sur la durée. Ensuite : l'annotation manuelle, le multi-thème et "
             "WhatsApp. Merci, nous sommes prêts pour vos questions.")

    prs.save(SORTIE)
    print("Diapositives :", SORTIE, f"({len(prs.slides)} diapositives)")


if __name__ == "__main__":
    construire()
