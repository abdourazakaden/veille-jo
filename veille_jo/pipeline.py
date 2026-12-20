"""Chaîne de traitement : textes bruts -> prédictions enregistrées."""
import json
import logging
import threading
from datetime import datetime

from . import config, modele
from .collecte import collecter_nouveaux
from .traitement import corriger_annee, est_nominatif, extraire_infos, predire_type, resumer

log = logging.getLogger("veille_jo.pipeline")
# Une seule collecte à la fois : en ligne, le rattrapage du réveil et l'appel de GitHub arrivent ensemble,
# et les alertes ne doivent partir qu'une fois tous les textes classés.
_UNE_COLLECTE_A_LA_FOIS = threading.Lock()


def traiter(con, ids=None, taille_lot=2000, seulement_manquants=True):
    """Calcule type, thème, résumé et informations clés pour les textes donnés (ou tous ceux sans prédiction)."""
    if ids is not None:
        if not ids:
            return 0
        marque = ",".join("?" * len(ids))
        lignes = con.execute(f"SELECT id, date_pub, titre, contenu_texte FROM textes WHERE id IN ({marque})", ids).fetchall()
    elif seulement_manquants:
        lignes = con.execute("""SELECT t.id, t.date_pub, t.titre, t.contenu_texte FROM textes t
                                LEFT JOIN predictions p ON p.texte_id = t.id WHERE p.texte_id IS NULL""").fetchall()
    else:
        lignes = con.execute("SELECT id, date_pub, titre, contenu_texte FROM textes").fetchall()

    _, fiche = modele.charger()
    total = 0
    for debut in range(0, len(lignes), taille_lot):
        lot = lignes[debut:debut + taille_lot]
        themes = modele.predire_theme([l["titre"] for l in lot], [l["contenu_texte"] for l in lot])
        rangs = []
        for l, (theme, conf) in zip(lot, themes):
            res = resumer(l["titre"], l["contenu_texte"])
            infos = extraire_infos(l["titre"], l["contenu_texte"])
            rangs.append((l["id"], corriger_annee(l["date_pub"], l["titre"]), predire_type(l["titre"]), theme, conf,
                          res["titre"], res["essentiel"], infos["numero"], infos["date_signature"],
                          json.dumps(infos["modifie"], ensure_ascii=False), int(est_nominatif(l["titre"])),
                          fiche["version"]))
        con.executemany("""INSERT INTO predictions (texte_id, annee, type_texte, theme, confiance, resume_titre, resume,
                numero, date_signature, modifie, nominatif, version_modele)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(texte_id) DO UPDATE SET annee=excluded.annee, type_texte=excluded.type_texte,
                theme=excluded.theme, confiance=excluded.confiance, resume_titre=excluded.resume_titre,
                resume=excluded.resume, numero=excluded.numero, date_signature=excluded.date_signature,
                modifie=excluded.modifie, nominatif=excluded.nominatif, version_modele=excluded.version_modele,
                predit_le=datetime('now')""", rangs)
        con.commit()
        total += len(rangs)
        log.info("%s / %s textes traités", total, len(lignes))
    return total


def cycle_quotidien(con):
    """Collecte les nouveaux textes, les traite, et journalise le résultat. Renvoie les identifiants nouveaux."""
    with _UNE_COLLECTE_A_LA_FOIS:
        return _cycle(con)


def _cycle(con):
    debut = datetime.now().isoformat(timespec="seconds")
    try:
        ids = collecter_nouveaux(con)
        traiter(con, ids)
        statut, message = "ok", f"{len(ids)} nouveau(x) texte(s)"
    except Exception as e:  # la collecte ne doit jamais faire tomber le service
        log.exception("échec du cycle")
        ids, statut, message = [], "echec", str(e)[:500]
    con.execute("INSERT INTO journal_collecte (debut, fin, nouveaux, statut, message) VALUES (?,?,?,?,?)",
                (debut, datetime.now().isoformat(timespec="seconds"), len(ids), statut, message))
    con.commit()
    return ids, statut
