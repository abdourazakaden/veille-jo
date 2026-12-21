"""Lecture d'un fichier déposé sur le site (PDF, Word ou texte) : extraction du texte, puis découpage en textes
juridiques (un numéro du Journal officiel en contient souvent plusieurs), chacun avec son titre et son corps.

Le corps commence à l'article 1er, comme les textes de journalofficiel.dj sur lesquels le modèle a été entraîné :
le préambule (« LE PRÉSIDENT DE LA RÉPUBLIQUE… VU la Constitution… DÉCRÈTE ») est retiré.
Un PDF scanné (image) ne contient pas de texte : il faudrait une reconnaissance de caractères (OCR), non prise en charge.
"""
import html
import io
import re
import zipfile

TAILLE_MAX = 10 * 1024 * 1024          # 10 Mo, la même limite que nginx et Streamlit
PAGES_MAX = 80
CARACTERES_MAX = 300_000


class FichierIllisible(ValueError):
    """Le fichier ne contient pas de texte exploitable : le message est affiché tel quel sur le site."""


# ------------------------------------------------------------------ extraction du texte brut
def _texte_pdf(donnees):
    from pypdf import PdfReader                        # importé ici : seul le site en a besoin
    try:
        lecteur = PdfReader(io.BytesIO(donnees))
        if lecteur.is_encrypted:
            lecteur.decrypt("")
        pages = [p.extract_text() or "" for p in lecteur.pages[:PAGES_MAX]]
    except Exception as e:
        raise FichierIllisible(f"Ce PDF est illisible ou abîmé ({type(e).__name__}).") from e
    texte = "\n".join(pages)
    if len(texte.strip()) < 30:
        raise FichierIllisible("Ce PDF ne contient pas de texte (c'est sans doute un scan, c'est-à-dire une image). "
                               "Copiez le texte à la main dans l'onglet « Coller un texte ».")
    return texte


def _texte_docx(donnees):
    """Word sans dépendance : le texte est dans word/document.xml, un paragraphe par balise <w:p>."""
    try:
        with zipfile.ZipFile(io.BytesIO(donnees)) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > 20 * TAILLE_MAX:           # archive piégée qui gonfle à la décompression
                raise FichierIllisible("Document Word trop volumineux.")
            xml = z.read(info).decode("utf-8", errors="replace")
    except (zipfile.BadZipFile, KeyError) as e:
        raise FichierIllisible("Ce fichier n'est pas un document Word (.docx) valide.") from e
    paragraphes = []
    for p in re.split(r"</w:p>", xml):
        p = re.sub(r"<w:(?:tab|br)\b[^>]*/>", " ", p)
        paragraphes.append(html.unescape("".join(re.findall(r"<w:t(?:\s[^>]*)?>([^<]*)</w:t>", p))))
    return "\n".join(paragraphes)


def _texte_brut(donnees):
    for codage in ("utf-8-sig", "cp1252"):
        try:
            return donnees.decode(codage)
        except UnicodeDecodeError:
            continue
    return donnees.decode("latin-1")


def extraire_texte(nom, donnees):
    if len(donnees) > TAILLE_MAX:
        raise FichierIllisible("Fichier trop volumineux (10 Mo au maximum).")
    ext = nom.lower().rsplit(".", 1)[-1] if "." in nom else ""
    if ext == "pdf" or donnees[:5] == b"%PDF-":
        texte = _texte_pdf(donnees)
    elif ext == "docx":
        texte = _texte_docx(donnees)
    elif ext in ("txt", "md", ""):
        texte = _texte_brut(donnees)
    else:
        raise FichierIllisible("Format non pris en charge : déposez un PDF, un Word (.docx) ou un fichier texte (.txt).")
    texte = texte.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    texte = re.sub(r"(\w)-\n(\w)", r"\1\2", texte)       # mots coupés en fin de ligne dans les PDF
    texte = re.sub(r"[ \t]+", " ", texte)
    texte = _PIED_DE_PAGE_SITE.sub("", texte)
    return texte[:CARACTERES_MAX].strip()


