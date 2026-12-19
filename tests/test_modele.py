"""Test de non-régression du modèle : un modèle moins bon que sa fiche est refusé par l'intégration continue."""
import time
from pathlib import Path

import pandas as pd
import pytest
from sklearn.metrics import accuracy_score, f1_score

from veille_jo import config, modele
from veille_jo.traitement import INCERTAIN, THEMES, preparer

ECHANTILLON = Path(__file__).parent / "donnees" / "echantillon_test.csv"
TOLERANCE = 0.05     # l'échantillon (500 textes) est plus petit que le jeu de test complet (2 456 textes)


@pytest.fixture(scope="module")
def ech():
    return pd.read_csv(ECHANTILLON).fillna({"contenu_texte": ""})


def test_le_modele_se_charge():
    m, fiche = modele.charger()
    assert set(m.classes_) == set(THEMES)
    assert 0 < fiche["seuil_confiance"] < 1
    assert fiche["version"] == config.VERSION_MODELE


def test_non_regression_f1_macro(ech):
    """Même mesure que la fiche du modèle : thème le plus probable, sans seuil."""
    m, fiche = modele.charger()
    predit = m.predict([preparer(t, x) for t, x in zip(ech.titre, ech.contenu_texte)])
    f1 = f1_score(ech.theme, predit, labels=THEMES, average="macro", zero_division=0)
    assert f1 >= fiche["metriques_test"]["f1_macro"] - TOLERANCE, f"F1 macro {f1:.3f} trop bas"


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
    m, _ = modele.charger()
    exporter(m, tmp_path / "leger.npz")
    leger = ModeleLeger(tmp_path / "leger.npz")
    X = [preparer(t, x) for t, x in zip(ech.titre, ech.contenu_texte)] + ["", "Éducation nationale"]
    assert list(leger.classes_) == list(m.classes_)
    assert np.abs(leger.predict_proba(X) - m.predict_proba(X)).max() < 1e-6
