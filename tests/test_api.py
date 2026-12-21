"""Tests de l'API sur une petite base temporaire (sans toucher à la vraie base)."""
import json

import pytest
from fastapi.testclient import TestClient

from veille_jo import bd, config, pipeline

TEXTES = [
    (1, "2026-12-16T10:00:00", "https://www.journalofficiel.dj/t1",
     "Décret n° 2026-300/PR/MS portant organisation des hôpitaux publics",
     "Article 1er : Le présent décret organise les hôpitaux publics, les centres de santé et la vaccination."),
    (2, "2026-12-15T10:00:00", "https://www.journalofficiel.dj/t2",
     "Arrêté n° 2026-120/PR/MTRA portant nomination du directeur de l'emploi",
     "Article 1er : Est nommé directeur de l'emploi au Ministère du Travail ..."),
    (3, "2026-12-14T10:00:00", "https://www.journalofficiel.dj/t3",
     "Loi n° 230/AN/26/9ème L portant ratification d'un accord sur le port de Doraleh",
     "Article 1er : Est ratifié l'accord relatif au développement du port et des terminaux à conteneurs."),
]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CHEMIN_BD", tmp_path / "test.db")
    with bd.ouvrir() as con:
        con.executemany("""INSERT INTO textes (id, date_pub, lien, titre, contenu_texte, nature_ids, institution_ids)
                           VALUES (?,?,?,?,?,'[]','[]')""", TEXTES)
        pipeline.traiter(con)
    from api.main import app
    return TestClient(app)


def test_sante(client):
    r = client.get("/sante")
    assert r.status_code == 200 and r.json()["textes"] == 3


def test_fil_masque_les_textes_nominatifs(client):
    ids = [t["id"] for t in client.get("/textes").json()["textes"]]
    assert 2 not in ids and set(ids) == {1, 3}
    tous = [t["id"] for t in client.get("/textes", params={"reglementaires": False}).json()["textes"]]
    assert set(tous) == {1, 2, 3}


def test_detail_et_resume(client):
    d = client.get("/textes/1").json()
    assert d["type_texte"] == "Décret"
    assert d["resume"].startswith("Le présent décret organise")
    assert client.get("/textes/999").status_code == 404


def test_recherche(client):
    r = client.get("/textes", params={"q": "Doraleh"}).json()
    assert r["total"] == 1 and r["textes"][0]["id"] == 3


def test_predire(client):
    r = client.post("/predire", json={"titre": "Décret portant organisation des hôpitaux",
                                      "texte": "Article 1er : santé publique, hôpitaux et vaccination."}).json()
    assert r["type_texte"] == "Décret"
    assert r["theme"] == "Santé et affaires sociales"
    assert r["probabilites"][0]["theme"] == r["theme"] and len(r["probabilites"]) == 3
    assert "vaccination" in [m["terme"] for m in r["mots_cles"]]


def test_retour(client):
    assert client.post("/retour", json={"texte_id": 1, "theme_propose": "Santé et affaires sociales"}).status_code == 200
    assert client.post("/retour", json={"texte_id": 1, "theme_propose": "Thème inventé"}).status_code == 422
    assert client.post("/retour", json={"texte_id": 999, "theme_propose": "Santé et affaires sociales"}).status_code == 404


def test_export_des_retours_pour_reentrainement(client):
    from api.main import TOKEN_ADMIN
    client.post("/retour", json={"texte_id": 1, "theme_propose": "Travail, emploi et protection sociale"})
    assert client.get("/retours", headers={"X-Token": "mauvais"}).status_code == 403
    retours = client.get("/retours", headers={"X-Token": TOKEN_ADMIN}).json()
    assert retours[-1]["texte_id"] == 1 and retours[-1]["theme_propose"] == "Travail, emploi et protection sociale"


def test_collecte_protegee(client):
    assert client.post("/collecter", headers={"X-Token": "mauvais"}).status_code == 403


