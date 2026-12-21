"""API de Veille JO.

Lancer en local :  uvicorn api.main:app --reload
Documentation    :  http://localhost:8000/docs
"""
import json
import os
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

import requests
from fastapi import FastAPI, Header, HTTPException, Query, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from veille_jo import alertes, bd, config, metriques as m, modele, pipeline
from veille_jo.traitement import INCERTAIN, THEMES, extraire_infos, predire_type, resumer



@asynccontextmanager
async def demarrage(app):
    """En ligne (512 Mo de mémoire), la collecte tourne dans le processus de l'API pour ne charger
    le modèle qu'une fois. Avec Docker Compose, elle reste un service séparé (collecteur).
    En ligne, la base est retéléchargée à chaque réveil : cette collecte de rattrapage n'envoie pas d'alertes,
    sinon les textes déjà annoncés la veille repartiraient. Les alertes partent de /collecter (appel de GitHub)."""
    modele.charger()        # au démarrage : la première requête ne paie pas le chargement (jusqu'à 15 s)
    resumeur_disponible()   # première vérification du service CamemBERT, en arrière-plan
    planif = None
    if os.getenv("VEILLE_JO_COLLECTE_INTEGREE") == "1":
        from apscheduler.schedulers.background import BackgroundScheduler
        from scripts.collecteur import tache
        threading.Thread(target=tache, kwargs={"avec_alertes": False}, daemon=True).start()   # rattrapage au réveil
        planif = BackgroundScheduler(timezone="Africa/Djibouti")
        planif.add_job(tache, "cron", hour=config.HEURE_COLLECTE, minute=0, kwargs={"avec_alertes": False})
        planif.start()
    yield
    if planif:
        planif.shutdown(wait=False)


app = FastAPI(title="Veille JO", version="1.0", lifespan=demarrage,
              description="Textes du Journal officiel de Djibouti : classés par thème, résumés, avec lien officiel.")

TOKEN_ADMIN = os.getenv("VEILLE_JO_TOKEN_ADMIN", "changer-moi")
CHAMPS_LISTE = """t.id, p.annee, p.type_texte, p.theme, p.confiance, p.resume_titre, p.resume, p.numero,
                  p.date_signature, t.date_pub, t.lien, p.nominatif"""


def verifier_jeton(x_token):
    if x_token != TOKEN_ADMIN:
        raise HTTPException(403, "Jeton invalide")


# ------------------------------------------------------------------ métriques de chaque requête
@app.middleware("http")
async def mesurer(request: Request, call_next):
    debut = time.perf_counter()
    reponse = await call_next(request)
    route = request.scope.get("route")
    nom = route.path if route is not None else "autre"
    if not request.url.path.startswith("/metrics"):
        m.REQUETES.labels(nom, str(reponse.status_code)).inc()
        m.LATENCE.labels(nom).observe(time.perf_counter() - debut)
    return reponse


def actualiser_jauges(c):
    """Met à jour les jauges lues par Prometheus (appelé par /sante et /stats)."""
    m.TEXTES.set(c.execute("SELECT COUNT(*) FROM textes").fetchone()[0])
    der = c.execute("SELECT fin, nouveaux, statut FROM journal_collecte ORDER BY id DESC LIMIT 1").fetchone()
    if der:
        m.NOUVEAUX_DERNIERE_COLLECTE.set(der["nouveaux"] or 0)
        m.COLLECTE_OK.set(1 if der["statut"] == "ok" else 0)
        m.AGE_COLLECTE_HEURES.set((datetime.now() - datetime.fromisoformat(der["fin"])).total_seconds() / 3600)
    rec = c.execute("""SELECT AVG(confiance) conf, AVG(theme = ?) inc FROM
                       (SELECT p.confiance, p.theme FROM predictions p JOIN textes t ON t.id = p.texte_id
                        ORDER BY t.date_pub DESC LIMIT 100)""", (INCERTAIN,)).fetchone()
    if rec["conf"] is not None:
        m.CONFIANCE_RECENTE.set(rec["conf"]); m.PART_INCERTAINS.set(rec["inc"])
    _, fiche = modele.charger()
    m.CONFIANCE_REFERENCE.set(fiche.get("confiance_moyenne_test", 0))


# ------------------------------------------------------------------ routes
@app.get("/metrics", include_in_schema=False)
def metrics():
    """Lu par Prometheus toutes les 15 s : on actualise d'abord les jauges (base, collecte, dérive)."""
    with bd.ouvrir() as c:
        actualiser_jauges(c)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/sante", tags=["Service"])
