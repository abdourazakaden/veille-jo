"""Boucle de réentraînement du modèle de thème.

1. Rassemble les nouvelles étiquettes :
   - corrections des utilisateurs (bouton « Thème incorrect ? » du site), dans la base locale
     et, avec --en-ligne, celles du site en ligne (route /api/retours) ;
   - annotations manuelles de donnees/a_annoter.csv (colonne theme_vrai remplie).
2. Entraîne une nouvelle version avec les MÊMES réglages que la version en production
   et le MÊME découpage entraînement / test que le notebook 03 (graine 42).
3. Compare les deux versions sur le même jeu de test (étiquettes corrigées).
4. Promeut la nouvelle version seulement si elle n'est pas moins bonne (F1 macro),
   et garde la trace de chaque essai dans modeles/registre.json.

Usage :
  python -m scripts.reentrainer               # corrections locales + annotations
  python -m scripts.reentrainer --en-ligne    # + corrections du site en ligne (VEILLE_JO_TOKEN_ADMIN requis)
  python -m scripts.reentrainer --revenir theme_v1   # retour arrière vers une version précédente

Après une promotion : git add modeles && git commit && git push. La CI rejoue le test de non-régression,
puis Render déploie la nouvelle version.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime

import joblib
import pandas as pd
import requests
from sklearn.base import clone
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split

from veille_jo import bd, config
from veille_jo.traitement import PREPARATION, THEMES, preparer

GRAINE = 42
TOLERANCE = 0.005           # la nouvelle version peut perdre au plus 0,5 point de F1 macro (bruit)
URL_EN_LIGNE = os.getenv("URL_VEILLE_JO", "https://veille-jo.onrender.com")
REGISTRE = config.DOSSIER_MODELES / "registre.json"
PRODUCTION = config.DOSSIER_MODELES / "PRODUCTION"


def lire_registre():
    return json.loads(REGISTRE.read_text(encoding="utf-8")) if REGISTRE.exists() else []


def ecrire_registre(entrees):
    REGISTRE.write_text(json.dumps(entrees, ensure_ascii=False, indent=2), encoding="utf-8")


def nouvelles_etiquettes(con, en_ligne):
    """Dictionnaire texte_id -> thème corrigé (la correction la plus récente l'emporte)."""
    sources = []
    locales = pd.read_sql("SELECT texte_id, theme_propose AS theme, cree_le FROM retours", con)
    sources.append(locales.assign(source="retour_local"))
    if en_ligne:
        r = requests.get(f"{URL_EN_LIGNE}/api/retours", timeout=120,
                         headers={"X-Token": os.environ["VEILLE_JO_TOKEN_ADMIN"]})
        r.raise_for_status()
        sources.append(pd.DataFrame(r.json(), columns=["texte_id", "theme_predit", "theme_propose", "cree_le"])
                       .rename(columns={"theme_propose": "theme"}).assign(source="retour_en_ligne"))
    chemin = config.CHEMIN_BD.parent / "a_annoter.csv"
    if chemin.exists():
        ann = pd.read_csv(chemin, dtype=str, encoding="utf-8-sig")
        ann = ann[ann.theme_vrai.fillna("").str.strip() != ""]
        sources.append(pd.DataFrame({"texte_id": ann.id.astype(int), "theme": ann.theme_vrai.str.strip(),
                                     "cree_le": "annotation", "source": "annotation"}))
    tout = pd.concat(sources, ignore_index=True)
    inconnus = tout[~tout.theme.isin(THEMES)]
    if len(inconnus):
        print(f"  {len(inconnus)} étiquette(s) ignorée(s), thème inconnu : {sorted(inconnus.theme.unique())}")
    tout = tout[tout.theme.isin(THEMES)].drop_duplicates("texte_id", keep="last")
    print(f"  Nouvelles étiquettes : {len(tout)} ({tout.source.value_counts().to_dict()})")
    return dict(zip(tout.texte_id.astype(int), tout.theme)), tout.source.value_counts().to_dict()


def evaluer(modele, X, y, seuil):
    proba = modele.predict_proba(X)
    pred = modele.classes_[proba.argmax(axis=1)]
    return {"accuracy": round(float(accuracy_score(y, pred)), 4),
            "f1_macro": round(float(f1_score(y, pred, labels=THEMES, average="macro", zero_division=0)), 4),
            "confiance_moyenne": round(float(proba.max(axis=1).mean()), 4),
            "part_incertains": round(float((proba.max(axis=1) < seuil).mean()), 4)}


ECHANTILLON_CI = config.RACINE / "tests" / "donnees" / "echantillon_test.csv"


def score_echantillon_ci(modele, version_preparation):
    """F1 macro sur l'échantillon de 500 textes de l'intégration continue, noté dans la fiche :
    la CI vérifie ensuite que le modèle déployé retrouve exactement ce score (fichier intact, bonne préparation)."""
    if not ECHANTILLON_CI.exists():
        return None
    ech = pd.read_csv(ECHANTILLON_CI).fillna({"contenu_texte": ""})
    pred = modele.predict([preparer(t, x, version=version_preparation) for t, x in zip(ech.titre, ech.contenu_texte)])
    return round(float(f1_score(ech.theme, pred, labels=THEMES, average="macro", zero_division=0)), 4)


def reentrainer(en_ligne, forcer):
    actuelle = config.VERSION_MODELE
    ancien = joblib.load(config.DOSSIER_MODELES / f"{actuelle}.joblib")
    fiche = json.loads((config.DOSSIER_MODELES / f"{actuelle}.json").read_text(encoding="utf-8"))
    print(f"Version en production : {actuelle} (F1 macro {fiche['metriques_test']['f1_macro']})")

    with bd.ouvrir() as con:
        corrections, sources = nouvelles_etiquettes(con, en_ligne)
        if not corrections and not forcer:
            print("Aucune nouvelle étiquette : rien à réentraîner.")
            return
        df = pd.read_sql("SELECT id, titre, contenu_texte, theme_site FROM textes_propres WHERE utilisable = 1", con)

    # Même découpage que le notebook 03 (étiquettes d'origine), pour comparer sur le même jeu de test
    etiq = df[df.theme_site.isin(THEMES)]
    train, test = train_test_split(etiq, test_size=0.2, stratify=etiq.theme_site, random_state=GRAINE)
    train, test = train.copy(), test.copy()
    for part in (train, test):                      # une correction humaine remplace l'étiquette déduite
        part["theme"] = [corrections.get(i, t) for i, t in zip(part.id, part.theme_site)]
    modifies = int((train.theme != train.theme_site).sum() + (test.theme != test.theme_site).sum())
    # Textes corrigés qui n'avaient pas d'étiquette (« À prédire ») : ajoutés à l'entraînement
    deja = set(etiq.id)
    ajouts = df[df.id.isin([i for i in corrections if i not in deja])].copy()
    ajouts["theme"] = ajouts.id.map(corrections)
    train = pd.concat([train, ajouts], ignore_index=True)
    print(f"  Entraînement : {len(train)} textes ({len(ajouts)} ajoutés), test : {len(test)} textes, "
          f"{modifies} étiquette(s) corrigée(s)")

    # Chaque version est évaluée avec SA préparation (celle de son entraînement) : comparaison juste
    prep_ancien = fiche.get("preparation", 1)
    X_train = [preparer(t, x, version=PREPARATION) for t, x in zip(train.titre, train.contenu_texte)]
    X_test = [preparer(t, x, version=PREPARATION) for t, x in zip(test.titre, test.contenu_texte)]
    X_test_ancien = [preparer(t, x, version=prep_ancien) for t, x in zip(test.titre, test.contenu_texte)]
    t0 = time.perf_counter()
    nouveau = clone(ancien).fit(X_train, train.theme)          # mêmes réglages que la version en production
    duree = time.perf_counter() - t0

    seuil = fiche["seuil_confiance"]
    m_ancien = evaluer(ancien, X_test_ancien, test.theme, seuil)
    m_nouveau = evaluer(nouveau, X_test, test.theme, seuil)
    print(f"  {actuelle:<10} : accuracy {m_ancien['accuracy']}  F1 macro {m_ancien['f1_macro']}  "
          f"(préparation v{prep_ancien})")
    numero = max([int(e["version"].split("_v")[1]) for e in lire_registre()] + [int(actuelle.split("_v")[1])]) + 1
    version = f"theme_v{numero}"
    print(f"  {version:<10} : accuracy {m_nouveau['accuracy']}  F1 macro {m_nouveau['f1_macro']}  "
          f"(préparation v{PREPARATION}, entraîné en {duree:.0f} s)")

    promue = m_nouveau["f1_macro"] >= m_ancien["f1_macro"] - TOLERANCE
    entree = {"version": version, "parent": actuelle, "date": datetime.now().isoformat(timespec="seconds"),
              "nouvelles_etiquettes": len(corrections), "sources": sources,
              "preparation": {"parent": prep_ancien, "candidat": PREPARATION},
              "metriques_test": {"parent": m_ancien, "candidat": m_nouveau},
              "decision": "promue" if promue else "refusée (F1 macro en baisse)"}
    ecrire_registre(lire_registre() + [entree])

    if not promue:
        print(f"Décision : {version} REFUSÉE, {actuelle} reste en production.")
        return
    joblib.dump(nouveau, config.DOSSIER_MODELES / f"{version}.joblib", compress=3)
    nouvelle_fiche = {**{k: v for k, v in fiche.items() if k != "comparaison"},
                      "version": version, "parent": actuelle, "cree_le": entree["date"], "preparation": PREPARATION,
                      "donnees": {"entrainement": len(train), "test": len(test), "graine": GRAINE,
                                  "nouvelles_etiquettes": len(corrections)},
                      "metriques_test": {"accuracy": m_nouveau["accuracy"], "f1_macro": m_nouveau["f1_macro"]},
                      "f1_macro_echantillon_ci": score_echantillon_ci(nouveau, PREPARATION),
                      "confiance_moyenne_test": m_nouveau["confiance_moyenne"]}
    (config.DOSSIER_MODELES / f"{version}.json").write_text(
        json.dumps(nouvelle_fiche, ensure_ascii=False, indent=2), encoding="utf-8")
    PRODUCTION.write_text(version + "\n", encoding="utf-8")
    print(f"Décision : {version} PROMUE en production (modeles/PRODUCTION).")
    print("Pour la déployer : git add modeles && git commit -m \"Modèle " + version + "\" && git push")


def revenir(version):
    if not (config.DOSSIER_MODELES / f"{version}.joblib").exists():
        sys.exit(f"Version introuvable : modeles/{version}.joblib")
    PRODUCTION.write_text(version + "\n", encoding="utf-8")
    ecrire_registre(lire_registre() + [{"version": version, "date": datetime.now().isoformat(timespec="seconds"),
                                        "decision": "retour arrière"}])
    print(f"Retour arrière : {version} est de nouveau en production. Pousser sur GitHub pour déployer.")


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--en-ligne", action="store_true", help="récupérer aussi les corrections du site en ligne")
    a.add_argument("--forcer", action="store_true", help="réentraîner même sans nouvelle étiquette")
    a.add_argument("--revenir", metavar="VERSION", help="remettre une version précédente en production")
    args = a.parse_args()
    revenir(args.revenir) if args.revenir else reentrainer(args.en_ligne, args.forcer)
