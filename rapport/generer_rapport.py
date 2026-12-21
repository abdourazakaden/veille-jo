"""Rapport final du projet Veille JO (PDF), mis en page avec la charte du site.

    pip install reportlab
    python rapport/generer_rapport.py          ->  rapport/Rapport_Veille_JO.pdf

Les images sont dans rapport/img (captures du site en ligne, graphiques, schémas).
"""
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, Image, KeepTogether, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

ICI = Path(__file__).parent
IMG = ICI / "img"
SORTIE = ICI / "Rapport_Veille_JO.pdf"

# ------------------------------------------------------------------ charte (la même que le site)
MARINE, BLEU, BLEU_CIT, VERT = "#003977", "#2560A8", "#1B6CA8", "#007E26"
TEXTE, TEXTE2, GRIS, GRIS_BLOC = "#252525", "#54595F", "#F2F4F7", "#EAEAEA"
BORD, LIGNE, PIED = "#D9DDE3", "#E4E7EC", "#0B1F3A"
C = colors.HexColor

POLICES = Path("C:/Windows/Fonts")
for nom, fichier in (("Arial", "arial.ttf"), ("Arial-Bold", "arialbd.ttf"), ("Arial-Italic", "ariali.ttf"),
                     ("Arial-BoldItalic", "arialbi.ttf")):
    pdfmetrics.registerFont(TTFont(nom, str(POLICES / fichier)))
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial-Italic",
                              boldItalic="Arial-BoldItalic")

L_PAGE, H_PAGE = A4
MARGE = 2 * cm
LARGEUR = L_PAGE - 2 * MARGE

corps = ParagraphStyle("corps", fontName="Arial", fontSize=10.2, leading=14.8, textColor=C(TEXTE), spaceAfter=6)
puce = ParagraphStyle("puce", parent=corps, leftIndent=13, bulletIndent=2, spaceAfter=3.5)
etiquette = ParagraphStyle("etiquette", fontName="Arial-Bold", fontSize=8.4, leading=11, textColor=C(VERT),
                           spaceBefore=4, spaceAfter=1, keepWithNext=1)
titre1 = ParagraphStyle("titre1", fontName="Arial-Bold", fontSize=17, leading=21, textColor=C(MARINE),
                        spaceAfter=9, keepWithNext=1)
titre2 = ParagraphStyle("titre2", fontName="Arial-Bold", fontSize=12, leading=16, textColor=C(BLEU),
                        spaceBefore=9, spaceAfter=4, keepWithNext=1)
legende = ParagraphStyle("legende", fontName="Arial-Italic", fontSize=8.6, leading=11.5, textColor=C(TEXTE2),
                         alignment=1, spaceBefore=5, spaceAfter=12)
cellule = ParagraphStyle("cellule", fontName="Arial", fontSize=8.9, leading=11.8, textColor=C(TEXTE))
cellule_entete = ParagraphStyle("cellule_entete", parent=cellule, fontName="Arial-Bold", textColor=C(TEXTE2))
chiffre = ParagraphStyle("chiffre", fontName="Arial-Bold", fontSize=19, leading=23, textColor=C(MARINE))
chiffre_legende = ParagraphStyle("chiffre_legende", fontName="Arial", fontSize=8.5, leading=11, textColor=C(TEXTE2))
encadre_titre = ParagraphStyle("encadre_titre", fontName="Arial-Bold", fontSize=8.4, leading=11,
                               textColor=C(BLEU_CIT), spaceAfter=3)
encadre_corps = ParagraphStyle("encadre_corps", parent=corps, spaceAfter=0)

N_FIGURE = [0]


# ------------------------------------------------------------------ briques de mise en page
INSECABLE = "\u00a0"


def fr(texte):
    """Espaces insécables : « 58 240 », « 98,8 % », « 7 h », « Finances », « : »."""
    texte = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", INSECABLE, texte)
    texte = re.sub(r"(?<=\d) (?=%|Mo\b|ms\b|s\b|h\b|min\b)", INSECABLE, texte)
    texte = texte.replace("« ", "«" + INSECABLE).replace(" »", INSECABLE + "»")
    return re.sub(r" (?=[:;?!](?:\s|$|<))", INSECABLE, texte)


def p(texte, style=corps):
    return Paragraph(fr(texte), style)


def puces(elements, numeros=False):
    return [Paragraph(fr(e), puce, bulletText=f"{k}." if numeros else "•") for k, e in enumerate(elements, 1)]


class Titre(Paragraph):
    """Titre de section repris dans le sommaire et dans les signets du PDF."""

    def __init__(self, texte, niveau):
        super().__init__(texte, titre1 if niveau == 0 else titre2)
        self.niveau, self.texte_sommaire = niveau, texte


def section(numero, titre, sur_titre):
    return [CondPageBreak(5 * cm), p(sur_titre.upper(), etiquette), Titre(f"{numero}. {titre}", 0)]


def sous_section(titre):
    return Titre(titre, 1)


