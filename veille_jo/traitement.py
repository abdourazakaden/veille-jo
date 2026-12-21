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


# --------------------------------------------------------------- numéro d'un texte
# « n° 2026-240/PR/MI », « N°2025/071 », « nº 12 », « no 45 » : « n » en début de mot, suivi de « ° » / « º »,
# ou de « o » SEULEMENT si un chiffre vient ensuite. Sans ces deux conditions, l'ancienne règle n[°ºo]
# trouvait aussi le « no » au milieu des mots : écoNOmie, NOmination, reNOuvellement, NOvembre…
# Entre « n° » et le numéro, on accepte aussi les guillemets et caractères invisibles laissés par la saisie
# (« n° ‘70-824/SG/FP », « n° \ufeff3-15-1900 »).
_PARASITES = "\\s\ufeff\u200b‘’'\"«"
_PREFIXE = rf"n(?:[°º]|o\.?(?=\s*\d))[{_PARASITES}]*(?:n[°º][{_PARASITES}]*)?"   # « n° «n°598 » : doublé
NUMERO = rf"\b{_PREFIXE}[\w\-./]+"


# --------------------------------------------------------------- entrée du modèle de thème (notebook 03)
PREPARATION = 2   # version de la préparation, enregistrée dans la fiche de chaque modèle


def preparer(titre, texte, n=3000, version=PREPARATION):
    """Titre + début du texte, SANS le numéro du texte (son sigle donnerait le ministère).

    version 1 : règle de theme_v1, gardée telle quelle pour pouvoir revenir à ce modèle (elle coupait des mots).
    version 2 : règle corrigée (NUMERO), utilisée à partir de theme_v2.
    """
    t = f"{titre} {texte[:n] if isinstance(texte, str) else ''}"
    if version == 1:
        t = re.sub(r"n[°ºo]\s*[\w\-./]+", " ", t)
    else:
        t = re.sub(NUMERO, " ", t, flags=re.I)
    t = re.sub(r"/[A-Z]{1,12}(?:/[A-Z0-9]{1,12})*", " ", t)
    return re.sub(r"\s+", " ", t)


# --------------------------------------------------------------- résumé extractif (notebook 03)
# « Article 1 » ne doit pas être suivi d'un chiffre : sinon « Article 10 » ou « l'article 152 » passaient pour l'article 1er.
# « Article ler » : erreur de numérisation des anciens textes (la lettre l au lieu du chiffre 1), 353 textes.
# « Article I : » : numérotation en chiffres romains (98 textes) ; l'article suivant (« Article II : ») arrête l'extraction.
_UN = r"(?:1(?:er)?(?!\d)|l\s*er\b|I(?=\s*[:.\-—–]))"
_ARTICLE_1 = re.compile(
    rf"(?:article\s*(?:{_UN}|premier|unique)|art\.?\s*{_UN})\s*[:.\-—–]*\s*(.+?)"
    r"(?=\n\s*(?:article|art\.?)\s*(?:\d|[IVX]+\s*[:.\-—–])|\Z)",
    flags=re.I | re.S)


# Textes modificatifs : « … modifié comme suit : AU LIEU DE : <ancienne version> LIRE : <nouvelle version> ».
# On retire l'ancienne version : le résumé montre ce qui change, et l'article cité (« Article 3 : … ») ne coupe
# plus l'article 1er trop tôt.
_ANCIEN_NOUVEAU = re.compile(r"\s*au lieu de\s*:.{0,1500}?\blire\s*:\s*", flags=re.I | re.S)

# Intertitre en tête de l'article 1er : « Article 1er : Objet\nLe présent décret… », « Dispositions générales »,
# « Définitions »… (2 % des textes depuis 1977). Ce n'est pas le contenu de l'article : on le retire du résumé.
# Une liste de mots plutôt que « toute ligne courte » : dans les anciens textes numérisés, une ligne courte est souvent
# une phrase coupée. Après l'intertitre, le texte ne doit pas reprendre par une minuscule.
_MOTS_INTERTITRE = (r"objet|objectifs?|but|dispositions?\s+g[ée]n[ée]rales?|d[ée]finitions?|champ\s+d['’]application|"
                    r"cr[ée]ation|d[ée]nomination|si[èe]ge|missions?|attributions?|composition|organisation")
