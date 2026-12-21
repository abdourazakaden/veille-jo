# Image unique pour les services Python de Veille JO (API, interface, collecteur, bot).
# Chaque service la lance avec une commande différente (voir docker-compose.yml).
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Africa/Djibouti \
    PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10

WORKDIR /app

COPY requirements.txt .
# Cache pip conservé entre deux constructions : après une coupure réseau, rien n'est retéléchargé
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

COPY veille_jo/ veille_jo/
COPY api/ api/
COPY interface/ interface/
COPY .streamlit/ .streamlit/
COPY bot/ bot/
COPY scripts/ scripts/
COPY modeles/ modeles/

# Utilisateur sans droits d'administration
RUN useradd --create-home veillejo && mkdir -p /app/donnees && chown -R veillejo /app
USER veillejo

EXPOSE 8000 8501
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