@pytest.fixture()
def chaine(monkeypatch):
    """Chaîne Telegram configurée ; l'envoi est remplacé par un enregistreur (rien ne part sur Telegram)."""
    from veille_jo import alertes
    monkeypatch.setattr(config, "TELEGRAM_TOKEN", "jeton-de-test")
    monkeypatch.setattr(config, "TELEGRAM_CANAL", "@chaine_test")
    monkeypatch.setattr(alertes, "PAUSE_CANAL", 0)
    envois = []
    monkeypatch.setattr(alertes, "publier", lambda chat_id, message: envois.append((chat_id, message)) or (True, ""))
    return envois


def test_collecte_annonce_les_textes_mis_en_ligne_depuis_la_date_donnee(client, chaine, monkeypatch):
    from api.main import TOKEN_ADMIN
    monkeypatch.setattr(pipeline, "cycle_quotidien", lambda con: ([], "ok"))   # pas d'appel au vrai site
    r = client.post("/collecter", headers={"X-Token": TOKEN_ADMIN},
                    params={"alertes_depuis": "2026-12-15T00:00:00Z"}).json()
    # textes 1 (16 déc.) et 2 (15 déc., nominatif : non annoncé) dans la fenêtre ; texte 3 (14 déc.) avant
    assert r["messages_envoyes"] == 1 and len(chaine) == 1
    assert chaine[0][0] == "@chaine_test" and "https://www.journalofficiel.dj/t1" in chaine[0][1]


def test_rejouer_une_alerte(client, chaine):
    from api.main import TOKEN_ADMIN
    entete = {"X-Token": TOKEN_ADMIN}
    assert client.post("/alertes/rejouer/1", headers={"X-Token": "mauvais"}).status_code == 403
    r = client.post("/alertes/rejouer/1", headers=entete)
    assert r.status_code == 200 and r.json()["canal"] == "@chaine_test"
    assert "#Santé" in chaine[0][1] and "https://www.journalofficiel.dj/t1" in chaine[0][1]
    assert client.post("/alertes/rejouer/2", headers=entete).status_code == 422     # nominatif
    assert client.post("/alertes/rejouer/999", headers=entete).status_code == 404


def test_rejouer_sans_chaine_configuree(client, monkeypatch):
    from api.main import TOKEN_ADMIN
    monkeypatch.setattr(config, "TELEGRAM_CANAL", "")
    assert client.post("/alertes/rejouer/1", headers={"X-Token": TOKEN_ADMIN}).status_code == 503


def test_metriques_prometheus(client):
    client.get("/sante")
    texte = client.get("/metrics").text
    assert "veille_jo_textes 3.0" in texte
    assert "veille_jo_requetes_total" in texte


def test_essai_de_bout_en_bout(client, chaine, monkeypatch):
    """Le service oublie le texte 1 ; la « collecte » (ici simulée, sans appeler le vrai site) le retrouve,
    il est reclassé, résumé, puis annoncé dans la chaîne."""
    from api.main import TOKEN_ADMIN

    def collecte_simulee(con):
        con.execute("""INSERT INTO textes (id, date_pub, lien, titre, contenu_texte, nature_ids, institution_ids)
                       VALUES (?,?,?,?,?,'[]','[]')""", TEXTES[0])
        return [1]
    monkeypatch.setattr(pipeline, "collecter_nouveaux", collecte_simulee)
    entete = {"X-Token": TOKEN_ADMIN}
    assert client.post("/alertes/test-complet", headers={"X-Token": "mauvais"}).status_code == 403
    assert client.post("/alertes/test-complet", headers=entete, params={"texte_id": 999}).status_code == 422
    r = client.post("/alertes/test-complet", headers=entete).json()        # par défaut : le plus récent non nominatif
    assert r["texte_id"] == 1 and r["1_collecte"] == {"statut": "ok", "textes_collectes": [1]}
    assert r["2_classement"]["type"] == "Décret" and r["3_resume"].startswith("Le présent décret organise")
    assert r["4_alerte"]["messages_envoyes"] == 1
    assert len(chaine) == 1 and "https://www.journalofficiel.dj/t1" in chaine[0][1]


