"""Exporte 500 textes du jeu de test (même découpage que le notebook 03) pour le test de non-régression."""
import pandas as pd
from sklearn.model_selection import train_test_split

from veille_jo import bd
from veille_jo.traitement import THEMES

with bd.ouvrir() as con:
    df = pd.read_sql("SELECT titre, contenu_texte, theme_site FROM textes_propres WHERE utilisable = 1", con)
etiq = df[df.theme_site.isin(THEMES)]
_, test = train_test_split(etiq, test_size=0.2, stratify=etiq.theme_site, random_state=42)
ech, _ = train_test_split(test, train_size=500, stratify=test.theme_site, random_state=0)
ech = ech.assign(contenu_texte=ech.contenu_texte.str[:3000]).rename(columns={"theme_site": "theme"})
ech.to_csv("tests/donnees/echantillon_test.csv", index=False, encoding="utf-8")
print(len(ech), "textes exportés")
