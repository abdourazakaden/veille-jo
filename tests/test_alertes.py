"""Tests des alertes Telegram (chaîne publique et abonnés), sans rien envoyer : l'envoi est remplacé par un enregistreur."""
from datetime import datetime, timezone

import pytest
import requests

from veille_jo import alertes, bd, config
from veille_jo.traitement import INCERTAIN, THEMES

SANTE, FINANCES = "Santé et affaires sociales", "Finances, budget et économie"
# id, date de mise en ligne (heure de Djibouti), thème, nominatif
TEXTES = [(1, "2026-12-14T09:00:00", SANTE, 0), (2, "2026-12-15T09:00:00", FINANCES, 0),
          (3, "2026-12-16T09:00:00", SANTE, 0), (4, "2026-12-16T10:00:00", SANTE, 1)]


@pytest.fixture()
def con(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CHEMIN_BD", tmp_path / "test.db")
    monkeypatch.setattr(config, "TELEGRAM_CANAL", "@chaine_test")
    monkeypatch.setattr(alertes, "PAUSE_CANAL", 0)
    monkeypatch.setattr(alertes, "PAUSE_ABONNES", 0)
    with bd.ouvrir() as c:
        for i, date, theme, nominatif in TEXTES:
            c.execute("INSERT INTO textes (id, date_pub, lien, titre) VALUES (?, ?, ?, 'titre')",
                      (i, date, f"https://www.journalofficiel.dj/t{i}"))
            c.execute("""INSERT INTO predictions (texte_id, type_texte, theme, resume_titre, resume, nominatif)
                         VALUES (?, 'Décret', ?, ?, 'Le présent décret <organise> les hôpitaux.', ?)""",
                      (i, theme, f"portant texte {i}", nominatif))
        yield c


@pytest.fixture()
def envois(monkeypatch):
    """Remplace l'envoi à Telegram : chaque message est noté (destinataire, texte) au lieu d'être envoyé."""
    notes = []
    monkeypatch.setattr(alertes, "publier", lambda chat_id, message: notes.append((chat_id, message)) or (True, ""))
    return notes


def test_mots_cles_des_themes():
    mots = [alertes.mot_cle(t) for t in THEMES + [INCERTAIN]]
    assert len(set(mots)) == len(mots)                                   # un mot-clé distinct par thème
    assert all(m[0] == "#" and m[1:].isalnum() for m in mots)            # sans espace ni ponctuation
    assert alertes.mot_cle(FINANCES) == "#Finances"
    assert alertes.mot_cle("Affaires étrangères") == "#AffairesÉtrangères"
    assert alertes.mot_cle("Arrêté de Promulgation") == "#ArrêtéDePromulgation"


def test_message_de_la_chaine(con):
    t = con.execute(f"{alertes.REQUETE} WHERE t.id = 1").fetchone()
    msg = alertes.message_canal(t)
    assert msg.endswith("#Santé #Décret")
    assert "&lt;organise&gt;" in msg                                     # HTML échappé
    assert "https://www.journalofficiel.dj/t1" in msg and "seul le texte du Journal officiel fait foi" in msg


def test_chaque_texte_est_publie_une_seule_fois_dans_la_chaine(con, envois):
    alertes.envoyer_alertes(con, [1, 2, 3, 4])
    assert [d for d, _ in envois] == ["@chaine_test"] * 3                # le texte nominatif 4 n'est pas publié
    assert ["t1" in m for _, m in envois] == [True, False, False]        # du plus ancien au plus récent
    assert con.execute("SELECT COUNT(*) FROM predictions WHERE notifie = 1").fetchone()[0] == 4
    envois.clear()
    alertes.envoyer_alertes(con, [1, 2, 3, 4])
    assert envois == []                                                  # déjà signalés : rien ne repart


def test_plafond_de_messages_par_collecte(con, envois, monkeypatch):
    monkeypatch.setattr(config, "MAX_ALERTES", 2)
    alertes.envoyer_alertes(con, [1, 2, 3])
    assert len(envois) == 3                                              # 2 textes, puis 1 renvoi vers le site
    assert "t2" in envois[0][1] and "t3" in envois[1][1]                 # les 2 plus récents
    assert "1 autre(s) texte(s)" in envois[2][1] and config.URL_SITE in envois[2][1]


def test_les_abonnes_recoivent_les_textes_de_leur_theme(con, envois):
    con.execute("INSERT INTO abonnes (chat_id, theme) VALUES (42, ?)", (FINANCES,))
    alertes.envoyer_alertes(con, [1, 2])
    assert [d for d, _ in envois] == ["@chaine_test", "@chaine_test", 42]
    assert "t2" in envois[2][1] and "#" not in envois[2][1]              # message personnel, sans mots-clés


def test_fenetre_de_dates_en_heure_de_djibouti(con):
    # 2026-12-16 06:00 UTC = 09:00 à Djibouti
    assert alertes.publies_depuis(con, datetime(2026, 12, 16, 6, 0, tzinfo=timezone.utc)) == [3, 4]
    assert alertes.publies_depuis(con, datetime(2026, 12, 16, 6, 1, tzinfo=timezone.utc)) == [4]
    assert alertes.publies_depuis(con, datetime(2026, 12, 15, 9, 0)) == [2, 3, 4]   # sans fuseau : heure locale


def test_le_jeton_ne_fuit_pas_dans_les_erreurs(monkeypatch):
    monkeypatch.setattr(config, "TELEGRAM_TOKEN", "123:SECRET")

    def panne(url, **_):
        raise requests.ConnectionError(f"Max retries exceeded with url: {url}")
    monkeypatch.setattr(requests, "post", panne)
    ok, raison = alertes.publier("@chaine_test", "bonjour")
    assert not ok and "SECRET" not in raison


def test_sans_jeton_rien_n_est_envoye(monkeypatch):
    monkeypatch.setattr(config, "TELEGRAM_TOKEN", "")
    assert alertes.publier("@chaine_test", "bonjour") == (False, "jeton Telegram absent (TELEGRAM_TOKEN)")
