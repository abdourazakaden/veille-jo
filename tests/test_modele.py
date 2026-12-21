"""Test de non-régression du modèle : un modèle moins bon que sa fiche est refusé par l'intégration continue."""
import time
from pathlib import Path

import pandas as pd
import pytest
from sklearn.metrics import accuracy_score, f1_score

from veille_jo import config, modele
from veille_jo.traitement import INCERTAIN, THEMES

ECHANTILLON = Path(__file__).parent / "donnees" / "echantillon_test.csv"
TOLERANCE = 0.01     # le modèle est déterministe : on tolère seulement de petits écarts de versions de bibliothèques
PLANCHER = 0.75      # F1 macro minimal sur l'échantillon, quelle que soit la version


@pytest.fixture(scope="module")
def ech():
    return pd.read_csv(ECHANTILLON).fillna({"contenu_texte": ""})


def test_le_modele_se_charge():
    m, fiche = modele.charger()
    assert set(m.classes_) == set(THEMES)
    assert 0 < fiche["seuil_confiance"] < 1
    assert fiche["version"] == config.VERSION_MODELE


def test_non_regression_f1_macro(ech):
    """Le modèle déployé retrouve le score noté dans sa fiche sur ce même échantillon de 500 textes.

    La comparaison « pas moins bon que la version précédente » est faite à la promotion (scripts/reentrainer.py),
    sur les 2 456 textes du jeu de test : sur 500 textes, le F1 macro varie trop (thèmes de 1 à 13 textes).
    """
    m, fiche = modele.charger()
    predit = m.predict(modele.entrees(ech.titre, ech.contenu_texte, fiche))
    f1 = f1_score(ech.theme, predit, labels=THEMES, average="macro", zero_division=0)
    assert f1 >= PLANCHER, f"F1 macro {f1:.3f} sous le plancher"
    assert f1 >= fiche["f1_macro_echantillon_ci"] - TOLERANCE, \
        f"F1 macro {f1:.3f} : le modèle déployé ne retrouve pas le score de sa fiche ({fiche['f1_macro_echantillon_ci']})"


def test_seuil_de_confiance(ech):
    """Avec le seuil : les textes classés sont justes à 85 % au moins, et peu de textes sont « Incertain »."""
    res = modele.predire_theme(ech.titre, ech.contenu_texte)
    predit = pd.Series([t for t, _ in res])
    classes = predit != INCERTAIN
    assert accuracy_score(ech.theme[classes.values], predit[classes]) >= 0.85
    assert (~classes).mean() <= 0.10


def test_rapidite():
    t0 = time.perf_counter()
    modele.predire_theme(["Décret portant organisation du Ministère de la Santé"] * 200, ["Article 1er : hôpitaux"] * 200)
    assert (time.perf_counter() - t0) / 200 < 0.05      # moins de 50 ms par texte sur CPU


def test_modele_leger_identique(ech, tmp_path):
    """La version allégée (numpy seul, utilisée en ligne) donne les mêmes probabilités que scikit-learn."""
    import numpy as np
    from veille_jo.modele_leger import ModeleLeger, exporter
    m, fiche = modele.charger()
    exporter(m, tmp_path / "leger.npz")
    leger = ModeleLeger(tmp_path / "leger.npz")
    X = modele.entrees(ech.titre, ech.contenu_texte, fiche) + ["", "Éducation nationale"]
    assert list(leger.classes_) == list(m.classes_)
    assert np.abs(leger.predict_proba(X) - m.predict_proba(X)).max() < 1e-6


def test_explication_identique_en_ligne(monkeypatch, tmp_path):
    """Les thèmes les plus probables et les mots qui ont compté sont les mêmes avec la version allégée."""
    from veille_jo.modele_leger import ModeleLeger, exporter
    titre = "Arrêté portant organisation des centres de santé communautaires"
    texte = "Article 1er : Les centres de santé assurent les soins primaires et la vaccination des enfants."
    complet = modele.expliquer(titre, texte)
    assert complet["probabilites"][0]["theme"] == "Santé et affaires sociales"
    assert len(complet["probabilites"]) == 3 and {"sante", "vaccination"} <= {m["terme"] for m in complet["mots_cles"]}
    m, fiche = modele.charger()
    exporter(m, tmp_path / "leger.npz")
    monkeypatch.setattr(modele, "charger", lambda version=None: (ModeleLeger(tmp_path / "leger.npz"), fiche))
    assert modele.expliquer(titre, texte) == complet
