# Image unique pour les services Python de Veille JO (API, interface, collecteur, bot).
# Chaque service la lance avec une commande différente (voir docker-compose.yml).
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Africa/Djibouti

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY veille_jo/ veille_jo/
COPY api/ api/
COPY interface/ interface/
COPY bot/ bot/
COPY scripts/ scripts/
COPY modeles/ modeles/

# Utilisateur sans droits d'administration
RUN useradd --create-home veillejo && mkdir -p /app/donnees && chown -R veillejo /app
USER veillejo

EXPOSE 8000 8501
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
