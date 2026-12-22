# Image de la version en ligne (Render) : un seul conteneur, un seul port public.
#   nginx ($PORT) ─┬─ /      → site Streamlit (8501)
#                  └─ /api/  → API FastAPI (8000) : /api/docs, /api/predire, /api/metrics…
# La collecte quotidienne tourne dans le processus de l'API (mémoire limitée à 512 Mo),
# le bot Telegram démarre si TELEGRAM_TOKEN est défini.
# Construire depuis la racine du projet : docker build -f en_ligne/Dockerfile .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=Africa/Djibouti MALLOC_ARENA_MAX=2 \
    VEILLE_JO_COLLECTE_INTEGREE=1 VEILLE_JO_MODELE_LEGER=1 \
    VEILLE_JO_LIEN_API=/api/docs \
    VEILLE_JO_URL_BD=https://huggingface.co/datasets/Abdourazak56/veille-jo-donnees/resolve/main/veille_jo.db \
    VEILLE_JO_DEPOT_ABONNES=Abdourazak56/veille-jo-abonnes

RUN apt-get update && apt-get install -y --no-install-recommends nginx \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY veille_jo/ veille_jo/
COPY api/ api/
COPY interface/ interface/
COPY .streamlit/ .streamlit/
COPY bot/ bot/
COPY scripts/ scripts/
COPY modeles/ modeles/
COPY en_ligne/nginx.conf en_ligne/demarrer.sh ./
# Version allégée du modèle (numpy seul) : scikit-learn n'est pas chargé en mémoire au démarrage
RUN python -m scripts.exporter_modele_leger

RUN sed -i 's/\r$//' demarrer.sh && chmod +x demarrer.sh \
    && useradd -m -u 1000 user && mkdir -p donnees && chown -R user /app
USER user

EXPOSE 10000
CMD ["./demarrer.sh"]
