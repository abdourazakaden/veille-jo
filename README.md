# Veille JO — veille automatique du Journal officiel de Djibouti

Projet du cours « Déploiement des modèles IA » (M. Mephu) — Mahamoud Isman Robleh et Abdourazak Aden Abdillahi, M2 IA sectorielle, Université de Djibouti.

Chaque matin, le système récupère les nouveaux textes publiés sur journalofficiel.dj, détermine leur type (loi, décret, arrêté…) et leur thème (13 thèmes), en fait un court résumé et prévient les abonnés par Telegram.

> Service non officiel : seul le texte publié au Journal officiel fait foi.

## Architecture

```
journalofficiel.dj (API WordPress)
        │  collecteur (chaque jour à 7 h, heure de Djibouti)
        ▼
  SQLite donnees/veille_jo.db ──► modèle TF-IDF + SVM calibré (version active : modeles/PRODUCTION)
        │
        ├── API FastAPI (port 8000) ──► interface Streamlit (port 8501)
        │        │                 └──► bot Telegram (abonnements par thème, alertes)
        │        └── /metrics ──► Prometheus (9090) ──► Grafana (3000)
        └── retours des utilisateurs (« thème incorrect ? ») → réentraînement
```

## Les notebooks (données et modèle)

| Notebook | Rôle |
|---|---|
| `notebooks/01_collecte.ipynb` | Collecte des 58 240 textes, avec reprise en cas de coupure |
| `notebooks/02_exploration_qualite.ipynb` | Qualité des données, règle du type, thèmes tirés des institutions |
| `notebooks/03_modeles.ipynb` | Comparaison des modèles, choix, seuil, résumé, sauvegarde du modèle |

Résultats du modèle retenu (jeu de test) : accuracy 0,892, F1 macro 0,840 ; règle du type : F1 macro 0,995.

## Lancer avec Docker (recommandé)

```bash
copy .env.exemple .env          # puis remplir TELEGRAM_TOKEN (voir plus bas)
docker compose up -d --build
```

| Service | Adresse |
|---|---|
| Interface web | http://localhost:8501 |
| API (documentation) | http://localhost:8000/docs |
| Prometheus | http://localhost:9090 |
| Grafana (tableau « Veille JO – supervision ») | http://localhost:3000 |

La base `donnees/veille_jo.db` doit exister : elle est créée par le notebook 01 (puis 02) et remplie par `python -m scripts.predire_tout`.

## Déploiement en ligne (Render + Hugging Face + GitHub Actions)

```
git push sur main ──► GitHub Actions : tests ─► image Docker ─► test de l'image en ligne
                                                                   │ tout est vert
                                                                   ▼
                     Render (offre gratuite) reconstruit en_ligne/Dockerfile et redéploie
                        nginx ─┬─ /      → site Streamlit
                               └─ /api/  → API FastAPI (docs, /predire, /metrics) + collecte intégrée
                        au démarrage : télécharge la base depuis Hugging Face (dépôt de données)

Chaque jour à 7 h (Djibouti) : GitHub Actions (collecte.yml) réveille le service et appelle /api/collecter
```

Mise en place (une seule fois) :

1. Base : `python -m scripts.publier_hf` publie la base allégée (154 Mo, sans HTML ni données personnelles)
   sur https://huggingface.co/datasets/Abdourazak56/veille-jo-donnees.
2. Render : se connecter avec GitHub → **New → Blueprint** → choisir ce dépôt (Render lit `render.yaml`),
   puis donner une valeur à `VEILLE_JO_TOKEN_ADMIN` (et `TELEGRAM_TOKEN` pour le bot).
