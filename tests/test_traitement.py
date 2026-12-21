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


def test_la_preparation_ne_coupe_plus_les_mots():
    """Défaut de theme_v1 : le « no » au milieu des mots était pris pour un numéro (« Economie » -> « Eco »)."""
    entree = preparer("Décret N°2025/071/PR/MI pourvoyant l'intérim du Ministre de l'Economie et de l'Innovation",
                      "Article 1er : renouvellement des membres nommés le 3 novembre, no 45 du registre.")
    for mot in ["Economie", "Innovation", "renouvellement", "nommés", "novembre"]:
        assert mot in entree
    assert "2025/071" not in entree and "MI" not in entree.split() and "45" not in entree


def test_la_preparation_v1_reste_celle_de_theme_v1():
    """Pour un retour arrière vers theme_v1, son ancienne préparation doit rester identique."""
    assert "l'Eco et" in preparer("Ministre de l'Economie et des Finances", "", version=1)


def test_resume_prend_l_article_1():
    texte = "Vu la Constitution ;\nArticle 1er : Il est créé un comité national.\nArticle 2 : Le comité comprend ..."
    r = resumer("Décret n° 2010-01/PR portant création d'un comité", texte)
    assert r["essentiel"] == "Il est créé un comité national."
    assert r["titre"] == "Décret portant création d'un comité"


def test_resume_est_tronque():
    r = resumer("Loi", "Article 1er : " + "mot " * 500)
    assert len(r["essentiel"]) <= 352 and r["essentiel"].endswith("…")


def test_resume_d_un_texte_modificatif():
    """« AU LIEU DE : … LIRE : » : le résumé montre la nouvelle version, pas l'ancienne (texte n° 272134)."""
    texte = ("Article 1er : Les dispositions de l'article 3 du Décret n°2017-053/PR/MID sont modifiées comme suit :\n"
             "AU LIEU DE :\nArticle 3 : valable pour une durée de 5 ans.\n"
             "LIRE :\nArticle 3 : La durée de validité du passeport est fixée à dix (10) ans.\n"
             "Article 2 : Toutes les autres dispositions demeurent inchangées.")
    essentiel = resumer("Décret n° 2026-240/PR/MI portant modification", texte)["essentiel"]
    assert "dix (10) ans" in essentiel
    assert "AU LIEU DE" not in essentiel and "5 ans" not in essentiel and "inchangées" not in essentiel


def test_titre_de_loi_nettoye():
    assert nettoyer_titre("Loi n° 242/AN/26/9ème L portant approbation") == "Loi portant approbation"


def test_titre_sans_numero_garde_ses_mots():
    assert nettoyer_titre("Arrêté nommant les membres du jury") == "Arrêté nommant les membres du jury"
    assert nettoyer_titre("Arrête N°2025/071/PR/MI portant nomination") == "Arrête portant nomination"


def test_numero_en_majuscules_et_titre_sans_numero():
    assert extraire_infos("Arrête N°2025/071/PR/MI portant nomination des membres", "")["numero"] == "2025/071/PR/MI"
    assert extraire_infos("Décision n° ‘70-824/SG/FP portant nomination", "")["numero"] == "70-824/SG/FP"
    assert extraire_infos("Arrêté n° «n°598 approuvant l'adjudication", "")["numero"] == "598"
    assert extraire_infos("Décret no 45 fixant", "")["numero"] == "45"
    assert extraire_infos("Décret portant nomination du Directeur de l'Economie", "")["numero"] is None
    assert extraire_infos("Décret n° 2024-1/PR modifiant le décret nommant les membres", "")["modifie"] == []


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


def test_article_10_n_est_pas_l_article_1er():
    texte = ("Les délais peuvent être dépassés sur autorisation du juge, conformément à l'article 152 du Code.\n"
             "Article 10 : La procédure est gratuite devant la juridiction.")
    r = resumer("Loi portant code de procédure", texte)["essentiel"]
    assert not r.startswith(("0 :", "52 "))
    assert r.startswith("Les délais peuvent être dépassés")      # pas d'article 1er : début du texte
    assert resumer("Décret", "Article 1er : Le décret entre en vigueur.\nArticle 10 : Fin.")["essentiel"] \
        == "Le décret entre en vigueur."


def test_article_ler_erreur_de_numerisation():
    texte = "Article ler : Il est créé une Cour suprême dont le siège est fixé dans la capitale.\nArticle 2 : Fin."
    assert resumer("Loi portant création de la Cour suprême", texte)["essentiel"] == \
        "Il est créé une Cour suprême dont le siège est fixé dans la capitale."


def test_article_en_chiffres_romains():
    texte = ("Article I : Est approuvé le budget prévisionnel de l'exercice 2018 de la CAMME.\n"
             "Article II : Ce budget s'élève à 1 712 945 482 FDJ.")
    assert resumer("Arrêté approuvant le budget", texte)["essentiel"] == \
        "Est approuvé le budget prévisionnel de l'exercice 2018 de la CAMME."
    # « Article indique » n'est pas un article I
    assert resumer("Décret", "L'article indique la règle.\nArticle 2 : Fin.")["essentiel"].startswith("L'article indique")


def test_intertitre_de_l_article_1er_retire():
    corps = "Le présent décret attribue une dotation au Fonds de Développement Économique de Djibouti."
    for debut in ("Article 1 : Objet\n", "Article 1er : OBJET.\n", "Article 1er : Dispositions générales ",
                  "Article premier – Définitions :\n", "Article 1er : — Objet du protocole d'accord\n",
                  "Article 1er : Création du Comité de Pilotage\n", "Article 1er : Champ d'application ",
                  "Article 1er : Objet et dénomination "):
        assert resumer("Décret", debut + corps + "\nArticle 2 : Fin.")["essentiel"] == corps, debut
    # intertitre repris dans la phrase qui suit
    texte = "Article 1er : PREMIER MINISTRE\nLe Premier Ministre assure la coordination.\nArticle 2 : Fin."
    assert resumer("Décret", texte)["essentiel"] == "Le Premier Ministre assure la coordination."
    # sans article 1er, deux intertitres de suite
    texte = "ARRETE\nDéfinitions :\nPour l'application du présent arrêté, la ville comprend la zone urbaine."
    assert resumer("Arrêté", texte)["essentiel"] == "Pour l'application du présent arrêté, la ville comprend la zone urbaine."


def test_phrase_qui_commence_comme_un_intertitre_gardee():
    for corps in ("Création au sein du Ministère de la Santé\nd'une direction de la prévention.",   # ligne coupée
                  "Objet du présent décret : fixer les tarifs.",                                   # suite en minuscule
                  "Création d'un comité de suivi.",                                               # rien après
                  "Organisation Mondiale de la Santé : la République adhère à sa constitution.",
                  "Sont nommés membres du conseil les personnes suivantes."):
        attendu = " ".join(corps.split())
        assert resumer("Décret", "Article 1er : " + corps + "\nArticle 2 : Fin.")["essentiel"] == attendu, corps
