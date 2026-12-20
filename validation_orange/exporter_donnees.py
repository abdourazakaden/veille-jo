"""Exporte les textes étiquetés pour Orange, avec EXACTEMENT le découpage du notebook 03
(80 % entraînement / 20 % test, stratifié, random_state=42) et la même entrée du modèle (preparer).

Usage (depuis la racine du projet) : python -m validation_orange.exporter_donnees
"""
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

from veille_jo import bd
from veille_jo.traitement import THEMES, preparer

DOSSIER = Path(__file__).parent

with bd.ouvrir() as con:
    df = pd.read_sql("SELECT titre, contenu_texte, theme_site FROM textes_propres WHERE utilisable = 1", con)
etiq = df[df.theme_site.isin(THEMES)]
train, test = train_test_split(etiq, test_size=0.2, stratify=etiq.theme_site, random_state=42)
for nom, part in [("entrainement", train), ("test", test)]:
    sortie = pd.DataFrame({"texte": [preparer(t, x, version=1) for t, x in zip(part.titre, part.contenu_texte)],   # celle de theme_v1, validé dans Orange
                           "theme": part.theme_site.values})
    sortie.to_csv(DOSSIER / f"{nom}.csv", index=False, encoding="utf-8")
    print(f"{nom}.csv : {len(sortie)} textes")