3. GitHub → Settings → Secrets and variables → Actions : secret `VEILLE_JO_TOKEN_ADMIN` (même valeur),
   variable `URL_VEILLE_JO` (adresse donnée par Render, ex. https://veille-jo.onrender.com).

Limites de l'offre gratuite : 512 Mo de mémoire (le conteneur en utilise environ 270), le service s'endort après
15 min sans visite (30 à 60 s pour se réveiller), et le disque est effacé à chaque redémarrage : la base est
retéléchargée puis complétée par la collecte, mais les signalements des utilisateurs sont perdus.
Prometheus et Grafana tournent avec Docker Compose ; en ligne, les métriques restent lisibles sur `/api/metrics`.

## Lancer sans Docker

```bash
.venv\Scripts\activate
python -m scripts.predire_tout                 # prédictions des textes déjà collectés
uvicorn api.main:app --port 8000               # API
streamlit run interface/app.py                 # site web
python -m scripts.collecteur                   # collecte quotidienne
python -m bot.bot                              # bot Telegram
```

## Bot Telegram

1. Sur Telegram, écrire à **@BotFather**, commande `/newbot`, choisir un nom.
2. Copier le jeton reçu dans `.env` : `TELEGRAM_TOKEN=...` (ce fichier n'est jamais envoyé sur GitHub).
3. `docker compose up -d bot`.

Commandes : `/start`, `/themes` (s'abonner), `/abonnements`, `/derniers`, `/chercher <mots>`, `/aide`.

## Tests et intégration continue

```bash
pip install -r requirements-dev.txt
pytest
```

28 tests : règles de traitement, routes de l'API, non-régression du modèle, équivalence du modèle allégé. Le modèle déployé doit retrouver le score noté dans sa fiche sur l'échantillon de 500 textes (fichier intact, bonne préparation) ; la comparaison avec la version précédente est faite à la promotion, sur les 2 456 textes de test. Sur GitHub, `.github/workflows/ci.yml` lance ces tests, construit les deux images Docker et vérifie qu'elles démarrent ; Render ne redéploie que si tout est vert.

## Boucle de réentraînement

```
utilisateurs (bouton « Thème incorrect ? ») ─► table retours ─┐
annotations manuelles (donnees/a_annoter.csv) ───────────────┤
                                                              ▼
python -m scripts.reentrainer [--en-ligne]   (corrections du site en ligne via /api/retours)
   → entraîne theme_vN+1 (mêmes réglages, même découpage que le notebook 03)
   → compare avec la version en production sur le même jeu de test
   → promue seulement si le F1 macro ne baisse pas (tolérance 0,5 point), sinon refusée
   → trace de chaque essai dans modeles/registre.json, version active dans modeles/PRODUCTION
git push → CI (test de non-régression) → Render déploie la nouvelle version
```

Retour arrière : `python -m scripts.reentrainer --revenir theme_v1`, puis `git push`.

**La préparation des textes est versionnée avec le modèle.** La fiche de chaque modèle indique la version de `preparer` utilisée pour l'entraîner (`"preparation"`), et la prédiction l'applique. `theme_v1` (préparation 1) coupait le « no » au milieu des mots (« économie » → « eco ») ; `theme_v2` (préparation 2) est entraîné avec la règle corrigée. Un retour arrière vers `theme_v1` lui redonne donc sa propre préparation.

| Version | Préparation | Accuracy (test) | F1 macro (test) | F1 macro, validation croisée 5 plis |
|---|---|---|---|---|
| theme_v1 | 1 | 0,8921 | 0,8398 | 0,8340 ± 0,0093 |
| theme_v2 (en production) | 2 | 0,8913 | 0,8382 | 0,8331 ± 0,0095 |

L'écart entre les deux versions est dix fois plus petit que la variation d'un pli à l'autre : elles se valent. La v2 voit les vrais mots, et les règles corrigées en même temps améliorent 610 résumés (textes « AU LIEU DE : … LIRE : ») et 2 585 numéros de texte.

## Supervision

Le tableau Grafana suit le nombre de textes, l'âge de la dernière collecte, la latence de l'API, et la **dérive du modèle** : confiance moyenne des 100 derniers textes publiés comparée à celle du test, et part de textes « Incertain ».