def sante():
    with bd.ouvrir() as c:
        actualiser_jauges(c)
        n = c.execute("SELECT COUNT(*) FROM textes").fetchone()[0]
    _, fiche = modele.charger()
    return {"statut": "ok", "textes": n, "modele": fiche["version"], "algorithme": fiche["algorithme"],
            "resume_ia": resumeur_disponible()}


@app.get("/themes", tags=["Textes"])
def themes(depuis: int = 1977):
    with bd.ouvrir() as c:
        lignes = c.execute("SELECT theme, COUNT(*) n FROM predictions WHERE annee >= ? GROUP BY theme", (depuis,)).fetchall()
    compte = {l["theme"]: l["n"] for l in lignes}
    return [{"theme": t, "textes": compte.get(t, 0)} for t in THEMES + [INCERTAIN]]


@app.get("/textes", tags=["Textes"])
def textes(theme: Optional[str] = None, type_texte: Optional[str] = None,
           q: Optional[str] = Query(None, description="mot(s) à chercher dans le titre"),
           depuis: int = 1977, reglementaires: bool = Query(True, description="masquer les textes nominatifs"),
           limite: int = Query(20, le=100), decalage: int = 0):
    cond, params = ["p.annee >= ?"], [depuis]
    if theme:
        cond.append("p.theme = ?"); params.append(theme)
    if type_texte:
        cond.append("p.type_texte = ?"); params.append(type_texte)
    if q:
        for mot in q.split():
            cond.append("t.titre LIKE ?"); params.append(f"%{mot}%")
    if reglementaires:
        cond.append("p.nominatif = 0")
    where = " AND ".join(cond)
    with bd.ouvrir() as c:
        total = c.execute(f"SELECT COUNT(*) FROM textes t JOIN predictions p ON p.texte_id = t.id WHERE {where}", params).fetchone()[0]
        lignes = c.execute(f"""SELECT {CHAMPS_LISTE} FROM textes t JOIN predictions p ON p.texte_id = t.id
                               WHERE {where} ORDER BY t.date_pub DESC, t.id DESC LIMIT ? OFFSET ?""",
                           params + [limite, decalage]).fetchall()
    return {"total": total, "textes": [dict(l) for l in lignes]}


@app.get("/textes/{texte_id}", tags=["Textes"])
def texte(texte_id: int):
    with bd.ouvrir() as c:
        l = c.execute(f"""SELECT {CHAMPS_LISTE}, t.titre, t.contenu_texte, p.modifie, p.version_modele
                          FROM textes t JOIN predictions p ON p.texte_id = t.id WHERE t.id = ?""", (texte_id,)).fetchone()
    if l is None:
        raise HTTPException(404, "Texte introuvable")
    d = dict(l)
    d["modifie"] = json.loads(d["modifie"] or "[]")
    return d


_RESUMEUR = {"verifie_le": float("-inf"), "repond": False, "en_cours": False}


def verifier_resumeur():
    try:
        repond = requests.get(f"{config.URL_RESUMEUR}/sante", timeout=2).ok
    except requests.RequestException:
        repond = False
    _RESUMEUR.update(repond=repond, verifie_le=time.monotonic(), en_cours=False)


def resumeur_disponible():
    """Le service CamemBERT répond-il ? Sans lui, le site n'affiche pas le bouton « Résumé CamemBERT ».
    Vérifié au plus une fois par minute, en arrière-plan : quand le service n'est pas lancé, chercher son nom prend
    4 s, et le site (qui appelle /sante à chaque page) ne doit jamais attendre."""
    if not config.URL_RESUMEUR:
        return False
    if time.monotonic() - _RESUMEUR["verifie_le"] > 60 and not _RESUMEUR["en_cours"]:
        _RESUMEUR["en_cours"] = True
        threading.Thread(target=verifier_resumeur, daemon=True).start()
    return _RESUMEUR["repond"]


def resume_ia(titre, texte):
    """Résumé CamemBERT demandé au service « resumeur » (version Docker locale). None s'il n'est pas disponible."""
    if not resumeur_disponible():
        return None
    try:
        r = requests.post(f"{config.URL_RESUMEUR}/resumer", json={"titre": titre, "texte": texte or ""}, timeout=60)
        r.raise_for_status()
        return r.json()["resume"]
    except (requests.RequestException, KeyError, ValueError):
        return None