def tableau(lignes, largeurs, gras_premiere_colonne=False):
    donnees = [[Paragraph(fr(c), cellule_entete) for c in lignes[0]]]
    for ligne in lignes[1:]:
        donnees.append([Paragraph(fr(f"<b>{c}</b>" if (j == 0 and gras_premiere_colonne) else c), cellule)
                        for j, c in enumerate(ligne)])
    t = Table(donnees, colWidths=[LARGEUR * x for x in largeurs], repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C(GRIS)),
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, C(BORD)),
        ("LINEBELOW", (0, 0), (-1, -1), 0.6, C(LIGNE)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    return [t, Spacer(1, 10)]


def chiffres(elements):
    """Tuiles de chiffres clés, comme sur la page Statistiques du site."""
    n, ecart = len(elements), 8
    largeur = (LARGEUR - ecart * (n - 1)) / n
    ligne, largeurs = [], []
    for k, (valeur, texte) in enumerate(elements):
        ligne.append([Paragraph(fr(valeur), chiffre), Paragraph(fr(texte), chiffre_legende)])
        largeurs.append(largeur)
        if k < n - 1:
            ligne.append("")
            largeurs.append(ecart)
    t = Table([ligne], colWidths=largeurs, hAlign="LEFT")
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 9),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 10), ("LEFTPADDING", (0, 0), (-1, -1), 10)]
    for k in range(0, 2 * n - 1, 2):
        style.append(("BOX", (k, 0), (k, 0), 0.8, C(BORD)))
    t.setStyle(TableStyle(style))
    return [t, Spacer(1, 12)]


def encadre(titre, texte):
    """Bloc « citation » du site : fond gris clair, trait bleu à gauche."""
    t = Table([[[Paragraph(titre.upper(), encadre_titre), Paragraph(fr(texte), encadre_corps)]]], colWidths=[LARGEUR])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C(GRIS)), ("LINEBEFORE", (0, 0), (0, -1), 3, C(BLEU_CIT)),
        ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 13), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
    ]))
    return [Spacer(1, 3), t, Spacer(1, 11)]


def figure(nom, texte, largeur=1.0, cadre=True, recadrer=None):
    N_FIGURE[0] += 1
    chemin = IMG / nom
    lu = ImageReader(str(chemin))
    lw, lh = lu.getSize()
    w = LARGEUR * largeur
    h = w * lh / lw
    image = Image(str(chemin), width=w, height=h)
    if cadre:
        image = Table([[image]], colWidths=[w + 2])
        image.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, C(BORD)), ("LEFTPADDING", (0, 0), (-1, -1), 1),
                                   ("RIGHTPADDING", (0, 0), (-1, -1), 1), ("TOPPADDING", (0, 0), (-1, -1), 1),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    return [KeepTogether([image, Paragraph(fr(f"Figure {N_FIGURE[0]} : {texte}"), legende)])]


# ------------------------------------------------------------------ pages
def couverture(cv, doc):
    cv.saveState()
    # en-tête blanc, comme le site : logo à gauche, menu à droite (rubrique active soulignée)
    cv.drawImage(str(IMG / "marque.png"), MARGE, H_PAGE - 62, height=42, width=42 * 3.3, mask="auto")
    x = L_PAGE - MARGE
    for k, mot in enumerate(reversed(["Données", "Modèles", "Déploiement", "Rapport"])):
        cv.setFont("Arial-Bold" if k == 0 else "Arial", 10.5)
        cv.setFillColor(C(MARINE) if k == 0 else C(TEXTE))
        w = cv.stringWidth(mot, "Arial-Bold" if k == 0 else "Arial", 10.5)
        cv.drawString(x - w, H_PAGE - 44, mot)
        if k == 0:
            cv.setStrokeColor(C(MARINE)); cv.setLineWidth(2.2)
            cv.line(x - w - 4, H_PAGE - 54, x + 4, H_PAGE - 54)
        x -= w + 22
    # bandeau bleu marine
    haut = H_PAGE - 78
    cv.setFillColor(C(MARINE)); cv.rect(0, haut - 236, L_PAGE, 236, stroke=0, fill=1)
    cv.setFillColor(C("#9DC1EA")); cv.setFont("Arial-Bold", 9)
    cv.drawString(MARGE, haut - 46, "DÉPLOIEMENT DES MODÈLES D'IA  ·  MASTER 2 IA SECTORIELLE", charSpace=0.6)
    cv.setFillColor(colors.white); cv.setFont("Arial-Bold", 40)
    cv.drawString(MARGE, haut - 98, "Veille JO")
    cv.setFont("Arial", 16)
    cv.drawString(MARGE, haut - 132, "Veille automatique du Journal officiel de Djibouti :")
    cv.drawString(MARGE, haut - 154, "collecte, classement, résumé et alertes")
    cv.setFillColor(C("#C9D6E8")); cv.setFont("Arial", 10.5)
    cv.drawString(MARGE, haut - 194, "Rapport de projet  ·  décembre 2026")
    # capture du site en ligne, dans un cadre
    lw, lh = ImageReader(str(IMG / "site_fil.png")).getSize()
    w = LARGEUR
    h = w * lh / lw
    y = haut - 236 - 26 - h
    cv.setFillColor(C("#E8ECF2")); cv.rect(MARGE + 3, y - 3, w, h, stroke=0, fill=1)
    cv.drawImage(str(IMG / "site_fil.png"), MARGE, y, width=w, height=h)
    cv.setStrokeColor(C(BORD)); cv.setLineWidth(0.8); cv.rect(MARGE, y, w, h, stroke=1, fill=0)
    # informations
    y_info = y - 36
    blocs = [("BINÔME", ["Mahamoud Isman Robleh", "Abdourazak Aden Abdillahi"]),
             ("ENSEIGNANT", ["M. Mephu"]),
             ("ÉTABLISSEMENT", ["Université de Djibouti", "Master 2 IA sectorielle"]),
             ("EN LIGNE", ["veille-jo.onrender.com", "t.me/veille_jo_dj"])]
    debuts = [0, 0.33, 0.52, 0.77]
    for k, (titre, lignes) in enumerate(blocs):
        bx = MARGE + debuts[k] * LARGEUR
        cv.setFillColor(C(VERT)); cv.setFont("Arial-Bold", 8.2)
        cv.drawString(bx, y_info, titre, charSpace=0.5)
        cv.setFillColor(C(TEXTE)); cv.setFont("Arial", 10.3)
        for j, l in enumerate(lignes):
            cv.drawString(bx, y_info - 16 - 14 * j, l)
    # pied sombre, comme le site
    cv.setFillColor(C(PIED)); cv.rect(0, 0, L_PAGE, 46, stroke=0, fill=1)
    cv.setFillColor(colors.white); cv.setFont("Arial", 9)
    cv.drawString(MARGE, 19, "Service non officiel : seul le texte publié au Journal officiel fait foi.")
    cv.setFillColor(C("#C9D6E8"))
    t = "github.com/abdourazakaden/veille-jo"
    cv.drawString(L_PAGE - MARGE - cv.stringWidth(t, "Arial", 9), 19, t)
    cv.restoreState()