def test_resume_camembert_absent_en_ligne(client):
    """En ligne (sans service « resumeur ») : le reste fonctionne, le résumé CamemBERT est signalé indisponible."""
    assert client.get("/sante").json()["resume_ia"] is False
    assert client.get("/textes/1/resume-ia").status_code == 503
    r = client.post("/predire", json={"titre": "Décret portant organisation des hôpitaux", "texte": ""}).json()
    assert r["resume_ia"] is None and r["resume"]["titre"]


def test_resume_camembert_avec_le_service(client, monkeypatch):
    import requests

    class Reponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"resume": "Le présent décret organise les hôpitaux publics."}
    from api import main

    class Sante:
        ok = True
    appels = []
    monkeypatch.setattr(config, "URL_RESUMEUR", "http://resumeur:8100")
    monkeypatch.setattr(main, "_RESUMEUR", {"verifie_le": float("-inf"), "repond": False, "en_cours": False})
    monkeypatch.setattr(requests, "get", lambda url, **k: Sante())
    monkeypatch.setattr(requests, "post", lambda url, **k: appels.append((url, k["json"])) or Reponse())
    main.verifier_resumeur()                      # la vérification d'arrière-plan, faite ici sans attendre
    assert client.get("/sante").json()["resume_ia"] is True
    r = client.get("/textes/1/resume-ia")
    assert r.status_code == 200 and r.json()["resume_ia"] == "Le présent décret organise les hôpitaux publics."
    assert appels[0][0] == "http://resumeur:8100/resumer" and appels[0][1]["titre"].startswith("Décret")
    assert client.get("/textes/999/resume-ia").status_code == 404

    def panne(url, **_):
        raise requests.ConnectionError("service arrêté")
    monkeypatch.setattr(requests, "post", panne)
    assert client.get("/textes/1/resume-ia").status_code == 502       # service arrêté : erreur claire


def test_bouton_camembert_cache_si_le_service_ne_repond_pas(client, monkeypatch):
    """Version Docker lancée sans le service « resumeur » : le site ne propose pas le résumé CamemBERT."""
    import requests
    from api import main

    def injoignable(url, **_):
        raise requests.ConnectionError("pas de service")
    monkeypatch.setattr(config, "URL_RESUMEUR", "http://resumeur:8100")
    monkeypatch.setattr(main, "_RESUMEUR", {"verifie_le": float("-inf"), "repond": True, "en_cours": False})
    monkeypatch.setattr(requests, "get", injoignable)
    main.verifier_resumeur()
    assert client.get("/sante").json()["resume_ia"] is False
    r = client.post("/predire", json={"titre": "Décret portant organisation des hôpitaux", "texte": ""}).json()
    assert r["resume_ia"] is None


def test_compteurs_par_theme_presents_des_le_demarrage(client):
    """Les compteurs existent à 0 avant toute prédiction : sinon Grafana ne voit pas la première (panneau vide)."""
    metriques = client.get("/metrics").text
    assert 'veille_jo_predictions_total{theme="Affaires étrangères"}' in metriques
    assert 'veille_jo_requetes_total{route="/predire",statut="200"}' in metriques


def test_la_verification_du_resumeur_ne_bloque_pas(client, monkeypatch):
    """Service CamemBERT introuvable (4 s pour chercher son nom) : /sante répond tout de suite, sans l'attendre."""
    import threading
    import time

    import requests
    from api import main
    feu = threading.Event()

    def lente(url, **_):
        feu.wait(5)
        raise requests.ConnectionError("nom introuvable")
    monkeypatch.setattr(config, "URL_RESUMEUR", "http://resumeur:8100")
    monkeypatch.setattr(main, "_RESUMEUR", {"verifie_le": float("-inf"), "repond": False, "en_cours": False})
    monkeypatch.setattr(requests, "get", lente)
    debut = time.perf_counter()
    assert client.get("/sante").json()["resume_ia"] is False
    assert client.get("/sante").status_code == 200        # une seule vérification à la fois
    assert time.perf_counter() - debut < 3
    feu.set()