# ------------------------------------------------------------------ découpage en textes juridiques
# Début d'un texte : une ligne « Décret n° 2026-216/PRE portant… », « Arrêté n°… », « Loi n°… »
_TITRE = re.compile(
    r"^[ \t]*((?:Loi(?: organique| de finances)?|D[ée]cret|Arr[êe]t[ée]|D[ée]cision|Ordonnance|Circulaire"
    r"|D[ée]lib[ée]ration|Instruction|Note de service)\b[^\n]{0,40}?n[°ºo]\s*[^\n]*)",
    flags=re.I | re.M)
# Lignes qui ferment le titre : préambule, article, ligne vide
_FIN_TITRE = re.compile(
    r"^\s*(?:$|LE\s+PR[ÉE]SIDENT|LE\s+PREMIER|LE\s+MINISTRE|LA\s+MINISTRE|L['’]ASSEMBL[ÉE]E|VU\b|Vu\b|SUR\s+(?:LA\s+)?PROPOSITION"
    r"|Article\b|ARTICLE\b|Art\.|D[ÉE]CR[ÈE]TE|ARR[ÊE]TE|D[ÉE]CIDE|ORDONNE|PROMULGUE"
    r"|Mesure\s*:|Date de [Pp]ublication|[ÉE]dition n)", flags=re.M)      # dernières : page imprimée du site
# Bas de page de journalofficiel.dj quand on imprime un texte depuis le navigateur
_PIED_DE_PAGE_SITE = re.compile(r"\n\s*Informations l[ée]gales\s*\n.*\Z", flags=re.S)
# Ligne précédente coupée au milieu d'une phrase (« VU le », « modifiant le décret », virgule…) :
# le « Décret n°… » qui suit est une référence citée, pas le début d'un nouveau texte
_MILIEU_DE_PHRASE = re.compile(r"(?:\b(?:le|la|les|du|des|de|au|aux|et|ou|vu|par|sur|dont|l|d)['’]?|[,(])\s*$", flags=re.I)
_ARTICLE_1 = re.compile(r"^\s*(?:article|art\.?)\s*(?:1(?:er)?(?!\d)|l\s*er\b|I(?=\s*[:.\-—–])|premier|unique)",
                        flags=re.I | re.M)


def _separer(bloc, titre_trouve):
    """Un bloc de texte → (titre, corps). Le corps commence à l'article 1er s'il existe."""
    lignes = bloc.strip().split("\n")
    if titre_trouve:
        titre = [lignes[0].strip()]
        for ligne in lignes[1:]:
            if _FIN_TITRE.match(ligne) or titre[-1].endswith(".") or len(" ".join(titre)) > 300:
                break
            titre.append(ligne.strip())
        reste = "\n".join(lignes[len(titre):])
    else:                                               # pas de titre reconnu : la première ligne non vide
        titre = [next((l.strip() for l in lignes if l.strip()), "")]
        reste = "\n".join(lignes[1:])
    m = _ARTICLE_1.search(reste)
    corps = reste[m.start():] if m else reste
    return re.sub(r"\s+", " ", " ".join(titre)).strip()[:400], corps.strip()


def decouper_textes(texte):
    """Liste de {"titre", "texte"} : un élément par texte juridique trouvé dans le fichier."""
    debuts = [m.start() for m in _TITRE.finditer(texte)
              if not _MILIEU_DE_PHRASE.search(texte[:m.start()].rstrip(" \t\n")[-40:])]
    if not debuts:
        titre, corps = _separer(texte, titre_trouve=False)
        return [{"titre": titre, "texte": corps}] if corps or titre else []
    blocs = [texte[a:b] for a, b in zip(debuts, debuts[1:] + [len(texte)])]
    textes = []
    for bloc in blocs:
        titre, corps = _separer(bloc, titre_trouve=True)
        if len(corps) >= 40:                            # un titre cité dans un sommaire n'a pas de corps
            textes.append({"titre": titre, "texte": corps})
    return textes or [dict(zip(("titre", "texte"), _separer(texte, titre_trouve=False)))]


def lire_fichier(nom, donnees):
    return decouper_textes(extraire_texte(nom, donnees))
