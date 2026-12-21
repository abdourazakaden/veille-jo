"""Tests du résumé extractif CamemBERT, sans télécharger le modèle : un encodeur « sac de mots » le remplace.
La logique testée (découpage, choix des phrases, budget de caractères) est la même qu'avec CamemBERT."""
import re

import numpy as np

from veille_jo.resume_ia import phrases, resumer_camembert
from veille_jo.traitement import resumer

TITRE = "Décret n° 2026-300/PR/MS portant création d'un centre hospitalier régional à Tadjourah"
TEXTE = """Article 1er : Il est créé à Tadjourah un centre hospitalier régional chargé des soins, de la vaccination et de la santé maternelle.
Article 2 : Objet
Le centre hospitalier régional est placé sous la tutelle du Ministère de la Santé et dispose d'un budget annuel de 250 millions FDJ.
Article 3 : Le personnel est recruté selon les règles de la fonction publique en vigueur.
Article 4 : Le présent décret sera publié au Journal officiel de la République de Djibouti.
Fait à Djibouti, le 12 décembre 2026
Le Président de la République, chef du Gouvernement"""


def encodeur_mots(textes):
    """Remplaçant de CamemBERT pour les tests : un vecteur de mots par phrase, normé."""
    mots = [re.findall(r"\w+", t.lower()) for t in textes]
    vocab = {m: i for i, m in enumerate(sorted({m for ms in mots for m in ms}))}
    v = np.zeros((len(textes), len(vocab)))
    for k, ms in enumerate(mots):
        for m in ms:
            v[k, vocab[m]] += 1
    return v / np.linalg.norm(v, axis=1, keepdims=True).clip(1e-9)


def test_decoupage_en_phrases_utiles():
    p = phrases(TEXTE)
    assert len(p) == 3
    assert p[0].startswith("Il est créé à Tadjourah")                  # « Article 1er : » retiré
    assert not any("sera publié" in x for x in p)                     # formule d'exécution
    assert not any("Fait à Djibouti" in x or "Président" in x for x in p)   # signature
    assert "Objet" not in p                                           # intitulé trop court


def test_texte_modificatif_garde_la_nouvelle_version():
    texte = ("Article 1er : L'article 3 du décret susvisé est modifié comme suit : AU LIEU DE : Article 3 : "
             "La durée de validité du passeport est fixée à cinq (5) ans. LIRE : Article 3 : La durée de validité "
             "du passeport ordinaire biométrique est fixée à dix (10) ans.")
    tout = " ".join(phrases(texte))
    assert "dix (10)" in tout and "cinq (5)" not in tout


def test_resume_extractif_et_pertinent():
    r = resumer_camembert(TITRE, TEXTE, encoder=encodeur_mots)
    assert len(r) <= 350
    assert "centre hospitalier régional chargé des soins" in r          # la phrase la plus proche de l'objet
    gardees = [p for p in phrases(TEXTE) if p in r]
    assert " ".join(gardees) == r                                     # uniquement des phrases du texte, dans l'ordre
    assert set(re.findall(r"\d+", r)) <= set(re.findall(r"\d+", TEXTE))   # aucun nombre inventé


def test_budget_de_caracteres():
    r = resumer_camembert(TITRE, TEXTE, max_car=100, encoder=encodeur_mots)
    assert len(r) <= 102 and r.endswith("…")                           # meilleure phrase coupée proprement


def test_phrases_en_double_gardees_une_fois():
    phrase = "Il est créé à Tadjourah un centre hospitalier régional chargé des soins et de la vaccination."
    texte = f"{phrase}\n{phrase}\nLe centre dispose d'un budget annuel voté chaque année par l'Assemblée nationale."
    r = resumer_camembert(TITRE, texte, max_car=500, encoder=encodeur_mots)
    assert r.count(phrase) == 1


def test_texte_trop_court_meme_resultat_que_la_regle():
    texte = "Article 1er : Est nommé directeur de l'hôpital de Tadjourah, Monsieur Ali Hassan Omar."
    assert resumer_camembert(TITRE, texte, encoder=encodeur_mots) == resumer(TITRE, texte)["essentiel"]


def test_une_liste_garde_sa_phrase_d_introduction():
    texte = ("Article 1er : La présente loi a pour objet :\n– D'instituer une autorité indépendante de lutte contre "
             "la corruption ;\n– De prévenir et de réprimer la corruption et les infractions assimilées ;")
    p = phrases(texte)
    assert p[0].startswith("La présente loi a pour objet : – D'instituer une autorité")


def test_seules_les_premieres_phrases_sont_lues():
    texte = "\n".join(f"Article {i} : Disposition numéro {i} relative à l'organisation des services publics." for i in range(1, 101))
    assert len(phrases(texte)) == 40
