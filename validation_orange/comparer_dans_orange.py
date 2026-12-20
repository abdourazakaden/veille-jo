"""Comparaison des modèles de thème dans Orange (protocole de la diapo 13 du cours de M. Mephu).

Mêmes données     : entrainement.csv / test.csv (découpage du notebook 03, exporter_donnees.py)
Même entrée       : titre + début du texte, sans numéro (fonction preparer)
Même validation   : apprentissage sur entrainement.csv, évaluation sur test.csv (jeu de test indépendant)
Même mesure       : accuracy et macro-F1

À lancer avec le Python d'Orange, extension Text Mining installée (Options > Add-ons > Text) :
  "%LOCALAPPDATA%\\Programs\\Orange\\python.exe" validation_orange\\comparer_dans_orange.py
"""
import csv
import sys
import time
from pathlib import Path

import numpy as np
from Orange.classification import (KNNLearner, LinearSVMLearner, LogisticRegressionLearner,
                                   RandomForestLearner, SklTreeLearner)
from Orange.data import ContinuousVariable, DiscreteVariable, Domain, StringVariable, Table
from Orange.evaluation import CA, F1, TestOnTestData
from orangecontrib.text import Corpus
from orangecontrib.text.preprocess import (FrequencyFilter, LowercaseTransformer, NGrams, RegexpTokenizer,
                                           StripAccentsTransformer)
from orangecontrib.text.vectorization import BowVectorizer

DOSSIER = Path(__file__).parent
csv.field_size_limit(sys.maxsize if sys.maxsize < 2**31 else 2**31 - 1)


def lire(nom, themes=None):
    with open(DOSSIER / nom, encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    themes = themes or sorted({l["theme"] for l in lignes})
    domaine = Domain([], DiscreteVariable("theme", values=themes), metas=[StringVariable("texte")])
    y = np.array([themes.index(l["theme"]) for l in lignes], dtype=float)
    textes = np.array([[l["texte"]] for l in lignes], dtype=object)
    corpus = Corpus.from_numpy(domaine, np.empty((len(lignes), 0)), y, metas=textes,
                               text_features=[domaine.metas[0]], language="fr")
    return corpus, themes


# Prétraitement équivalent au notebook 03 : minuscules, sans accents, mots d'au moins 2 lettres (pas de chiffres),
# termes présents dans au moins 2 documents et au plus 90 %, mots et paires de mots (1-2 grammes)
PRETRAITEMENT = [LowercaseTransformer(), StripAccentsTransformer(), RegexpTokenizer(r"[^\W\d_]{2,}"),
                 FrequencyFilter(min_df=2, max_df=0.9), NGrams((1, 2))]
# TF-IDF : fréquence sous-linéaire, IDF, normalisation L2 (comme TfidfVectorizer(sublinear_tf=True))
VECTORISEUR = BowVectorizer(wlocal=BowVectorizer.SUBLINEAR, wglobal=BowVectorizer.IDF, norm=BowVectorizer.L2)

# preprocessors=[] : les données sont déjà numériques et complètes ; les prétraitements automatiques d'Orange
# (imputation, continuisation) recréeraient les 250 000 colonnes une par une, sans rien changer.
APPRENANTS = [
    LogisticRegressionLearner(C=10, max_iter=1000, preprocessors=[]),
    LinearSVMLearner(C=1, preprocessors=[]),
    KNNLearner(n_neighbors=5, metric="cosine", preprocessors=[]),
    RandomForestLearner(n_estimators=100, random_state=0, preprocessors=[]),
    SklTreeLearner(max_depth=30, preprocessors=[]),
]


def pretraiter(corpus):
    for etape in PRETRAITEMENT:
        corpus = etape(corpus)
    return corpus


if __name__ == "__main__":
    t0 = time.perf_counter()
    train, themes = lire("entrainement.csv")
    test, _ = lire("test.csv", themes)
    train_bow = VECTORISEUR.transform(pretraiter(train))
    test_bow = test.transform(train_bow.domain)         # même vocabulaire et mêmes IDF que l'entraînement
    # Tableau Orange ordinaire (sans le texte) : sinon Orange recalcule le corpus colonne par colonne
    # pour chacun des 250 000 termes (très lent). Équivaut à un widget « Select Columns » dans l'interface.
    domaine = Domain([ContinuousVariable(a.name) for a in train_bow.domain.attributes], train_bow.domain.class_var)
    train_bow = Table.from_numpy(domaine, train_bow.X, train_bow.Y)
    test_bow = Table.from_numpy(domaine, test_bow.X, test_bow.Y)
    print(f"{len(train)} textes d'entraînement, {len(test)} de test, "
          f"{len(train_bow.domain.attributes)} termes ({time.perf_counter() - t0:.0f} s)")

    resultats = []
    for app in APPRENANTS:
        t = time.perf_counter()
        res = TestOnTestData()(train_bow, test_bow, [app])
        ca, f1 = CA(res)[0], F1(res, average="macro")[0]
        resultats.append((app.name, ca, f1, time.perf_counter() - t))
        print(f"  {app.name:<22} accuracy {ca:.3f}   macro-F1 {f1:.3f}   ({resultats[-1][3]:.0f} s)")

    with open(DOSSIER / "resultats_orange.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["modele_orange", "accuracy", "f1_macro", "secondes"])
        w.writerows([(n, f"{a:.4f}", f"{b:.4f}", f"{s:.1f}") for n, a, b, s in resultats])
    print("Résultats : validation_orange/resultats_orange.csv")
