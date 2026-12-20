"""Service de collecte : chaque jour, récupère les nouveaux textes, les classe et envoie les alertes.

Usage : python -m scripts.collecteur            (tourne en continu, collecte chaque jour à HEURE_COLLECTE)
        python -m scripts.collecteur --une-fois (une seule collecte, puis s'arrête)
"""
import logging
import sys

from apscheduler.schedulers.blocking import BlockingScheduler

from veille_jo import alertes, bd, config, pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("veille_jo.collecteur")


def tache(avec_alertes=True):
    """Collecte, classe, puis annonce les nouveaux textes. avec_alertes=False pour la version en ligne, dont la base
    est retéléchargée à chaque réveil (les alertes y partent de /api/collecter, appelé chaque matin par GitHub)."""
    with bd.ouvrir() as con:
        ids, statut = pipeline.cycle_quotidien(con)
        log.info("collecte %s : %s nouveau(x) texte(s)", statut, len(ids))
        if avec_alertes:
            alertes.envoyer_alertes(con, ids)


if __name__ == "__main__":
    tache()                                   # une collecte au démarrage
    if "--une-fois" in sys.argv:
        sys.exit(0)
    planif = BlockingScheduler(timezone="Africa/Djibouti")
    planif.add_job(tache, "cron", hour=config.HEURE_COLLECTE, minute=0, id="collecte_quotidienne")
    log.info("Collecte programmée chaque jour à %s h (heure de Djibouti)", config.HEURE_COLLECTE)
    planif.start()