@app.get("/textes/{texte_id}/resume-ia", tags=["Textes"])
def texte_resume_ia(texte_id: int):
    """Résumé extractif par CamemBERT : le modèle choisit les phrases du texte, sans rien rédiger.
    Disponible seulement avec la version Docker locale (service « resumeur »)."""
    if not config.URL_RESUMEUR:
        raise HTTPException(503, "Résumé CamemBERT indisponible ici : il tourne dans la version Docker locale")
    with bd.ouvrir() as c:
        l = c.execute("SELECT titre, contenu_texte FROM textes WHERE id = ?", (texte_id,)).fetchone()
    if l is None:
        raise HTTPException(404, "Texte introuvable")
    res = resume_ia(l["titre"], l["contenu_texte"])
    if res is None:
        raise HTTPException(502, "Le service de résumé CamemBERT ne répond pas")
    return {"texte_id": texte_id, "resume_ia": res, "methode": "CamemBERT extractif"}


class Demande(BaseModel):
    titre: str = Field(..., examples=["Arrêté portant nomination des membres du conseil d'administration du Port"])
    texte: str = Field("", examples=["Article 1er : Sont nommés membres du conseil d'administration ..."])


@app.post("/predire", tags=["Modèle"])
def predire(d: Demande):
    """Classe un texte quelconque (démonstration du modèle en direct). Renvoie aussi ce qui a guidé la décision :
    les 3 thèmes les plus probables et les termes du texte qui ont le plus compté."""
    theme, conf = modele.predire_theme([d.titre], [d.texte])[0]
    m.PREDICTIONS.labels(theme).inc()
    return {"type_texte": predire_type(d.titre), "theme": theme, "confiance": round(conf, 3),
            **modele.expliquer(d.titre, d.texte),
            "resume": resumer(d.titre, d.texte), "resume_ia": resume_ia(d.titre, d.texte),
            "infos": extraire_infos(d.titre, d.texte), "modele": modele.charger()[1]["version"]}


class Retour(BaseModel):
    texte_id: int
    theme_propose: str
    commentaire: str = ""


@app.post("/retour", tags=["Boucle de retour"])
def retour(r: Retour):
    """Un utilisateur signale un thème incorrect : la correction servira au prochain entraînement."""
    if r.theme_propose not in THEMES:
        raise HTTPException(422, f"Thème inconnu. Thèmes possibles : {THEMES}")
    with bd.ouvrir() as c:
        p = c.execute("SELECT theme FROM predictions WHERE texte_id = ?", (r.texte_id,)).fetchone()
        if p is None:
            raise HTTPException(404, "Texte introuvable")
        c.execute("INSERT INTO retours (texte_id, theme_predit, theme_propose, commentaire) VALUES (?,?,?,?)",
                  (r.texte_id, p["theme"], r.theme_propose, r.commentaire[:500]))
    m.RETOURS.inc()
    return {"statut": "merci", "texte_id": r.texte_id}


@app.get("/retours", tags=["Boucle de retour"])
def lister_retours(x_token: str = Header(...)):
    """Exporte les corrections des utilisateurs pour le réentraînement (réservé à l'administrateur)."""
    verifier_jeton(x_token)
    with bd.ouvrir() as c:
        return [dict(l) for l in c.execute(
            "SELECT texte_id, theme_predit, theme_propose, cree_le FROM retours ORDER BY id")]


@app.get("/stats", tags=["Service"])
def stats():
    with bd.ouvrir() as c:
        actualiser_jauges(c)
        journal = [dict(l) for l in c.execute("SELECT * FROM journal_collecte ORDER BY id DESC LIMIT 10")]
        n_retours = c.execute("SELECT COUNT(*) FROM retours").fetchone()[0]
        par_annee = [dict(l) for l in c.execute(
            "SELECT annee, COUNT(*) n FROM predictions WHERE annee >= 1977 GROUP BY annee ORDER BY annee")]
    _, fiche = modele.charger()
    return {"modele": {k: fiche[k] for k in ("version", "algorithme", "seuil_confiance", "metriques_test")},
            "collectes": journal, "retours": n_retours, "textes_par_annee": par_annee,
            "confiance_recente": m.CONFIANCE_RECENTE._value.get(), "part_incertains_recente": m.PART_INCERTAINS._value.get()}


@app.post("/collecter", tags=["Service"])
def collecter(x_token: str = Header(...),
              alertes_depuis: Optional[datetime] = Query(
                  None, description="annoncer les textes mis en ligne depuis cette date (ISO 8601, ex. "
                                    "2026-12-20T04:00:00Z) ; par défaut, ceux trouvés par cette collecte")):
    """Lance une collecte immédiate puis publie les alertes (réservé à l'administrateur, en-tête X-Token).
    Chaque matin, GitHub donne la date de sa dernière collecte réussie : chaque texte est annoncé une seule fois,
    même si la base du service a été retéléchargée entre-temps."""
    verifier_jeton(x_token)
    with bd.ouvrir() as c:
        ids, statut = pipeline.cycle_quotidien(c)
        a_annoncer = ids if alertes_depuis is None else alertes.publies_depuis(c, alertes_depuis)
        envoyes = alertes.envoyer_alertes(c, a_annoncer)
    return {"statut": statut, "nouveaux": ids, "messages_envoyes": envoyes}


