"""Calcule les prédictions pour tous les textes de la base (à lancer après un changement de modèle).

Usage : python -m scripts.predire_tout          (textes sans prédiction)
        python -m scripts.predire_tout --tout   (tout recalculer)
"""
import logging
import sys
import time

from veille_jo import bd, pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

if __name__ == "__main__":
    t0 = time.time()
    with bd.ouvrir() as con:
        n = pipeline.traiter(con, seulement_manquants="--tout" not in sys.argv)
    print(f"{n} textes traités en {time.time() - t0:.0f} s")
