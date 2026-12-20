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


def test_metriques_prometheus(client):
    client.get("/sante")
    texte = client.get("/metrics").text
    assert "veille_jo_textes 3.0" in texte
    assert "veille_jo_requetes_total" in texte