def page_courante(cv, doc):
    cv.saveState()
    cv.drawImage(str(IMG / "marque.png"), MARGE, H_PAGE - 1.62 * cm, height=20, width=20 * 3.3, mask="auto")
    cv.setFont("Arial", 8.5); cv.setFillColor(C(TEXTE2))
    t = "Rapport de projet  ·  Déploiement des modèles d'IA"
    cv.drawString(L_PAGE - MARGE - cv.stringWidth(t, "Arial", 8.5), H_PAGE - 1.38 * cm, t)
    cv.setStrokeColor(C(LIGNE)); cv.setLineWidth(0.8)
    cv.line(MARGE, H_PAGE - 1.85 * cm, L_PAGE - MARGE, H_PAGE - 1.85 * cm)
    cv.line(MARGE, 1.45 * cm, L_PAGE - MARGE, 1.45 * cm)
    cv.drawString(MARGE, 1.0 * cm, "Veille JO  ·  service non officiel  ·  M2 IA sectorielle, Université de Djibouti")
    n = f"{doc.page}"
    cv.setFont("Arial-Bold", 8.5); cv.setFillColor(C(MARINE))
    cv.drawString(L_PAGE - MARGE - cv.stringWidth(n, "Arial-Bold", 8.5), 1.0 * cm, n)
    cv.restoreState()


