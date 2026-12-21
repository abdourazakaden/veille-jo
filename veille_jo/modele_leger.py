"""Version allégée du modèle de thème, pour le déploiement en ligne (offre gratuite à 512 Mo de mémoire).

Le modèle entraîné (TF-IDF + 3 SVM linéaires calibrés par sigmoïde) est exporté en simples tableaux numpy :
vocabulaire, poids IDF, coefficients, paramètres de calibration. La prédiction refait exactement les mêmes
calculs que scikit-learn, sans charger scikit-learn ni scipy (environ 150 Mo de mémoire économisés).
Le test tests/test_modele.py vérifie que les probabilités sont identiques à celles du modèle d'origine.
"""
import math
import re
import unicodedata

import numpy as np


def exporter(pipeline, chemin):
    """Pipeline scikit-learn (TfidfVectorizer + CalibratedClassifierCV(LinearSVC)) → fichier .npz."""
    vec, clf = pipeline.steps[0][1], pipeline.steps[-1][1]
    assert vec.analyzer == "word" and vec.norm == "l2" and vec.use_idf and vec.sublinear_tf and vec.lowercase
    assert vec.strip_accents == "unicode" and vec.stop_words is None and clf.method == "sigmoid"
    vocab = sorted(vec.vocabulary_, key=vec.vocabulary_.get)
    ccs = clf.calibrated_classifiers_
    for cc in ccs:
        assert list(cc.classes) == list(clf.classes_)
    np.savez_compressed(
        chemin,
        vocabulaire=np.array(vocab, dtype=str),
        idf=vec.idf_,
        # (termes, modèles, classes) : on lit d'un coup les coefficients des termes présents dans un texte
        coef=np.stack([cc.estimator.coef_ for cc in ccs]).transpose(2, 0, 1).astype(np.float32),
        intercept=np.stack([cc.estimator.intercept_ for cc in ccs]),
        a=np.array([[c.a_ for c in cc.calibrators] for cc in ccs]),
        b=np.array([[c.b_ for c in cc.calibrators] for cc in ccs]),
        classes=np.array(clf.classes_, dtype=str),
        motif=np.array(vec.token_pattern),
        ngrammes=np.array(vec.ngram_range),
    )


def _sans_accents(s):
    """Identique à sklearn.feature_extraction.text.strip_accents_unicode."""
    try:
        s.encode("ASCII", errors="strict")
        return s
    except UnicodeEncodeError:
        return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


class ModeleLeger:
    def __init__(self, chemin):
        d = np.load(chemin)
        self.vocabulaire = {t: i for i, t in enumerate(d["vocabulaire"].tolist())}
        self.idf, self.coef, self.intercept = d["idf"], d["coef"], d["intercept"]
        self.a, self.b = d["a"], d["b"]
        self.classes_ = d["classes"]
        self.motif = re.compile(str(d["motif"]))
        self.n_min, self.n_max = (int(n) for n in d["ngrammes"])

    def _termes(self, texte):
        mots = self.motif.findall(_sans_accents(texte.lower()))
        termes = list(mots) if self.n_min == 1 else []
        for n in range(max(self.n_min, 2), min(self.n_max, len(mots)) + 1):
            termes += [" ".join(mots[i:i + n]) for i in range(len(mots) - n + 1)]
        return termes

    def poids_tfidf(self, texte):
        """(indices des termes connus, poids TF-IDF normalisés) : la même chose que TfidfVectorizer.transform."""
        compte = {}
        for t in self._termes(texte):
            i = self.vocabulaire.get(t)
            if i is not None:
                compte[i] = compte.get(i, 0) + 1
        if not compte:
            return np.zeros(0, dtype=np.int64), np.zeros(0)
        idx = np.fromiter(compte, dtype=np.int64)
        w = np.array([math.log(c) + 1 for c in compte.values()]) * self.idf[idx]          # TF sous-linéaire × IDF
        return idx, w / np.linalg.norm(w)                                                   # norme L2

    def _proba(self, texte):
        idx, w = self.poids_tfidf(texte)
        k = len(self.intercept)                                   # nombre de modèles calibrés
        if len(idx):
            score = np.tensordot(w, self.coef[idx].astype(np.float64), axes=1) + self.intercept
        else:
            score = self.intercept.copy()
        p = 1.0 / (1.0 + np.exp(self.a * score + self.b))        # calibration sigmoïde, par classe
        total = p.sum(axis=1, keepdims=True)
        p = np.where(total == 0, 1.0 / p.shape[1], p / np.where(total == 0, 1, total))
        p[(1.0 < p) & (p <= 1.0 + 1e-5)] = 1.0
        return p.sum(axis=0) / k                                  # moyenne des modèles calibrés

    def predict_proba(self, textes):
        return np.array([self._proba(t) for t in textes])

    def predict(self, textes):
        return self.classes_[self.predict_proba(textes).argmax(axis=1)]