# Sur la même ligne que la phrase (« Dispositions générales Les propositions… ») : seulement l'intertitre nu.
_MOTS_SEULS = (r"objet|dispositions?\s+g[ée]n[ée]rales?|d[ée]finitions?|champ\s+d['’]application|cr[ée]ation|"
               r"d[ée]nomination|missions?|attributions?")
_DEBUT_INTERTITRE = r"^\s*(?:[—–-]\s*)?(?:de\s+l['’]\s*|du\s+|des\s+|de\s+la\s+)?"
_MINUSCULES = "a-zàâäéèêëîïôöùûüç"
_INTERTITRE = re.compile(
    rf"{_DEBUT_INTERTITRE}(?:{_MOTS_INTERTITRE})\b(?:[ \t]+[^\s.:;]+){{0,8}}"         # « Création du Comité de pilotage »
    rf"[ \t]*(?:\n|[.:][ \t]*\n?|[ \t][—–-][ \t]*)\s*(?=(?-i:[^\s{_MINUSCULES}]))"    # puis \n, « . », « : » ou « - »
    rf"|{_DEBUT_INTERTITRE}(?:{_MOTS_SEULS})(?:\s+et\s+(?:{_MOTS_SEULS}))?[ \t]+"
    rf"(?=(?-i:[A-ZÀÂÉÈÊÎÔÛÇ][{_MINUSCULES}]))",
    flags=re.I)
# Intertitre repris au début de la phrase qui suit : « Premier Ministre :\nLe Premier Ministre assure… ».
_LIGNE_COURTE = re.compile(r"^\s*([^\n.:;]{3,60}?)[ \t]*[:.]?[ \t]*\n")


def retirer_intertitre(corps):
    m = _INTERTITRE.match(corps)
    if m and corps[m.end():].strip():
        return corps[m.end():]
    m = _LIGNE_COURTE.match(corps)
    if m and len(m.group(1).split()) <= 6 and \
            sans_accents(m.group(1).strip()) in sans_accents(corps[m.end():m.end() + 80]):
        return corps[m.end():]
    return corps


def nettoyer_titre(titre):
    t = re.sub(r"\s+", " ", titre or "").strip()
    t = re.sub(r"^(\w+(?: de promulgation)?)\s+" + NUMERO + r"\s*", r"\1 ", t, flags=re.I)
    return re.sub(r"^(Lois?(?: organique| de finances)?)\s+L\s+", r"\1 ", t, flags=re.I)   # « n° 242/AN/26/9ème L »


def resumer(titre, texte, max_car=350):
    texte = _ANCIEN_NOUVEAU.sub(" ", texte if isinstance(texte, str) else "")
    m = _ARTICLE_1.search(texte)
    corps = retirer_intertitre(retirer_intertitre(m.group(1) if m else texte))    # « ARRETE\nDéfinitions :\n… »
    corps = re.sub(r"\s+", " ", corps).strip()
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
    m = re.search(NUMERO, titre or "", flags=re.I)
    fin_numero = 0
    if m:
        infos["numero"] = re.sub(rf"^{_PREFIXE}", "", m.group(0), flags=re.I).strip(".")
        m_cible = re.search(NUMERO, cible)
        fin_numero = m_cible.end() if m_cible else 0                # le texte ne se modifie pas lui-même
    m = re.search(r"fait\s+[àa]\s+djibouti,?\s+le\s+(\d{1,2})(?:er)?\s+([a-zéû]+)\s+(\d{4})", sans_accents(texte))
    if m and m.group(2) in MOIS:
        infos["date_signature"] = f"{m.group(3)}-{MOIS[m.group(2)]:02d}-{int(m.group(1)):02d}"
    if re.search(r"modifi|abroge|complet", cible):
        infos["modifie"] = re.findall(
            r"(?:loi|decret|arrete|deliberation|ordonnance)\s+" + NUMERO, cible[fin_numero:])[:3]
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
