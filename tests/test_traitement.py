"""Tests des règles de traitement (type, entrée du modèle, résumé, informations clés)."""
from veille_jo.traitement import (corriger_annee, est_nominatif, extraire_infos, html_vers_texte, nettoyer_titre,
                                  predire_type, preparer, resumer)


def test_type_par_le_titre():
    assert predire_type("Décret n° 2026-240/PR/MI portant modification") == "Décret"
    assert predire_type("ARRÊTÉ n° 12 fixant") == "Arrêté"
    assert predire_type("Loi de finances rectificative pour 2025") == "Loi de finances"
    assert predire_type("Décisions n° 45 portant") == "Décision"
    assert predire_type("Texte sans type") == "Autre"


def test_le_numero_et_le_sigle_sont_retires():
    entree = preparer("Arrêté n° 2014-497/PR/MTRA portant recrutement", "Article 1er : ...")
    assert "MTRA" not in entree and "2014-497" not in entree
    assert "recrutement" in entree


def test_resume_prend_l_article_1():
    texte = "Vu la Constitution ;\nArticle 1er : Il est créé un comité national.\nArticle 2 : Le comité comprend ..."
    r = resumer("Décret n° 2010-01/PR portant création d'un comité", texte)
    assert r["essentiel"] == "Il est créé un comité national."
    assert r["titre"] == "Décret portant création d'un comité"


def test_resume_est_tronque():
    r = resumer("Loi", "Article 1er : " + "mot " * 500)
    assert len(r["essentiel"]) <= 352 and r["essentiel"].endswith("…")


def test_titre_de_loi_nettoye():
    assert nettoyer_titre("Loi n° 242/AN/26/9ème L portant approbation") == "Loi portant approbation"


def test_informations_cles():
    infos = extraire_infos("Décret n° 2026-240/PR/MI portant modification du décret n° 2017-053/PR/MID sur le passeport",
                           "Article 1er : ...\nFait à Djibouti, le 15 Décembre 2026.")
    assert infos["numero"] == "2026-240/PR/MI"
    assert infos["date_signature"] == "2026-12-15"
    assert infos["modifie"] and "2017-053" in infos["modifie"][0]


def test_correction_des_dates_impossibles():
    assert corriger_annee("1793-01-24T00:00:00", "Arrêté n° 73-135/SG/CG fixant") == 1973
    assert corriger_annee("1849-08-09T00:00:00", "Loi n° 02-178-1911 sur l'état de siège") == 1911
    assert corriger_annee("2026-12-16T14:48:17", "Loi n° 242") == 2026


def test_textes_nominatifs():
    assert est_nominatif("Décret portant nomination du Directeur du Port")
    assert not est_nominatif("Loi portant Code du travail")


def test_html_vers_texte():
    assert html_vers_texte("<p>Article 1&nbsp;: test</p><p>Article 2</p>") == "Article 1 : test\nArticle 2"
