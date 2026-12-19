"""Configuration centrale de Veille JO (modifiable par variables d'environnement)."""
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent

# Base de données SQLite et modèles
CHEMIN_BD = Path(os.getenv("VEILLE_JO_BD", RACINE / "donnees" / "veille_jo.db"))
DOSSIER_MODELES = Path(os.getenv("VEILLE_JO_MODELES", RACINE / "modeles"))
VERSION_MODELE = os.getenv("VEILLE_JO_VERSION_MODELE", "theme_v1")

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
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
