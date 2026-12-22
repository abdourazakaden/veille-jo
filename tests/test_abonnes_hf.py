"""Sauvegarde des abonnements du bot sur Hugging Face, sans réseau : les appels HTTP sont remplacés."""
import base64
import json

import pytest

from veille_jo import abonnes_hf, bd, config

SANTE, FINANCES = "Santé et affaires sociales", "Finances, budget et économie"


class Reponse:
    def __init__(self, statut=200, contenu=None):
        self.status_code, self._contenu = statut, contenu

    def json(self):
        return self._contenu

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


@pytest.fixture()
def con(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CHEMIN_BD", tmp_path / "test.db")
    monkeypatch.setattr(config, "DEPOT_ABONNES", "compte/veille-jo-abonnes")
    monkeypatch.setattr(config, "HF_TOKEN", "jeton-de-test")
    with bd.ouvrir() as c:
        yield c


def test_rien_sans_depot_configure(con, monkeypatch):
    monkeypatch.setattr(config, "HF_TOKEN", "")
    monkeypatch.setattr(abonnes_hf.requests, "get", lambda *a, **k: pytest.fail("aucun appel attendu"))
    monkeypatch.setattr(abonnes_hf.requests, "post", lambda *a, **k: pytest.fail("aucun appel attendu"))
    assert abonnes_hf.charger(con) == 0
    abonnes_hf.sauvegarder()                       # ne lance rien


def test_charger_recopie_les_abonnements(con, monkeypatch):
    appels = []

    def faux_get(url, headers, timeout):
        appels.append((url, headers))
        return Reponse(200, [{"chat_id": 11, "theme": SANTE}, {"chat_id": 22, "theme": FINANCES}])

    monkeypatch.setattr(abonnes_hf.requests, "get", faux_get)
    assert abonnes_hf.charger(con) == 2
    assert abonnes_hf.charger(con) == 2            # deux fois de suite : pas de doublon
    lignes = [tuple(r) for r in con.execute("SELECT chat_id, theme FROM abonnes ORDER BY chat_id")]
    assert lignes == [(11, SANTE), (22, FINANCES)]
    url, entetes = appels[0]
    assert url.endswith("/datasets/compte/veille-jo-abonnes/resolve/main/abonnes.json")
    assert entetes == {"Authorization": "Bearer jeton-de-test"}


def test_premier_demarrage_sans_fichier(con, monkeypatch):
    monkeypatch.setattr(abonnes_hf.requests, "get", lambda *a, **k: Reponse(404))
    assert abonnes_hf.charger(con) == 0


def test_sauvegarde_ecrit_le_fichier_complet(con, monkeypatch):
    con.execute("INSERT INTO abonnes (chat_id, theme) VALUES (22, ?), (11, ?)", (FINANCES, SANTE))
    con.commit()
    envois = []
    monkeypatch.setattr(abonnes_hf.requests, "post",
                        lambda url, data, headers, timeout: envois.append((url, data, headers)) or Reponse(200))
    abonnes_hf._sauvegarder_maintenant()
    url, data, entetes = envois[0]
    assert url.endswith("/api/datasets/compte/veille-jo-abonnes/commit/main")
    assert entetes["Content-Type"] == "application/x-ndjson"
    entete, fichier = [json.loads(ligne) for ligne in data.decode("utf-8").splitlines()]
    assert entete["key"] == "header" and fichier["value"]["path"] == "abonnes.json"
    contenu = json.loads(base64.b64decode(fichier["value"]["content"]))
    assert contenu == [{"chat_id": 11, "theme": SANTE}, {"chat_id": 22, "theme": FINANCES}]


def test_echec_de_sauvegarde_sans_plantage(con, monkeypatch):
    monkeypatch.setattr(abonnes_hf.requests, "post", lambda *a, **k: Reponse(503))
    abonnes_hf._sauvegarder_maintenant()           # l'erreur est notée dans le journal, le bot continue
