"""Configuration centrale de Veille JO (modifiable par variables d'environnement)."""
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent

# Base de données SQLite et modèles
CHEMIN_BD = Path(os.getenv("VEILLE_JO_BD", RACINE / "donnees" / "veille_jo.db"))
DOSSIER_MODELES = Path(os.getenv("VEILLE_JO_MODELES", RACINE / "modeles"))
# Version en production : fichier modeles/PRODUCTION (écrit par scripts/reentrainer.py, retour arrière possible)
_PRODUCTION = DOSSIER_MODELES / "PRODUCTION"
VERSION_MODELE = os.getenv("VEILLE_JO_VERSION_MODELE") or (
    _PRODUCTION.read_text(encoding="utf-8").strip() if _PRODUCTION.exists() else "theme_v1")

# Source : API publique WordPress du Journal officiel
URL_API = os.getenv("VEILLE_JO_URL_API", "https://www.journalofficiel.dj/wp-json/wp/v2")
TYPE_TEXTE = "texte-juridique"
CHAMPS = "id,date,modified,link,title,content,institution,nature-dun-texte"

# Collecte respectueuse du site officiel
PAUSE_SECONDES = float(os.getenv("VEILLE_JO_PAUSE", "1.0"))   # une requête par seconde
PAR_PAGE = 100                                                  # maximum autorisé par WordPress
USER_AGENT = "VeilleJO/0.1 (projet universitaire, collecte lente)"
HEURE_COLLECTE = int(os.getenv("VEILLE_JO_HEURE_COLLECTE", "7"))  # collecte quotidienne à 7 h

# Services
URL_API_INTERNE = os.getenv("VEILLE_JO_URL_API_INTERNE", "http://localhost:8000")
URL_SITE = os.getenv("VEILLE_JO_URL_SITE", "https://veille-jo.onrender.com")
# Service de résumé CamemBERT (version Docker locale seulement) ; vide = indisponible (version en ligne)
URL_RESUMEUR = os.getenv("VEILLE_JO_URL_RESUMEUR", "")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")

# Chaîne Telegram publique où le bot publie chaque nouveau texte (ex. @veille_jo_dj ; le bot en est administrateur).
# C'est Telegram qui garde la liste des abonnés : rien n'est perdu quand le service gratuit redémarre.
TELEGRAM_CANAL = os.getenv("TELEGRAM_CANAL", "").strip()
if TELEGRAM_CANAL and not TELEGRAM_CANAL.startswith(("@", "-")):
    TELEGRAM_CANAL = "@" + TELEGRAM_CANAL
# Abonnements du bot sauvegardés dans un dépôt Hugging Face privé (version en ligne : le disque est effacé au
# redémarrage). Vide = abonnements gardés dans la base locale seulement (veille_jo/abonnes_hf.py).
DEPOT_ABONNES = os.getenv("VEILLE_JO_DEPOT_ABONNES", "").strip()
HF_TOKEN = os.getenv("HF_TOKEN", "").strip()
MAX_ALERTES = int(os.getenv("VEILLE_JO_MAX_ALERTES", "15"))   # au-delà, un seul message renvoie vers le site
