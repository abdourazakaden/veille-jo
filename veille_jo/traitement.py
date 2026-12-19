"""Traitement des textes : nettoyage, type, résumé, informations clés.

Code repris des notebooks 01 à 03 (mêmes règles, mêmes résultats).
"""
import html
import re
import unicodedata

THEMES = [
    "Affaires étrangères",
    "Commerce, industrie et investissement",
    "Communication, culture, jeunesse et sports",
    "Finances, budget et économie",
    "Fonction publique et administration",
    "Habitat, urbanisme et logement",
    "Intérieur, défense et sécurité",
    "Justice et affaires religieuses",
    "Port, transports et infrastructures",
    "Santé et affaires sociales",
    "Travail, emploi et protection sociale",
    "Éducation et enseignement supérieur",
    "Énergie, eau, agriculture et environnement",
]
INCERTAIN = "Incertain"


def sans_accents(s):
    s = unicodedata.normalize("NFKD", s if isinstance(s, str) else "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


# --------------------------------------------------------------- HTML -> texte (notebook 01)
def html_vers_texte(contenu):
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", contenu or "")
    t = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h\d>", "\n", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t).replace("\xa0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\s*\n\s*", "\n", t)
    return t.strip()


# --------------------------------------------------------------- type de texte (notebook 03)
REGLES_TYPE = [
    (r"^arrete de promulgation", "Arrêté de Promulgation"), (r"^loi de finances", "Loi de finances"),
    (r"^loi organique", "Loi Organique"), (r"^decisions?\b", "Décision"), (r"^arretes?\b", "Arrêté"),
    (r"^decrets?\b", "Décret"), (r"^lois?\b", "Loi"), (r"^deliberations?\b", "DELIBERATION"),
    (r"^circulaires?\b", "Circulaire"), (r"^rectificatifs?\b", "Rectificatif"), (r"^ordonnances?\b", "Ordonnance"),
    (r"^rapports?\b", "Rapport"), (r"^additifs?\b", "Additif"), (r"^instructions?\b", "Instruction"),
    (r"^avis\b", "Avis"), (r"^erratum\b", "Erratum"), (r"^resolutions?\b", "Résolution"),
    (r"^amendements?\b", "Amendement"),
]


def predire_type(titre):
    t = sans_accents(titre).strip()
    for motif, typ in REGLES_TYPE:
        if re.match(motif, t):
            return typ
    return "Autre"


# --------------------------------------------------------------- textes nominatifs (notebook 02)
NOMINATIF = (r"nomination|nomme|demission|affectation|conge|mutation|recrutement|retraite|titularisation"
             r"|avancement|integration|radiation|detachement|licenciement|naturalisation")


def est_nominatif(titre):
    return bool(re.search(NOMINATIF, sans_accents(titre)))


# --------------------------------------------------------------- entrée du modèle de thème (notebook 03)
def preparer(titre, texte, n=3000):
    """Titre + début du texte, SANS le numéro du texte (son sigle donnerait le ministère)."""
    t = f"{titre} {texte[:n] if isinstance(texte, str) else ''}"
    t = re.sub(r"n[°ºo]\s*[\w\-./]+", " ", t)
    t = re.sub(r"/[A-Z]{1,12}(?:/[A-Z0-9]{1,12})*", " ", t)
    return re.sub(r"\s+", " ", t)


# --------------------------------------------------------------- résumé extractif (notebook 03)
_ARTICLE_1 = re.compile(
    r"(?:article\s*(?:1(?:er)?|premier|unique)|art\.?\s*1(?:er)?)\s*[:.\-—–]*\s*(.+?)(?=\n\s*(?:article|art\.?)\s*\d|\Z)",
    flags=re.I | re.S)


def nettoyer_titre(titre):
    t = re.sub(r"\s+", " ", titre or "").strip()
    t = re.sub(r"^(\w+(?: de promulgation)?)\s+n[°ºo]\s*[\w\-./]+\s*", r"\1 ", t, flags=re.I)
    return re.sub(r"^(Lois?(?: organique| de finances)?)\s+L\s+", r"\1 ", t, flags=re.I)   # « n° 242/AN/26/9ème L »


def resumer(titre, texte, max_car=350):
    texte = texte if isinstance(texte, str) else ""
    m = _ARTICLE_1.search(texte)
    corps = re.sub(r"\s+", " ", m.group(1) if m else texte).strip()
    if len(corps) > max_car:
        coupe = corps[:max_car]
        corps = coupe[:coupe.rfind(" ")] + " …"
    return {"titre": nettoyer_titre(titre), "essentiel": corps}


# --------------------------------------------------------------- informations clés (notebook 03)
MOIS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "aout": 8,
        "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12}


def extraire_infos(titre, texte):
    texte = texte if isinstance(texte, str) else ""
    infos = {"numero": None, "date_signature": None, "modifie": []}
    cible = sans_accents(titre)
    m = re.search(r"n[°ºo]\s*([\w\-./]+)", titre or "")
    fin_numero = 0
    if m:
        infos["numero"] = m.group(1).strip(".")
        fin_numero = re.search(r"n[°ºo]\s*[\w\-./]+", cible).end()   # le texte ne se modifie pas lui-même
    m = re.search(r"fait\s+[àa]\s+djibouti,?\s+le\s+(\d{1,2})(?:er)?\s+([a-zéû]+)\s+(\d{4})", sans_accents(texte))
    if m and m.group(2) in MOIS:
        infos["date_signature"] = f"{m.group(3)}-{MOIS[m.group(2)]:02d}-{int(m.group(1)):02d}"
    if re.search(r"modifi|abroge|complet", cible):
        infos["modifie"] = re.findall(
            r"(?:loi|decret|arrete|deliberation|ordonnance)\s+n[°ºo]\s*[\w\-./]+", cible[fin_numero:])[:3]
    return infos


def corriger_annee(date_pub, titre):
    """Année de publication ; corrige les siècles mal saisis (notebook 02)."""
    try:
        annee = int(str(date_pub)[:4])
    except ValueError:
        annee = 0
    if 1880 <= annee <= 2100:
        return annee
    m = re.search(r"\b(18[89]\d|19\d\d|20[0-2]\d)\b", titre or "")
    if m:
        return int(m.group(1))
    m = re.search(r"n[°o]\s*(\d{2})-\d", titre or "")
    if m:
        a = int(m.group(1))
        return 2000 + a if a <= 26 else 1900 + a
    return None