@app.post("/alertes/rejouer/{texte_id}", tags=["Service"])
def rejouer_alerte(texte_id: int, x_token: str = Header(...)):
    """Republie dans la chaîne Telegram l'alerte d'un texte déjà collecté : vérifie toute la chaîne d'envoi
    sans attendre une nouvelle publication du JO (réservé à l'administrateur, en-tête X-Token)."""
    verifier_jeton(x_token)
    if not (config.TELEGRAM_TOKEN and config.TELEGRAM_CANAL):
        raise HTTPException(503, "Chaîne Telegram non configurée (variables TELEGRAM_TOKEN et TELEGRAM_CANAL)")
    with bd.ouvrir() as c:
        t = c.execute(f"{alertes.REQUETE} WHERE t.id = ?", (texte_id,)).fetchone()
    if t is None:
        raise HTTPException(404, "Texte introuvable")
    if t["nominatif"]:
        raise HTTPException(422, "Texte nominatif (nomination, congé…) : aucune alerte n'est publiée pour ces textes")
    ok, raison = alertes.publier(config.TELEGRAM_CANAL, alertes.message_canal(t))
    if not ok:
        raise HTTPException(502, f"Telegram a refusé le message : {raison}")
    return {"statut": "publiée", "canal": config.TELEGRAM_CANAL, "texte_id": texte_id}


@app.post("/alertes/test-complet", tags=["Service"])
def test_complet(x_token: str = Header(...),
                 texte_id: Optional[int] = Query(None, description="un des 100 textes les plus récents ; "
                                                                   "par défaut, le plus récent non nominatif")):
    """Test de bout en bout, sans attendre une publication du Journal officiel (réservé à l'administrateur).
    Le service oublie un texte récent, puis lance la vraie chaîne : collecte sur journalofficiel.dj → classement
    → résumé → alerte dans la chaîne Telegram. Si la collecte échoue, le texte revient au prochain redémarrage."""
    verifier_jeton(x_token)
    with bd.ouvrir() as c:
        recents = [r[0] for r in c.execute("SELECT id FROM textes ORDER BY date_pub DESC, id DESC LIMIT 100")]
        if texte_id is None:
            r = c.execute("""SELECT t.id FROM textes t JOIN predictions p ON p.texte_id = t.id WHERE p.nominatif = 0
                             ORDER BY t.date_pub DESC, t.id DESC LIMIT 1""").fetchone()
            texte_id = r[0] if r else None
        if texte_id not in recents:
            raise HTTPException(422, "Choisissez un des 100 textes les plus récents : au-delà, la collecte s'arrête "
                                     "avant de l'atteindre (elle s'arrête dès qu'elle retrouve des textes connus)")
        c.execute("DELETE FROM predictions WHERE texte_id = ?", (texte_id,))
        c.execute("DELETE FROM textes WHERE id = ?", (texte_id,))
        c.commit()
        ids, statut = pipeline.cycle_quotidien(c)                    # 1. collecte, 2. classement et résumé
        if texte_id not in ids:
            raise HTTPException(502, f"La collecte n'a pas retrouvé le texte {texte_id} (statut : {statut})")
        envoyes = alertes.envoyer_alertes(c, ids)                    # 3. alerte
        p = c.execute("""SELECT t.titre, t.lien, p.type_texte, p.theme, p.confiance, p.resume, p.nominatif,
                                p.version_modele FROM textes t JOIN predictions p ON p.texte_id = t.id
                         WHERE t.id = ?""", (texte_id,)).fetchone()
    return {"texte_id": texte_id, "titre": p["titre"], "lien_officiel": p["lien"],
            "1_collecte": {"statut": statut, "textes_collectes": ids},
            "2_classement": {"type": p["type_texte"], "theme": p["theme"], "confiance": round(p["confiance"], 3),
                             "modele": p["version_modele"]},
            "3_resume": p["resume"],
            "4_alerte": {"canal": config.TELEGRAM_CANAL or None, "messages_envoyes": envoyes,
                         "remarque": "texte nominatif : jamais annoncé" if p["nominatif"] else None}}
