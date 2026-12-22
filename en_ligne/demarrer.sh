#!/bin/bash
# Démarrage de la version en ligne : base de données, puis API (+ collecte), bot, site et nginx.
set -e
BD=/app/donnees/veille_jo.db
PORT=${PORT:-10000}                       # Render fournit le port dans la variable PORT

# Le disque d'un service gratuit est effacé à chaque redémarrage :
# on retélécharge la base publiée sur Hugging Face (la collecte rattrape ensuite les nouveaux textes).
if [ ! -f "$BD" ]; then
    echo "Téléchargement de la base : $VEILLE_JO_URL_BD"
    python -c "
import os, requests
r = requests.get(os.environ['VEILLE_JO_URL_BD'], stream=True, timeout=600); r.raise_for_status()
with open('$BD.part', 'wb') as f:
    for bloc in r.iter_content(1 << 20): f.write(bloc)
os.replace('$BD.part', '$BD')"
fi

# Les abonnements du bot sont sauvegardés dans un dépôt Hugging Face privé : on les relit avant de démarrer.
python -m veille_jo.abonnes_hf charger || true

sed "s/PORT_PUBLIC/$PORT/" /app/nginx.conf > /tmp/nginx.conf
uvicorn api.main:app --host 127.0.0.1 --port 8000 --root-path /api &
if [ -n "$TELEGRAM_TOKEN" ]; then python -m bot.bot & fi
streamlit run interface/app.py --server.port 8501 --server.address 127.0.0.1 \
    --server.headless true --browser.gatherUsageStats false --server.maxUploadSize 10 &
nginx -c /tmp/nginx.conf -g "daemon off;" &

# Si un service s'arrête, on arrête le conteneur : l'hébergeur le relance.
wait -n
exit 1
