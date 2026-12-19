"""Chargement du modèle de thème et prédiction (avec seuil de confiance)."""
import json
import os
from functools import lru_cache

import joblib

from . import config
from .traitement import INCERTAIN, preparer

VERSION_PAR_DEFAUT = "theme_v1"


@lru_cache(maxsize=4)
def charger(version=None):
    version = version or config.VERSION_MODELE
    chemin = config.DOSSIER_MODELES / f"{version}.joblib"
    fiche = json.loads((config.DOSSIER_MODELES / f"{version}.json").read_text(encoding="utf-8"))
    leger = config.DOSSIER_MODELES / f"{version}_leger.npz"
    if os.getenv("VEILLE_JO_MODELE_LEGER") == "1" and leger.exists():
        from .modele_leger import ModeleLeger          # version en ligne : numpy seul (voir modele_leger.py)
        return ModeleLeger(leger), fiche
    return joblib.load(chemin), fiche


def predire_theme(titres, textes, version=None):
    """Renvoie une liste de (theme, confiance). Sous le seuil : « Incertain »."""
    modele, fiche = charger(version)
    seuil = fiche["seuil_confiance"]
    probas = modele.predict_proba([preparer(t, x) for t, x in zip(titres, textes)])
    resultats = []
    for p in probas:
        k = p.argmax()
        theme = modele.classes_[k] if p[k] >= seuil else INCERTAIN
        resultats.append((theme, float(p[k])))
    return resultats
