"""Exporte la version allégée du modèle (numpy seul) : modeles/<version>_leger.npz.

Usage : python -m scripts.exporter_modele_leger   (lancé aussi pendant la construction de l'image en ligne)
"""
import joblib

from veille_jo import config
from veille_jo.modele_leger import exporter

if __name__ == "__main__":
    src = config.DOSSIER_MODELES / f"{config.VERSION_MODELE}.joblib"
    dst = config.DOSSIER_MODELES / f"{config.VERSION_MODELE}_leger.npz"
    exporter(joblib.load(src), dst)
    print(f"Modèle allégé : {dst} ({dst.stat().st_size / 1e6:.1f} Mo)")
