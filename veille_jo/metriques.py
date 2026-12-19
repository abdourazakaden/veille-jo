"""Métriques Prometheus exposées par l'API (lues par Grafana)."""
from prometheus_client import Counter, Gauge, Histogram

REQUETES = Counter("veille_jo_requetes_total", "Requêtes reçues par l'API", ["route", "statut"])
LATENCE = Histogram("veille_jo_latence_secondes", "Temps de réponse de l'API", ["route"],
                    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5))
PREDICTIONS = Counter("veille_jo_predictions_total", "Prédictions de thème faites à la demande", ["theme"])
RETOURS = Counter("veille_jo_retours_total", "Corrections de thème envoyées par les utilisateurs")

TEXTES = Gauge("veille_jo_textes", "Nombre de textes dans la base")
NOUVEAUX_DERNIERE_COLLECTE = Gauge("veille_jo_nouveaux_derniere_collecte", "Textes ajoutés lors de la dernière collecte")
COLLECTE_OK = Gauge("veille_jo_derniere_collecte_ok", "1 si la dernière collecte a réussi, 0 sinon")
AGE_COLLECTE_HEURES = Gauge("veille_jo_age_derniere_collecte_heures", "Heures écoulées depuis la dernière collecte")
CONFIANCE_RECENTE = Gauge("veille_jo_confiance_moyenne_recente", "Confiance moyenne des 100 derniers textes")
PART_INCERTAINS = Gauge("veille_jo_part_incertains_recente", "Part de thèmes « Incertain » sur les 100 derniers textes")
CONFIANCE_REFERENCE = Gauge("veille_jo_confiance_reference", "Confiance moyenne mesurée sur le jeu de test du modèle")
