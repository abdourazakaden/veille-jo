"""Chargement du modèle de thème et prédiction (avec seuil de confiance)."""
import json
import os
from functools import lru_cache

import joblib
import numpy as np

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


def entrees(titres, textes, fiche):
    """Textes préparés comme lors de l'entraînement de CE modèle (version de préparation notée dans sa fiche ;
    absente = 1, celle de theme_v1). Un retour arrière vers une ancienne version reste donc cohérent."""
    version = fiche.get("preparation", 1)
    return [preparer(t, x, version=version) for t, x in zip(titres, textes)]


def predire_theme(titres, textes, version=None):
    """Renvoie une liste de (theme, confiance). Sous le seuil : « Incertain »."""
    modele, fiche = charger(version)
    seuil = fiche["seuil_confiance"]
    probas = modele.predict_proba(entrees(titres, textes, fiche))
    resultats = []
    for p in probas:
        k = p.argmax()
        theme = modele.classes_[k] if p[k] >= seuil else INCERTAIN
        resultats.append((theme, float(p[k])))
    return resultats


def expliquer(titre, texte, n_themes=3, n_mots=8, version=None):
    """Ce qui a guidé la décision, pour la démonstration : les thèmes les plus probables, et les termes du texte
    qui ont le plus poussé vers le premier (poids TF-IDF du terme × coefficient du SVM pour ce thème,
    moyenne des 3 SVM calibrés). Les termes sont écrits comme le modèle les voit : minuscules, sans accents."""
    modele, fiche = charger(version)
    x = entrees([titre], [texte], fiche)[0]
    p = modele.predict_proba([x])[0]
    ordre = np.argsort(-p)
    k = ordre[0]
    if hasattr(modele, "poids_tfidf"):                         # version allégée (en ligne)
        idx, w = modele.poids_tfidf(x)
        coef = modele.coef[idx, :, k].astype(np.float64).mean(axis=1)
    else:                                                      # pipeline scikit-learn
        vec, clf = modele.steps[0][1], modele.steps[-1][1]
        ligne = vec.transform([x])
        idx, w = ligne.indices, ligne.data
        coef = np.mean([cc.estimator.coef_[k] for cc in clf.calibrated_classifiers_], axis=0)[idx]
    contrib = w * coef
    meilleurs = [j for j in np.argsort(-contrib, kind="stable")[:n_mots] if contrib[j] > 0]
    voulus = {int(idx[j]) for j in meilleurs}
    if hasattr(modele, "poids_tfidf"):
        noms = {i: t for t, i in modele.vocabulaire.items() if i in voulus}
    else:
        noms = {i: t for t, i in vec.vocabulary_.items() if i in voulus}
    termes = [noms[int(idx[j])] for j in meilleurs]
    return {"probabilites": [{"theme": str(modele.classes_[j]), "proba": round(float(p[j]), 3)}
                             for j in ordre[:n_themes]],
            "mots_cles": [{"terme": t, "poids": round(float(contrib[j]), 4)} for t, j in zip(termes, meilleurs)]}
