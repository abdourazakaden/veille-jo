# Veille JO : veille automatique du Journal officiel de Djibouti

[![CI/CD Veille JO](https://github.com/abdourazakaden/veille-jo/actions/workflows/ci.yml/badge.svg)](https://github.com/abdourazakaden/veille-jo/actions/workflows/ci.yml)

Projet du module « Déploiement des modèles d'IA » (Pr Mephu), Master 2 Intelligence artificielle sectorielle,
Université de Djibouti, décembre 2026. Réalisé par **Mahamoud Isman Robleh** et **Abdourazak Aden Abdillahi**.

> Service non officiel : seul le texte publié au Journal officiel fait foi.

## En bref

Le Journal officiel de la République de Djibouti met en ligne une centaine de textes par mois, sans moyen pour un
lecteur d'être prévenu de ceux qui le concernent. Chaque matin, Veille JO :

1. **collecte** les nouveaux textes par l'API publique de journalofficiel.dj ;
2. **classe** chaque texte : son type (loi, décret, arrêté…) par une règle sur le titre, son thème (13 thèmes) par un
   modèle TF-IDF + SVM calibré ;
3. **résume** le texte par son article 1er, qui porte la décision : rien n'est inventé ;
4. **diffuse** le résultat sur un site web, dans une chaîne Telegram publique et auprès des abonnés d'un bot.

Le service est en ligne, testé et déployé automatiquement à chaque modification, supervisé, et son modèle n'est
remplacé que par un modèle au moins aussi bon. Tout tourne sur des offres gratuites.

## Liens

| Ressource | Adresse |
|---|---|
| Site en ligne | https://veille-jo.onrender.com (30 à 60 s au premier chargement : le service gratuit s'endort) |
| Analyse d'un exemple | https://veille-jo.onrender.com/tester?exemple=1 |
| Documentation de l'API | https://veille-jo.onrender.com/api/docs |
| Chaîne Telegram | https://t.me/veille_jo_dj |
| Bot Telegram | https://t.me/veille_jo_dj_bot |
| Rapport (PDF, 38 pages) | [rapport/Rapport_Veille_JO.pdf](rapport/Rapport_Veille_JO.pdf) |
| Diapositives de soutenance | [rapport/Soutenance_Veille_JO_v2.pptx](rapport/Soutenance_Veille_JO_v2.pptx) |
| Base de données publique | https://huggingface.co/datasets/Abdourazak56/veille-jo-donnees |

## Résultats

| Objectif de la proposition | Cible | Résultat |
|---|---|---|
| Type de texte | exactitude ≥ 95 % | **98,8 %** (F1 macro 0,995), par une règle sur le titre |
| Thème | F1 macro ≥ 0,80 | **0,838** sur 2 456 textes de test ; 0,833 ± 0,010 en validation croisée |
| Résumé | fidélité ≥ 4/5 | 0 % de nombre inventé, article 1er couvert à 100 % (50 textes) ; note humaine à faire |
| Fraîcheur | moins de 24 h | collecte programmée chaque jour à 7 h (heure de Djibouti) ; GitHub la lance avec quelques heures de retard, toujours dans la journée |
| Rapidité | moins de 2 s par texte | 0,33 ms pour le thème ; en ligne, `/textes` en 0,5 s |
| Fiabilité | 99 % des jours | trop tôt pour conclure : 1 échec pendant la mise en place (20/12), puis 4 succès sur 4 (21 au 24/12) |

Données : 58 240 textes collectés, dont 12 279 étiquetés en 13 thèmes par supervision faible, à partir du ministère
signataire. Cinq modèles ont été comparés sur le même découpage ; la comparaison, refaite dans Orange selon le
protocole du cours (`validation_orange/`), donne les mêmes conclusions.

## Ce que couvre le projet

| Étape du cycle de vie | Réalisation |
|---|---|
| Données | collecte complète (notebook 01), analyse et qualité (02), étiquettes de thème par supervision faible |
| Modèles | comparaison (03), seuil « Incertain », explication de chaque décision, résumé par règles comparé à CamemBERT (04) |
| Industrialisation | paquet Python commun `veille_jo`, API FastAPI, 7 services Docker Compose |
| Tests et CI/CD | 71 tests ; GitHub Actions teste, construit les images et ne laisse Render déployer que si tout est vert |
| Mise en ligne | Render (site et API derrière nginx), Hugging Face (base publique, abonnements privés), collecte quotidienne par GitHub Actions |
| Supervision | Prometheus et Grafana : latence, collectes, dérive du modèle (confiance des 100 derniers textes) |
| Maintenance | réentraînement contrôlé, registre des modèles, retour arrière en une commande |

## Organisation du dépôt

| Dossier ou fichier | Contenu |
|---|---|
| `notebooks/` | l'étude : collecte, exploration et qualité, modèles, résumés |
| `veille_jo/` | paquet commun : traitement, modèle et modèle allégé (numpy), chaîne quotidienne, lecture des PDF et Word, métriques, base |
| `api/` | API FastAPI |
| `interface/` | site Streamlit : fil d'actualité, test d'un fichier, statistiques |
| `bot/` | bot Telegram et alertes de la chaîne |
| `scripts/` | collecteur, prédiction de toute la base, réentraînement, export du modèle allégé, publication sur Hugging Face, démonstration de bout en bout |
| `resumeur/` | service de résumé CamemBERT (version Docker locale) |
| `modeles/` | modèles versionnés, leurs fiches, le registre et la version en production |
| `deploiement/`, `en_ligne/` | Prometheus et Grafana ; image en ligne (nginx, site et API) |
| `tests/` | les 71 tests automatiques |
| `validation_orange/` | validation du modèle dans Orange : script, workflow `.ows`, résultats |
| `.github/workflows/` | `ci.yml` (tests, images, déploiement) et `collecte.yml` (collecte quotidienne) |
| `rapport/` | rapport final et diapositives de soutenance (icônes : Tabler Icons, licence MIT) |
| `Rapport_projet_Veille_JO.pdf` | proposition de projet |
| `Choix_outils_et_validation_Orange.pdf` | choix des outils selon la grille du cours et validation dans Orange |

## Démarrage rapide

```bash
copy .env.exemple .env           # puis y mettre le jeton du bot Telegram
docker compose up -d --build     # les 7 services
pip install -r requirements-dev.txt
pytest                           # les 71 tests
```

Site : http://localhost:8501 · API : http://localhost:8000/docs · Grafana : http://localhost:3000.
La suite détaille chaque partie.

---

## Architecture

```
journalofficiel.dj (API WordPress)
        │  collecteur (chaque jour à 7 h, heure de Djibouti)
        ▼
  SQLite donnees/veille_jo.db ──► modèle TF-IDF + SVM calibré (version active : modeles/PRODUCTION)
        │
        ├── API FastAPI (port 8000) ──► interface Streamlit (port 8501)
        │        │                 └──► bot Telegram + chaîne publique (alertes, mots-clés par thème)
        │        ├── résumé CamemBERT (port 8100, Docker local seulement)
        │        └── /metrics ──► Prometheus (9090) ──► Grafana (3000)
        └── retours des utilisateurs (« thème incorrect ? ») → réentraînement
```

## Les notebooks (données et modèle)

| Notebook | Rôle |
|---|---|
| `notebooks/01_collecte.ipynb` | Collecte des 58 240 textes, avec reprise en cas de coupure |
| `notebooks/02_exploration_qualite.ipynb` | Qualité des données, règle du type, thèmes tirés des institutions |
| `notebooks/03_modeles.ipynb` | Comparaison des modèles, choix, seuil, résumé, sauvegarde du modèle |
| `notebooks/04_resumes.ipynb` | Résumé par règles ou par CamemBERT : mesures sur 50 textes, grille de notation à l'aveugle |

Résultats du modèle en production, theme_v2 (jeu de test) : accuracy 0,891, F1 macro 0,838 ; règle du type : F1 macro 0,995.

## Lancer avec Docker (recommandé)

```bash
copy .env.exemple .env          # puis remplir TELEGRAM_TOKEN (voir plus bas)
docker compose up -d --build
```

| Service | Adresse |
|---|---|
| Interface web | http://localhost:8501 |
| API (documentation) | http://localhost:8000/docs |
| Résumé CamemBERT (documentation) | http://localhost:8100/docs |
| Prometheus | http://localhost:9090 |
| Grafana (tableau « Veille JO – supervision ») | http://localhost:3000 |

La base `donnees/veille_jo.db` doit exister : elle est créée par le notebook 01 (puis 02) et remplie par `python -m scripts.predire_tout`.

Le premier `docker compose up --build` télécharge environ 1 Go pour le service CamemBERT (PyTorch et le modèle).

**Démonstration de la supervision**, sans CamemBERT ni bot (le bot en ligne utilise déjà le jeton Telegram : deux bots
avec le même jeton se gênent) :

```bash
docker compose up -d api interface prometheus grafana
```

Ouvrir Grafana (http://localhost:3000, sans mot de passe : le tableau s'ouvre directement, rafraîchi toutes les 10 s),
puis faire quelques prédictions sur le site (http://localhost:8501, page « Tester le modèle ») : les courbes
« Requêtes » et « Prédictions par thème » bougent dans les 30 secondes. Arrêter avec `docker compose stop`.

## Le site

Trois pages dans un menu en haut : « Fil d'actualité » (recherche, filtres, cartes des derniers textes),
« Tester le modèle » (`/tester`) et « Statistiques » (`/statistiques`). Le lien `/tester?exemple=1` ouvre directement
l'analyse d'un exemple, pratique en démonstration.

La mise en page reprend les codes de lecture de journalofficiel.dj (bandeau de recherche bleu marine, cartes de
textes, bloc de titre gris) pour que l'on s'y retrouve, mais garde sa propre identité : nom et logo Veille JO,
aucun emblème officiel, et la mention « service non officiel » en haut et en bas de chaque page. Les couleurs et la
police sont dans `.streamlit/config.toml`, le logo dans `interface/assets/`.

## Tester le modèle sur un fichier

Page « Tester le modèle » du site : on dépose un extrait du Journal officiel (PDF, Word ou texte, 10 Mo au maximum).
Le site lit le fichier en mémoire, sans l'enregistrer (`veille_jo/fichiers.py`) :
- il repère chaque texte (« Décret n°… », « Arrêté n°… ») et propose de choisir quand le fichier en contient plusieurs ;
- il retire le préambule (« VU… », « DÉCRÈTE ») : comme les textes du site sur lesquels le modèle a appris, le
  corps commence à l'article 1er ;
- il affiche le type, le thème, les 3 thèmes les plus probables, les mots qui ont le plus compté et le résumé.

Pour une démonstration, ouvrez un texte sur journalofficiel.dj, imprimez-le en PDF depuis le navigateur
(Ctrl+P → « Enregistrer au format PDF »), puis déposez-le. Pour le décret n° 2026-216, le résultat est identique à
celui de la collecte automatique : Finances, budget et économie, confiance 85 %, même résumé.
Un PDF scanné (une image) n'a pas de texte à lire : il faudrait une reconnaissance de caractères, non prise en charge.

Les mots qui ont compté sont calculés à partir du modèle : pour chaque terme du texte, son poids TF-IDF multiplié
par le coefficient du SVM pour le thème choisi. L'API les renvoie aussi (`POST /api/predire`, champs `probabilites`
et `mots_cles`).

## Deux résumés : règles et CamemBERT

Le résumé de production est extrait par une **règle** : l'article 1er du texte, qui porte en général la décision.
Son intertitre éventuel (« Objet », « Dispositions générales », « Définitions »…, 2 % des textes depuis 1977) est
retiré : le résumé commence par la phrase de l'article.
Un second résumé, fait par un **modèle de langage**, est proposé en local :
[`dangvantuan/sentence-camembert-base`](https://huggingface.co/dangvantuan/sentence-camembert-base),
une version de CamemBERT entraînée à comparer des phrases (`veille_jo/resume_ia.py`).

Le modèle découpe le texte en phrases et retire les formules sans intérêt (publication, signature, ancienne version
d'un texte modifié). Il garde ensuite les phrases les plus proches de l'objet du texte et du reste du texte, dans la
limite de 350 caractères. C'est un résumé **extractif** : chaque mot vient du texte officiel, le modèle ne peut
inventer ni date ni montant.

Comparaison sur 50 textes réglementaires (`notebooks/04_resumes.ipynb`) :

| | Règles (production) | CamemBERT |
|---|---|---|
| Bruit (formules, signature) | 0 % | 0 % |
| Nombres inventés | 0 % | 0 % |
| Article 1er couvert | 100 % | 60 % |
| Temps par texte | < 1 ms | ≈ 1 s |
| Modèle | aucun | 440 Mo |

Les règles restent en production : elles sont instantanées et vont droit à la décision, alors que CamemBERT choisit
parfois une phrase secondaire. Par exemple, il retient les frais d'une mission plutôt que la mission elle-même.
CamemBERT tourne comme **service séparé** (`resumeur/`, port 8100) dans Docker Compose. L'API l'appelle par
`GET /textes/{id}/resume-ia`, et le site affiche alors un bouton « Résumé CamemBERT » sur chaque texte.
En ligne, PyTorch et le modèle dépasseraient les 512 Mo de l'offre gratuite de Render : sans
`VEILLE_JO_URL_RESUMEUR`, le service en ligne garde les règles seules et fonctionne comme avant.

## Déploiement en ligne (Render + Hugging Face + GitHub Actions)

```
git push sur main ──► GitHub Actions : tests ─► image Docker ─► test de l'image en ligne
                                                                   │ tout est vert
                                                                   ▼
                     Render (offre gratuite) reconstruit en_ligne/Dockerfile et redéploie
                        nginx ─┬─ /      → site Streamlit
                               └─ /api/  → API FastAPI (docs, /predire, /metrics) + collecte intégrée
                        au démarrage : télécharge la base depuis Hugging Face (dépôt de données)

Chaque jour à 7 h (Djibouti) : GitHub Actions (collecte.yml) réveille le service et appelle
/api/collecter?alertes_depuis=<date de sa dernière collecte réussie> → alertes dans la chaîne Telegram
```

Mise en place (une seule fois) :

1. Base : `python -m scripts.publier_hf` publie la base allégée (36 Mo, sans HTML ni données personnelles)
   sur https://huggingface.co/datasets/Abdourazak56/veille-jo-donnees.
2. Render : se connecter avec GitHub → **New → Blueprint** → choisir ce dépôt (Render lit `render.yaml`),
   puis donner une valeur à `VEILLE_JO_TOKEN_ADMIN` (et `TELEGRAM_TOKEN`, `TELEGRAM_CANAL` pour le bot et la chaîne).
3. GitHub → Settings → Secrets and variables → Actions : secret `VEILLE_JO_TOKEN_ADMIN` (même valeur),
   variable `URL_VEILLE_JO` (adresse donnée par Render, ex. https://veille-jo.onrender.com).
4. Abonnements du bot : sur Hugging Face, créer un jeton *fine-grained* avec le droit d'écriture sur le dépôt
   **privé** `Abdourazak56/veille-jo-abonnes`, puis le donner à Render dans `HF_TOKEN`.

Limites de l'offre gratuite : 512 Mo de mémoire (le conteneur en utilise environ 270), le service s'endort après
15 min sans visite (30 à 60 s pour se réveiller), et le disque est effacé à chaque redémarrage : la base est
retéléchargée puis complétée par la collecte. Les abonnements du bot sont sauvegardés à part, dans un dépôt Hugging
Face privé (voir plus bas) ; les signalements des utilisateurs, eux, sont encore perdus au redémarrage.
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

## Bot et chaîne Telegram

1. Sur Telegram, écrire à **@BotFather**, commande `/newbot`, choisir un nom.
2. Copier le jeton reçu dans `.env` : `TELEGRAM_TOKEN=...` (ce fichier n'est jamais envoyé sur GitHub).
3. Créer une **chaîne publique** (ex. `@veille_jo_dj`), y ajouter le bot comme **administrateur**,
   et indiquer son nom : `TELEGRAM_CANAL=@veille_jo_dj` (dans `.env`, ou dans *Environment* sur Render).
4. `docker compose up -d bot`.

Commandes du bot : `/start`, `/themes` (s'abonner), `/abonnements`, `/derniers`, `/chercher <mots>`, `/aide`.

**Alertes.** Chaque nouveau texte réglementaire est publié dans la chaîne, avec un mot-clé par thème et par type
(`#Finances #Décret`) : dans la chaîne, toucher un mot-clé affiche tous les textes de ce thème. Les abonnés du bot
reçoivent aussi les textes de leurs thèmes, en message privé. Règles :

- les textes nominatifs (nominations, congés…) ne sont jamais annoncés ;
- au plus 15 messages par collecte (`VEILLE_JO_MAX_ALERTES`), puis un seul message renvoie vers le site,
  pour ne pas inonder la chaîne si le site du JO met en ligne des centaines de textes d'un coup (environ 1 000 début novembre 2026) ;
- en ligne, chaque texte est annoncé **une seule fois** : le service retélécharge sa base à chaque réveil, donc ce
  n'est pas lui qui se souvient de ce qui a été annoncé, mais GitHub. Chaque matin, `collecte.yml` envoie la date de
  sa dernière collecte réussie, et le service n'annonce que les textes mis en ligne depuis. Une collecte manquée
  est rattrapée le lendemain. La collecte de rattrapage du réveil, elle, n'envoie pas d'alertes.

C'est Telegram qui garde la liste des membres de la chaîne : elle ne perd rien quand le service gratuit redémarre,
et nous ne stockons aucun identifiant Telegram pour elle.

**Abonnements du bot en ligne.** Le disque du service gratuit est effacé à chaque redémarrage : chaque abonnement ou
désabonnement est donc recopié dans le fichier `abonnes.json` d'un dépôt Hugging Face **privé**
(`Abdourazak56/veille-jo-abonnes`, variable `VEILLE_JO_DEPOT_ABONNES`), que le service relit au démarrage
(`veille_jo/abonnes_hf.py`). Il faut un jeton Hugging Face avec droit d'écriture sur ce dépôt (`HF_TOKEN`). Les
identifiants Telegram n'apparaissent jamais dans la base publique. Sans ces variables (version locale), la base
locale garde les abonnements.

**Tester sans attendre une nouvelle publication du JO** (réservé à l'administrateur, aussi depuis `/api/docs`) :

```bash
# Toute la chaîne : le service oublie un texte récent, le recollecte sur journalofficiel.dj, le classe,
# le résume et l'annonce dans la chaîne (par défaut le texte le plus récent, sinon ?texte_id=...)
curl -X POST -H "X-Token: <mot de passe admin>" https://veille-jo.onrender.com/api/alertes/test-complet
# La même chose, présentée étape par étape pour une démonstration (mot de passe demandé sans s'afficher)
python -m scripts.demo_bout_en_bout 272116
# Seulement l'envoi : republier l'alerte d'un texte déjà collecté
curl -X POST -H "X-Token: <mot de passe admin>" https://veille-jo.onrender.com/api/alertes/rejouer/272134
```

## Tests et intégration continue

```bash
pip install -r requirements-dev.txt
pytest
```

71 tests : règles de traitement, lecture des fichiers déposés (PDF et Word fabriqués dans le test), routes de l'API, alertes Telegram (sans rien envoyer), sauvegarde des abonnements du bot (sans réseau), résumé CamemBERT (avec un encodeur factice, sans télécharger le modèle), non-régression du modèle, équivalence du modèle allégé. Le modèle déployé doit retrouver le score noté dans sa fiche sur l'échantillon de 500 textes (fichier intact, bonne préparation) ; la comparaison avec la version précédente est faite à la promotion, sur les 2 456 textes de test. Sur GitHub, `.github/workflows/ci.yml` lance ces tests, construit les deux images Docker et vérifie qu'elles démarrent ; Render ne redéploie que si tout est vert.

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
