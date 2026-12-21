"""Résumé extractif avec CamemBERT (notebook 04).

CamemBERT est un modèle qui lit le français : il ne rédige pas. Ici, une version de CamemBERT entraînée à comparer
des phrases (sentence-camembert) transforme chaque phrase du texte en vecteur. On garde les phrases :
  - les plus proches de l'objet du texte (le titre « portant… ») : elles parlent du sujet ;
  - les plus proches des autres phrases du texte : elles le représentent le mieux.
Chaque mot du résumé vient du texte officiel : le modèle ne peut inventer ni date, ni montant, ni nom.

Le modèle pèse environ 440 Mo : il tourne dans le service « resumeur » de la version Docker locale,
pas sur l'hébergement gratuit en ligne (512 Mo de mémoire en tout).
"""
import os
import re
from functools import lru_cache

import numpy as np

from .traitement import _ANCIEN_NOUVEAU, nettoyer_titre, resumer

MODELE = os.getenv("VEILLE_JO_MODELE_RESUME", "dangvantuan/sentence-camembert-base")
LONGUEUR_MIN = 40                 # en dessous : intitulé (« Article 2 : Objectifs ») ou fragment
REDONDANCE = 0.92                 # deux phrases plus proches que cela disent la même chose
MAX_PHRASES = 40                  # le sujet est posé au début ; une loi peut compter 300 phrases (16 s de calcul)

_SIGNATURE = re.compile(r"\bfait\s+[àa]\s+djibouti\b", re.I)
_DEBUT_ARTICLE = re.compile(r"^\s*(?:article|art\.?)\s*(?:\d+|l\s*er\b|[IVX]+(?=\s*[:.\-—–])|premier|unique)\s*(?:er)?\s*[:.\-—–]*\s*", re.I)
_FORMULE = re.compile(
    r"\b(?:sera|seront)\s+(?:publi|enregistr|communiqu|ex[ée]cut|ins[ée]r)"
    r"|charg[ée]s?,?\s+(?:chacun\s+en\s+ce\s+qui\s+le\s+concerne,?\s+)?de\s+l.ex[ée]cution"
    r"|dispositions\s+ant[ée]rieures\s+contraires", re.I)


def phrases(texte):
    """Phrases utiles du texte (les MAX_PHRASES premières) : sans l'ancienne version des textes modificatifs
    (« AU LIEU DE… LIRE »), sans la signature, sans les formules d'exécution (« sera publié au Journal officiel… »)
    ni les intitulés d'article. Une ligne qui annonce une liste (« La présente loi a pour objet : ») reste attachée
    au premier élément de la liste, sinon celui-ci perdrait son sens."""
    texte = _ANCIEN_NOUVEAU.sub(" ", texte if isinstance(texte, str) else "")
    texte = _SIGNATURE.split(texte)[0]
    lignes = []
    for ligne in (l.strip() for l in texte.split("\n")):
        if lignes and lignes[-1].endswith(":"):
            lignes[-1] += " " + ligne
        elif ligne:
            lignes.append(ligne)
    utiles = []
    for m in (m for l in lignes for m in re.split(r"(?<=[.;!?])\s+(?=[A-ZÀ-ÖØ-Þ«“\"–-])", l)):
        m = re.sub(r"\s+", " ", _DEBUT_ARTICLE.sub("", m)).strip(" –-")
        if len(m) >= LONGUEUR_MIN and not _FORMULE.search(m):
            utiles.append(m)
    return utiles[:MAX_PHRASES]


@lru_cache(maxsize=1)
def _modele():
    from sentence_transformers import SentenceTransformer     # importé seulement si on s'en sert (torch est lourd)
    return SentenceTransformer(MODELE, device="cpu")


def encoder_camembert(textes):
    return _modele().encode(textes, normalize_embeddings=True, batch_size=32, show_progress_bar=False)


def couper(s, max_car):
    return s if len(s) <= max_car else s[:max_car][:s[:max_car].rfind(" ")] + " …"


def resumer_camembert(titre, texte, max_car=350, encoder=None):
    """Résumé extractif d'au plus `max_car` caractères. `encoder` : liste de phrases -> vecteurs normés
    (par défaut sentence-camembert ; les tests en donnent un plus simple)."""
    candidates = phrases(texte)
    if len(candidates) <= 1:                     # rien à choisir : même résultat que la règle actuelle
        return resumer(titre, texte, max_car)["essentiel"]
    encoder = encoder or encoder_camembert
    v = np.asarray(encoder([nettoyer_titre(titre)] + candidates), dtype=float)
    objet, vp = v[0], v[1:]
    proche_objet = vp @ objet                                        # parle-t-elle du sujet ?
    sim = vp @ vp.T
    representative = (sim.sum(axis=1) - 1) / (len(candidates) - 1)   # ressemble-t-elle au reste du texte ?
    score = (proche_objet + representative) / 2

    choisies, longueur = [], 0
    for i in np.argsort(-score):
        if any(sim[i, j] > REDONDANCE for j in choisies):
            continue
        if not choisies and len(candidates[i]) > max_car:            # la meilleure phrase est trop longue
            return couper(candidates[i], max_car)
        if longueur + len(candidates[i]) + 1 <= max_car:
            choisies.append(i)
            longueur += len(candidates[i]) + 1
    return " ".join(candidates[i] for i in sorted(choisies))        # dans l'ordre du texte
