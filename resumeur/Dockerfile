# Service de résumé CamemBERT, pour la version Docker locale (docker compose).
# Il n'est pas déployé en ligne : le modèle (environ 440 Mo) et PyTorch dépassent les 512 Mo de l'offre gratuite.
# Construire depuis la racine du projet : docker build -f resumeur/Dockerfile .
FROM python:3.11-slim

# PyTorch pèse environ 200 Mo : délai plus long et reprises, pour une connexion lente
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HOME=/app/hf PIP_DEFAULT_TIMEOUT=120 PIP_RETRIES=10

WORKDIR /app
COPY resumeur/requirements.txt .
# Deux étapes et un cache pip conservé entre deux constructions : après une coupure réseau, rien n'est retéléchargé
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install torch --index-url https://download.pytorch.org/whl/cpu
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

# L'utilisateur est créé avant le téléchargement : un chown après coup recopierait les 440 Mo dans une nouvelle couche
RUN useradd --create-home veillejo && chown veillejo /app
USER veillejo

# Le modèle est téléchargé à la construction de l'image : le service démarre ensuite sans Internet
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('dangvantuan/sentence-camembert-base')"
ENV HF_HUB_OFFLINE=1

COPY veille_jo/ veille_jo/
COPY resumeur/ resumeur/

EXPOSE 8100
CMD ["uvicorn", "resumeur.main:app", "--host", "0.0.0.0", "--port", "8100"]
