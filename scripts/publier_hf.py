"""Publie la base de données sur Hugging Face (dépôt de données), d'où la version en ligne la télécharge au démarrage.

  python -m scripts.publier_hf

Variables : HF_TOKEN (jeton « write », ou connexion préalable avec « hf auth login »),
            HF_DATASET (par défaut Abdourazak56/veille-jo-donnees).
"""
import os
import sqlite3
from pathlib import Path

from veille_jo import config

BD_LEGERE = Path(config.CHEMIN_BD).with_name("veille_jo_space.db")
DEPOT = os.getenv("HF_DATASET", "Abdourazak56/veille-jo-donnees")
ANNEE_MIN = 1977          # indépendance : début des textes de la République
LONGUEUR_MAX = 5000       # caractères de texte gardés par document


def preparer_base():
    """Copie la base sans le HTML brut ni la table de travail des notebooks (environ 3 fois plus légère)."""
    BD_LEGERE.unlink(missing_ok=True)
    src, dst = sqlite3.connect(config.CHEMIN_BD), sqlite3.connect(BD_LEGERE)
    src.backup(dst)
    src.close()
    dst.execute("DROP TABLE IF EXISTS textes_propres")
    # En ligne, la base est gardée en mémoire (offre gratuite à 512 Mo) : on ne garde que la République
    # (depuis 1977, ce qu'affiche le site par défaut) et le début du texte (le lien officiel donne le texte complet).
    dst.execute(f"DELETE FROM predictions WHERE annee < {ANNEE_MIN}")
    dst.execute("DELETE FROM textes WHERE id NOT IN (SELECT texte_id FROM predictions)")
    dst.execute(f"UPDATE textes SET contenu_html = NULL, contenu_texte = substr(contenu_texte, 1, {LONGUEUR_MAX})")
    dst.execute("DELETE FROM abonnes")             # aucune donnée personnelle dans la base publique
    dst.execute("DELETE FROM retours")
    dst.commit()
    dst.execute("PRAGMA journal_mode = DELETE")
    dst.execute("VACUUM")
    dst.close()
    print(f"Base allégée : {BD_LEGERE} ({BD_LEGERE.stat().st_size / 1e6:.0f} Mo)")


def publier():
    from huggingface_hub import HfApi
    preparer_base()
    api = HfApi(token=os.getenv("HF_TOKEN"))
    api.create_repo(DEPOT, repo_type="dataset", exist_ok=True)
    api.upload_file(path_or_fileobj=str(BD_LEGERE), path_in_repo="veille_jo.db", repo_id=DEPOT,
                    repo_type="dataset", commit_message="Base Veille JO")
    print(f"Base publiée : https://huggingface.co/datasets/{DEPOT}")


if __name__ == "__main__":
    publier()