class Document(BaseDocTemplate):
    def __init__(self, chemin):
        super().__init__(str(chemin), pagesize=A4, title="Veille JO – rapport de projet",
                         author="Mahamoud Isman Robleh, Abdourazak Aden Abdillahi",
                         subject="Déploiement des modèles d'IA – M2 IA sectorielle, Université de Djibouti")
        cadre = Frame(MARGE, 1.9 * cm, LARGEUR, H_PAGE - 1.9 * cm - 2.35 * cm, id="corps",
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([PageTemplate("couverture", [cadre], onPage=couverture),
                               PageTemplate("contenu", [cadre], onPage=page_courante)])

    def afterFlowable(self, f):
        if isinstance(f, Titre):
            cle = f"t{id(f)}"
            self.canv.bookmarkPage(cle)
            self.canv.addOutlineEntry(f.texte_sommaire, cle, level=f.niveau, closed=f.niveau > 0)
            if f.niveau == 0:
                self.notify("TOCEntry", (0, f.texte_sommaire, self.page, cle))


# ------------------------------------------------------------------ contenu
def contenu():
    s = [Spacer(1, 1), NextPageTemplate("contenu"), PageBreak()]

    # page 2 : en bref, chiffres clés, sommaire
    s += [p("EN BREF", etiquette), Paragraph("Le projet en une page", titre1)]
    s += encadre("Ce que fait Veille JO",
                 "Chaque matin, Veille JO récupère les nouveaux textes publiés sur journalofficiel.dj, détermine "
                 "leur <b>type</b> (une règle sur le titre) et leur <b>thème</b> parmi 13 (TF-IDF + SVM calibré), "
                 "en extrait le <b>résumé</b> (l'article 1er) et les informations clés, puis les <b>diffuse</b> : "
                 "site web, chaîne Telegram avec un mot-clé par thème, bot avec abonnements. Le système tourne en "
                 "ligne (Render, Hugging Face, GitHub Actions) et en local (Docker Compose, supervision Prometheus "
                 "et Grafana). Chaque modification passe par 66 tests avant d'être mise en ligne, et un nouveau "
                 "modèle n'est promu que s'il ne fait pas moins bien que l'ancien.")
    s += chiffres([("58 240", "textes du Journal officiel collectés et traités"),
                   ("0,838", "F1 macro du thème sur 2 456 textes de test"),
                   ("0,995", "F1 macro du type de texte (règle sur le titre)"),
                   ("66", "tests automatiques avant chaque mise en ligne")])
    toc = TableOfContents()
    toc.levelStyles = [ParagraphStyle("toc0", fontName="Arial", fontSize=10.5, leading=17, textColor=C(TEXTE),
                                      leftIndent=0, firstLineIndent=0)]
    toc.dotsMinLevel = 0
    s += [Spacer(1, 6), p("SOMMAIRE", etiquette), Spacer(1, 4), toc, PageBreak()]

    # 1. contexte
    s += section(1, "Contexte et objectif", "Pourquoi ce projet")
    s += [p("Le Journal officiel de la République de Djibouti publie ses textes en ligne sur journalofficiel.dj : "
            "lois, décrets, arrêtés, décisions. Le site en compte 58 240, dont environ 1 200 mis en ligne en 2026, "
            "soit une centaine par mois. On peut les consulter un par un, mais rien ne prévient un lecteur qu'un "
            "texte qui le concerne vient de paraître : un employeur rate un arrêté sur le travail, un transitaire "
            "un décret sur le port, un journaliste passe des heures à chercher."),
          p("Veille JO comble ce manque. Chaque jour, le système récupère les nouveaux textes, détermine leur type "
            "et leur thème, en extrait l'essentiel et l'annonce aux personnes intéressées. Il renvoie toujours au "
            "texte officiel : c'est un service de tri, non officiel, qui ne remplace pas la lecture du Journal "
            "officiel."),
          p("Le module portant sur le déploiement, nous avons visé un <b>cycle de vie complet</b> plutôt qu'un "
            "modèle isolé : collecte planifiée, API, interface, conteneurs, intégration continue, supervision, "
            "détection de dérive et réentraînement contrôlé."),
          sous_section("Ce qui a changé depuis la proposition")]
    s += tableau([
        ["Prévu dans la proposition", "Réalisé", "Pourquoi"],
        ["Thème : TF-IDF, puis CamemBERT affiné", "TF-IDF + SVM calibré",
         "F1 macro 0,838 dès le modèle simple, 0,3 ms par texte sur un processeur ordinaire"],
        ["Résumé extractif, comparé à un modèle léger", "Règles en production, CamemBERT en service local",
         "CamemBERT mesuré moins précis, et trop lourd pour l'hébergement gratuit (section 3.7)"],
        ["Base SQLite ou PostgreSQL", "SQLite", "Un seul écrivain (la collecte), lecture rapide, fichier facile à publier"],
        ["Fonctionnement en local", "Local (Docker Compose) et en ligne (Render, Hugging Face)",
         "Montrer un vrai déploiement, accessible au jury"],
        ["Alertes par bot Telegram", "Bot et chaîne publique @veille_jo_dj",
         "Le disque de l'hébergement gratuit est effacé à chaque redémarrage ; la chaîne garde ses membres"],
        ["Résumé quotidien par courriel (bonus)", "Non réalisé", "Priorité donnée à la chaîne Telegram"],
    ], [0.3, 0.3, 0.4])

    # 2. données
    s += section(2, "Les données", "Données")
    s += [sous_section("2.1 Collecte"),
          p("Le site journalofficiel.dj repose sur WordPress, qui expose une API publique au format JSON "
            "(<font face='Arial-Italic'>wp-json/wp/v2/texte-juridique</font>). Chaque texte y figure avec son "
            "titre, son <b>texte intégral</b> en HTML (pas de scan), sa date de mise en ligne et deux étiquettes : "
            "la nature du texte (38 valeurs) et l'institution signataire. Le fichier robots.txt autorise la "
            "consultation. Le notebook 01 a collecté les 58 240 textes, une requête par seconde, avec reprise en "
            "cas de coupure ; la collecte quotidienne ne demande ensuite que les textes récents.")]
    s += chiffres([("58 240", "textes collectés"), ("12 511", "textes de la République (depuis 1977)"),
                   ("45 723", "textes de l'époque coloniale"), ("55 848", "textes utilisables (non vides, sans doublon)")])
    s += [sous_section("2.2 Qualité des données")]
    s += tableau([
        ["Problème", "Constat", "Correction"],
        ["Dates impossibles", "13 dates (1392, 1650, 1793…) : siècle mal saisi",
         "Année reprise du titre ou du numéro (« n° 73-135 » → 1973) : 7 corrigées"],
        ["Type manquant", "2 556 textes sans nature", "Règle sur le premier mot du titre (section 3.1)"],
        ["Institutions", "201 noms, avec des doublons d'écriture", "Normalisation (casse, accents, apostrophes) : 148 noms"],
        ["Vides et doublons", "159 contenus vides, 2 233 contenus répétés",
         "Retirés de l'entraînement : un même texte ne doit pas être à la fois en entraînement et en test"],
        ["Textes nominatifs", "15,6 % (nominations, mutations, congés)", "Repérés : jamais annoncés dans les alertes"],
    ], [0.2, 0.36, 0.44], gras_premiere_colonne=True)
    s += [sous_section("2.3 Des étiquettes de thème par supervision faible"),
          p("Aucun texte n'a de thème. Nous en avons tiré un du <b>ministère signataire</b> : un texte signé par "
            "le ministère de la Santé parle presque toujours de santé. Les 148 institutions ont été regroupées "
            "en 13 thèmes stables par mots-clés (le portefeuille principal, ou ce qui suit « chargé de » pour un "
            "ministre délégué). Les institutions génériques (Assemblée nationale, Présidence, aucune institution) "
            "peuvent signer sur n'importe quel sujet : leurs textes sont justement ceux que le modèle doit classer."),
          p("Résultat : 12 279 textes étiquetés pour l'entraînement et le test, et 43 569 textes à prédire. Les "
            "classes sont très déséquilibrées (35 textes « Affaires étrangères » contre 2 729 « Finances, budget "
            "et économie ») : nous pondérons les classes à l'entraînement et suivons le <b>F1 macro</b>, où chaque "
            "thème compte autant.")]
    s += encadre("Limite assumée",
                 "Ces étiquettes sont imparfaites : un ministère « du travail, chargé de la réforme de "
                 "l'administration » publie aussi sur la fonction publique. Les scores du modèle sont donc mesurés "
                 "par rapport à ces étiquettes. Un jeu de 150 textes à annoter à la main est prêt "
                 "(donnees/a_annoter.csv) ; il reste à remplir.")

    # 3. modèles
    s += section(3, "Les modèles", "Modèles")
    s += [sous_section("3.1 Type de texte : une règle suffit"),
          p("Le premier mot du titre (« Décret n°… », « Arrêté n°… ») donne le type. Comparée à l'étiquette du "
            "site, la règle obtient <b>98,8 % d'exactitude</b> et un <b>F1 macro de 0,995</b> sur les cinq types "
            "principaux (53 339 textes). Les désaccords viennent surtout du site, qui étiquette les arrêtés de "
            "promulgation de façon incohérente. Nous n'avons donc pas entraîné de modèle pour le type : la règle "
            "est quasi parfaite, instantanée et explicable."),
          sous_section("3.2 Thème : préparation des textes")]
    s += puces(["<b>Entrée</b> : le titre et les 3 000 premiers caractères du texte.",
                "<b>Le numéro du texte est retiré</b> : « n° 2014-497/PR/MTRA » contient le sigle du ministère, donc "
                "la réponse. Sans ce retrait, le modèle apprendrait les sigles et échouerait sur les textes de "
                "l'Assemblée ou de la Présidence, ceux qu'il doit justement classer.",
                "<b>Les nombres sont exclus</b> du vocabulaire : sinon le modèle apprend les années, c'est-à-dire "
                "l'époque d'un ministère, et non le sujet du texte.",
                "<b>Découpage stratifié</b> 80 % / 20 % avec une graine fixe : 9 823 textes d'entraînement et "
                "2 456 de test."])
    s += [sous_section("3.3 Comparaison des modèles"),
          p("Mêmes données, même découpage, mêmes mesures pour tous les modèles, comme dans notre comparaison "
            "Orange / Weka. Les classes sont pondérées (<i>class_weight = balanced</i>).")]
    s += figure("graph_modeles.png", "F1 macro des modèles de thème sur le même jeu de test (notebook 03). En "
                "bleu foncé, le modèle déployé.", largeur=0.92, cadre=False)
    s += tableau([
        ["Modèle", "Accuracy", "F1 macro", "Entraînement", "Prédiction", "Taille"],
        ["Référence naïve (thème le plus fréquent)", "0,222", "0,028", "3,8 s", "0,33 ms", "1,2 Mo"],
        ["TF-IDF + Naive Bayes", "0,852", "0,807", "3,7 s", "0,33 ms", "13,2 Mo"],
        ["TF-IDF + régression logistique", "0,889", "0,831", "18,9 s", "0,31 ms", "10,7 Mo"],
        ["TF-IDF + SVM linéaire", "0,899", "0,856", "5,5 s", "0,34 ms", "8,4 Mo"],
        ["<b>TF-IDF + SVM calibré (retenu)</b>", "<b>0,892</b>", "<b>0,840</b>", "7,6 s", "0,33 ms", "21,2 Mo"],
    ], [0.33, 0.12, 0.11, 0.17, 0.14, 0.13])
    s += encadre("Pourquoi le SVM calibré plutôt que le SVM brut",
                 "Le SVM linéaire a le meilleur F1, mais il ne donne pas de probabilité. Or la probabilité sert "
                 "trois fois en production : afficher une confiance, répondre « Incertain » plutôt que se tromper, "
                 "et surveiller la dérive. Le calibrage (3 plis) coûte 1,6 point de F1 : c'est le prix d'un modèle "
                 "qui sait dire quand il doute.")
    s += [sous_section("3.4 Seuil de confiance"),
          p("En dessous d'un seuil, le site affiche « Incertain » plutôt qu'un thème probablement faux. Le seuil "
            "de <b>0,35</b> garde 98,5 % des textes classés, avec 90 % d'exactitude ; monter à 0,60 porterait "
            "l'exactitude à 94 %, mais laisserait 13 % des textes sans thème.")]
    s += figure("graph_seuil.png", "Part des textes classés et exactitude de ces textes selon le seuil de "
                "confiance (jeu de test).", largeur=0.92, cadre=False)
    s += [sous_section("3.5 Robustesse")]
    s += puces(["<b>Validation croisée à 5 plis</b> : F1 macro 0,833 ± 0,010.",
                "<b>Version en production, theme_v2</b> : entraînée après la correction d'une règle de préparation "
                "qui coupait « no » au milieu des mots (« économie » devenait « eco »). Sur les mêmes 2 456 textes "
                "de test : accuracy 0,891 et F1 macro 0,838, contre 0,840 pour theme_v1. L'écart est dix fois plus "
                "petit que la variation d'un pli à l'autre : les deux versions se valent, mais la v2 lit les vrais "
                "mots.",
                "<b>Point faible</b> : « Affaires étrangères » (35 exemples) n'obtient qu'un F1 de 0,44, sur 7 "
                "textes de test seulement.",
                "<b>Essai non supervisé</b> : un K-Means sur les mêmes vecteurs (réduits à 100 dimensions) regroupe "
                "les textes par forme et par époque (nominations, salaires, textes coloniaux), pas par sujet. "
                "Utilisé comme classeur, il n'atteint qu'un F1 macro de 0,135 avec 13 groupes. Les étiquettes, "
                "même imparfaites, sont indispensables."])
    s += [sous_section("3.6 Expliquer chaque décision"),
          p("Pour chaque texte analysé, l'API renvoie les <b>trois thèmes les plus probables</b> et les <b>mots "
            "qui ont le plus pesé</b> : le poids TF-IDF du mot dans le texte, multiplié par son coefficient dans "
            "le SVM du thème choisi. Le site les affiche (figure 7) : on vérifie ainsi qu'un décret est classé "
            "« Finances » parce qu'il parle de « développement économique » et de « crédit », et non par hasard.")]
    s += [sous_section("3.7 Résumé : des règles plutôt qu'un modèle de langage"),
          p("Un texte juridique a une structure régulière : l'article 1er porte presque toujours la décision. Le "
            "résumé de production est le début de cet article (350 caractères au plus) : chaque mot vient du "
            "texte officiel, rien n'est inventé. Les règles ont été corrigées au fil des mesures :")]
    s += puces(["« Article 10 » ou « l'article 152 » étaient pris pour l'article 1er, défaut révélé par la "
                "mesure des nombres inventés ;",
                "« Article ler » (erreur de numérisation, 353 textes) et « Article I » (chiffres romains, 98 textes) "
                "sont reconnus ;",
                "dans un texte modificatif, l'ancienne version (« AU LIEU DE : … LIRE : ») est retirée : 610 "
                "résumés améliorés ;",
                "l'intertitre de l'article (« Objet », « Dispositions générales », « Définitions ») est retiré : 272 "
                "résumés améliorés."])
    s += [p("Nous avons comparé ces règles à <b>CamemBERT</b> (<i>dangvantuan/sentence-camembert-base</i>), qui "
            "choisit les phrases les plus proches de l'objet du texte et du reste du texte. Mesures sur 50 textes "
            "réglementaires (notebook 04) :")]
    s += tableau([
        ["Critère", "Règles (production)", "CamemBERT"],
        ["Formules sans intérêt (signature, publication)", "0 %", "0 %"],
        ["Nombres absents du texte d'origine", "0 %", "0 %"],
        ["Article 1er couvert", "100 %", "60 %"],
        ["Temps par texte", "moins de 1 ms", "environ 1 s"],
        ["Taille du modèle", "aucun modèle", "440 Mo"],
    ], [0.5, 0.25, 0.25])
    s += encadre("Décision",
                 "Les règles restent en production : elles vont droit à la décision et tiennent dans l'hébergement "
                 "gratuit. CamemBERT est proposé comme service séparé dans la version Docker locale (bouton "
                 "« Résumé CamemBERT »). Une grille de notation à l'aveugle de 20 textes est prête pour un avis "
                 "humain.")
    s += [sous_section("3.8 Informations clés"),
          p("Des expressions régulières extraient le <b>numéro</b> du texte (trouvé dans 96,5 % des titres), la "
            "<b>date de signature</b> (5,8 % seulement : la mention « Fait à Djibouti, le… » manque souvent dans "
            "le texte en ligne, d'où l'usage de la date de publication) et les <b>textes modifiés</b> (8,2 % de "
            "textes modificatifs repérés).")]

    # 4. architecture
    s += section(4, "Architecture logicielle", "Architecture")
    s += [p("Le code des notebooks est passé dans un paquet Python, <b>veille_jo</b>, utilisé par tous les "
            "services : la même fonction de traitement sert à la collecte, à l'API, au site et aux tests.")]
    s += tableau([
        ["Dossier", "Rôle"],
        ["veille_jo/", "traitement (règles), modele et modele_leger (thème), pipeline, fichiers (PDF, Word), "
                       "resume_ia (CamemBERT), metriques, bd"],
        ["api/", "API FastAPI : /textes, /textes/{id}, /predire, /stats, /themes, /retour, /collecter, /alertes, "
                 "/metrics, /sante"],
        ["interface/", "site Streamlit (3 pages), son thème et son logo"],
        ["bot/", "bot Telegram et envoi des alertes dans la chaîne"],
        ["scripts/", "collecteur, predire_tout, reentrainer, exporter_modele_leger, publier_hf, demo_bout_en_bout"],
        ["resumeur/", "service CamemBERT (FastAPI, port 8100)"],
        ["deploiement/, en_ligne/", "Prometheus et Grafana ; image en ligne (nginx, site et API)"],
        ["tests/", "66 tests automatiques"],
    ], [0.22, 0.78], gras_premiere_colonne=True)
    s += [p("En local, <i>docker compose up</i> lance <b>sept services</b> : api, interface, collecteur "
            "(APScheduler, chaque jour à 7 h), bot, resumeur, prometheus et grafana. La base SQLite est partagée "
            "par un volume ; seul le collecteur y écrit.")]
    s += figure("schema_architecture.png", "Les services de Veille JO et la circulation des données.", cadre=False)

    # 5. déploiement
    s += section(5, "Déploiement en ligne", "Déploiement")
    s += [p("Le site est en ligne à l'adresse <b>https://veille-jo.onrender.com</b>. Tout tient dans des offres "
            "gratuites, ce qui a imposé plusieurs choix.")]
    s += [sous_section("5.1 Contraintes de l'hébergement gratuit et nos réponses")]
    s += tableau([
        ["Contrainte (Render gratuit)", "Réponse"],
        ["512 Mo de mémoire", "Modèle exporté en tableaux numpy, sans scikit-learn : mêmes prédictions, vérifiées "
                              "par un test. API, site et nginx dans un seul conteneur : environ 270 Mo."],
        ["Disque effacé à chaque redémarrage", "Base publiée sur Hugging Face (36 Mo : 12 517 textes depuis 1977, "
                                               "sans HTML ni donnée personnelle), téléchargée au démarrage puis "
                                               "complétée par la collecte."],
        ["Service endormi après 15 min sans visite", "La collecte de 7 h le réveille ; une visite le réveille en "
                                                     "30 à 60 secondes."],
        ["Aucune mémoire durable des alertes envoyées", "GitHub garde la date de la dernière collecte réussie et "
                                                        "l'envoie (paramètre alertes_depuis) : chaque texte n'est "
                                                        "annoncé qu'une fois, même après un redémarrage."],
    ], [0.32, 0.68], gras_premiere_colonne=True)
    s += figure("schema_en_ligne.png", "Le déploiement en ligne : intégration continue, hébergement, données et "
                "alertes.", cadre=False)
    s += [sous_section("5.2 Intégration et déploiement continus"),
          p("À chaque <i>git push</i>, GitHub Actions (ci.yml) lance trois tâches : les 66 tests, la construction "
            "de l'image Docker locale avec un démarrage de l'API, puis la construction de l'image en ligne avec un "
            "test du site et de l'API derrière nginx. <b>Render ne redéploie que si les trois sont vertes.</b> "
            "Une seconde tâche (collecte.yml) appelle chaque matin la collecte.")]
    s += figure("github_runs.png", "Historique GitHub Actions : chaque commit passe les tests avant la mise en "
                "ligne, et la collecte quotidienne tourne seule.", largeur=0.9)
    s += [sous_section("5.3 Sécurité et données personnelles")]
    s += puces(["Les routes d'administration (collecte, alertes) exigent un jeton (en-tête X-Token). Jetons et "
                "mots de passe sont rangés dans les secrets de Render et de GitHub, jamais dans le dépôt.",
                "La base publique ne contient ni abonnés ni corrections de lecteurs ; les textes nominatifs ne sont "
                "jamais annoncés.",
                "Un fichier déposé sur le site est lu en mémoire puis oublié : rien n'est enregistré.",
                "Chaque page et chaque alerte rappellent que le service n'est pas officiel. Le site reprend les "
                "codes de lecture de journalofficiel.dj mais garde son nom et son logo, sans emblème officiel."])

    # 6. diffusion
    s += section(6, "Diffusion : le site et Telegram", "Diffusion")
    s += [sous_section("6.1 Le site"),
          p("Trois pages, dans un menu en haut. Le <b>Fil d'actualité</b> présente les derniers textes en cartes "
            "(type et numéro, date, titre, thème et confiance, résumé, lien vers le texte officiel), avec recherche "
            "et filtres ; le bouton « Thème incorrect ? » enregistre une correction. La page <b>Tester le "
            "modèle</b> accepte un extrait du Journal officiel en PDF, Word ou texte (10 Mo au plus) : le fichier "
            "est découpé en textes, le préambule (« VU… ») est retiré, puis le site affiche le type, le thème, "
            "l'explication et le résumé. La page <b>Statistiques</b> présente la base, le modèle et les collectes.")]
    s += figure("site_fil.png", "Le fil d'actualité du site en ligne.")
    s += figure("site_tester_resultat.png", "Analyse du PDF du décret n° 2026-216 déposé sur le site : même thème, "
                "même confiance (85 %) et même résumé que la collecte automatique.")
    s += [sous_section("6.2 Les alertes Telegram"),
          p("Chaque nouveau texte réglementaire est publié dans la chaîne publique <b>@veille_jo_dj</b> avec des "
            "mots-clés (#Finances, #Décret) : toucher un mot-clé affiche tous les textes de ce thème. Les abonnés "
            "du bot (commandes /themes, /abonnements, /derniers, /chercher) reçoivent aussi les textes de leurs "
            "thèmes. Au plus 15 messages par collecte, puis un renvoi vers le site, pour ne pas inonder la chaîne "
            "si le Journal officiel met en ligne des centaines de textes d'un coup.")]
    s += figure("telegram_alerte.png", "Une alerte publiée dans la chaîne @veille_jo_dj.", largeur=0.62)

    # 7. supervision
    s += section(7, "Supervision et boucle MLOps", "Supervision")
    s += [sous_section("7.1 Ce que nous surveillons"),
          p("L'API expose ses mesures au format Prometheus (/metrics). Le tableau Grafana « Veille JO – "
            "supervision » en présente dix : textes en base, dernière collecte réussie et son âge, nouveaux textes, "
            "corrections des lecteurs, requêtes par route, temps de réponse (95e centile), prédictions par thème "
            "et deux indicateurs de dérive.")]
    s += figure("grafana.png", "Le tableau Grafana après 10 minutes de requêtes de test (version Docker locale).")
    s += encadre("Détection de dérive",
                 "La confiance moyenne des 100 derniers textes est comparée à celle du jeu de test (0,823). Si de "
                 "nouveaux ministères ou de nouveaux sujets apparaissent, la confiance baisse et la part de textes "
                 "« Incertain » monte, avant même d'avoir des étiquettes pour mesurer l'erreur.")
    s += [p("La supervision a révélé deux défauts, corrigés depuis : le modèle se chargeait à la première requête "
            "(temps de réponse de 5 s), et la recherche du service CamemBERT absent bloquait l'API pendant 4 s. "
            "Le modèle est désormais chargé au démarrage et le service vérifié en arrière-plan. Le tableau montre "
            "aussi une limite de la version locale : la liste des textes (/textes) y met 4 à 7 s, car la base "
            "complète (435 Mo) est lue à travers le partage de fichiers de Docker Desktop. En ligne, avec la base "
            "allégée, la même requête prend 0,5 s et /sante 0,2 s."),
          sous_section("7.2 Boucle de réentraînement"),
          p("Les corrections des lecteurs (bouton « Thème incorrect ? ») et les annotations manuelles alimentent "
            "<i>scripts/reentrainer</i>. Le script entraîne une nouvelle version avec les mêmes réglages et le même "
            "découpage, la compare à la version en production sur le même jeu de test et <b>ne la promeut que si "
            "le F1 macro ne baisse pas de plus de 0,5 point</b>. Chaque essai est noté dans modeles/registre.json "
            "et la version active dans modeles/PRODUCTION ; un retour arrière tient en une commande. La "
            "préparation des textes est versionnée avec le modèle : une ancienne version garde sa propre "
            "préparation."),
          sous_section("7.3 Tests"),
          p("Les 66 tests couvrent les règles de traitement, la lecture des fichiers déposés (PDF et Word fabriqués "
            "dans le test), toutes les routes de l'API, les alertes (sans rien envoyer), le résumé CamemBERT (avec "
            "un encodeur factice), l'équivalence du modèle allégé et la non-régression du modèle déployé, qui doit "
            "retrouver le score noté dans sa fiche.")]

    # 8. évaluation
    s += section(8, "Résultats par rapport aux objectifs", "Évaluation")
    s += [p("Les objectifs chiffrés venaient de la proposition de projet.")]
    s += tableau([
        ["Objectif", "Cible", "Résultat", "Bilan"],
        ["Exactitude du type", "95 % ou plus", "98,8 % (F1 macro 0,995)", "<font color='#007E26'><b>Atteint</b></font>"],
        ["F1 macro du thème", "0,80 ou plus", "0,838 sur le test ; 0,833 ± 0,010 en validation croisée",
         "<font color='#007E26'><b>Atteint</b></font>"],
        ["Fidélité du résumé", "4 / 5 ou plus", "0 % de nombre inventé et 100 % de l'article 1er sur 50 textes ; "
                                               "la note humaine reste à faire", "<b>Partiel</b>"],
        ["Fraîcheur", "moins de 24 h", "Collecte chaque matin ; le 21/12, GitHub l'a lancée avec 7 h 30 de retard",
         "<font color='#007E26'><b>Atteint</b></font>"],
        ["Temps de traitement", "moins de 2 s", "0,33 ms pour le thème ; en ligne, /textes en 0,5 s et /sante en 0,2 s",
         "<font color='#007E26'><b>Atteint</b></font>"],
        ["Fiabilité de la collecte", "99 % des jours", "2 collectes planifiées : 1 échec pendant la mise en place "
                                                       "(20/12), 1 succès (21/12)", "<b>Trop tôt pour conclure</b>"],
    ], [0.22, 0.15, 0.45, 0.18], gras_premiere_colonne=True)

    # 9. limites
    s += section(9, "Limites et perspectives", "Suite")
    s += [sous_section("Limites")]
    s += puces(["Les thèmes viennent du ministère signataire : les scores mesurent l'accord avec ces étiquettes, "
                "pas avec un jugement humain. Le jeu de 150 textes à annoter reste à remplir.",
                "Un seul thème par texte, alors qu'un décret peut toucher deux domaines.",
                "« Affaires étrangères » est trop rare pour être bien appris (F1 0,44).",
                "L'hébergement gratuit efface abonnements et corrections à chaque redémarrage, et GitHub peut "
                "retarder la collecte planifiée de plusieurs heures.",
                "Un PDF scanné (une image) ne peut pas être lu : il faudrait une reconnaissance de caractères.",
                "L'article 1er n'est repéré que dans environ 80 % des textes de la République ; sinon, le résumé "
                "prend le début du texte."])
    s += [sous_section("Perspectives")]
    s += puces(["Annoter les 150 textes et remplir la grille de notation des résumés, pour une évaluation humaine.",
                "Autoriser plusieurs thèmes par texte (classification multi-étiquettes).",
                "Garder abonnements et corrections dans une base persistante, pour profiter pleinement de la boucle "
                "de réentraînement en ligne.",
                "Ajouter le résumé quotidien par courriel, puis WhatsApp, très utilisé à Djibouti.",
                "Déclencher une alerte automatique quand la confiance baisse (règle d'alerte Grafana)."])

    # 10. conclusion
    s += section(10, "Conclusion", "Conclusion")
    s += [p("Veille JO montre qu'un service utile peut être construit et déployé avec des modèles simples, à "
            "condition de soigner tout ce qui les entoure. Les données publiques du Journal officiel ont été "
            "nettoyées et étiquetées par supervision faible ; une règle suffit pour le type, un SVM calibré atteint "
            "un F1 macro de 0,838 pour le thème, et des règles vérifiables produisent des résumés fidèles. Surtout, "
            "le système vit seul : il collecte chaque matin, publie dans une chaîne Telegram, se teste à chaque "
            "modification, surveille sa propre dérive et ne remplace un modèle que par un meilleur."),
          p("Ce projet nous a appris que l'essentiel du travail de déploiement se joue autour du modèle : "
            "contraintes de mémoire, données qui disparaissent au redémarrage, alertes à ne jamais envoyer deux "
            "fois, mesures qui révèlent des défauts invisibles à l'œil.")]

    # annexe
    s += [PageBreak()]
    s += section("A", "Liens et démonstration", "Annexe")
    s += tableau([
        ["Ressource", "Adresse"],
        ["Site en ligne", "https://veille-jo.onrender.com"],
        ["Analyse d'un exemple", "https://veille-jo.onrender.com/tester?exemple=1"],
        ["Documentation de l'API", "https://veille-jo.onrender.com/api/docs"],
        ["Chaîne Telegram", "https://t.me/veille_jo_dj"],
        ["Code source", "https://github.com/abdourazakaden/veille-jo"],
        ["Base publique", "https://huggingface.co/datasets/Abdourazak56/veille-jo-donnees"],
    ], [0.3, 0.7], gras_premiere_colonne=True)
    s += [sous_section("Démonstration proposée (10 minutes)")]
    s += puces(["Le site en ligne : fil d'actualité, recherche, filtres (réveiller le site 5 minutes avant).",
                "Dépôt du PDF d'un texte du Journal officiel : type, thème, explication et résumé.",
                "La chaîne Telegram : une alerte de bout en bout (python -m scripts.demo_bout_en_bout).",
                "Grafana en local : docker compose up -d api interface prometheus grafana.",
                "GitHub Actions : un commit testé, puis déployé automatiquement."], numeros=True)
    return s


if __name__ == "__main__":
    doc = Document(SORTIE)
    doc.multiBuild(contenu())
    print("Rapport :", SORTIE)
