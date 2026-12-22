"""Sauvegarde des abonnements du bot dans un dépôt de données Hugging Face PRIVÉ.

En ligne, le disque du service gratuit est effacé à chaque redémarrage : sans sauvegarde, les abonnements pris dans
le bot seraient perdus et les abonnés ne recevraient rien. Le service relit donc le fichier au démarrage
(en_ligne/demarrer.sh) et le réécrit à chaque abonnement ou désabonnement (bot/bot.py).

Le dépôt est privé : les identifiants Telegram des abonnés ne sont pas publiés avec la base publique.

Variables : VEILLE_JO_DEPOT_ABONNES (ex. Abdourazak56/veille-jo-abonnes) et HF_TOKEN (jeton avec droit d'écriture
sur ce dépôt). Sans elles (version locale), rien ne change : la base locale garde les abonnements.

    python -m veille_jo.abonnes_hf charger      # au démarrage du service en ligne
"""
import base64
import json
import logging
import threading

import requests

from veille_jo import bd, config

FICHIER = "abonnes.json"
HUB = "https://huggingface.co"
log = logging.getLogger(__name__)
_verrou = threading.Lock()


def actif():
    return bool(config.DEPOT_ABONNES and config.HF_TOKEN)


def _entetes():
    return {"Authorization": f"Bearer {config.HF_TOKEN}"}


def exporter(con):
    return [{"chat_id": r[0], "theme": r[1]}
            for r in con.execute("SELECT chat_id, theme FROM abonnes ORDER BY chat_id, theme")]


def lire_distant():
    r = requests.get(f"{HUB}/datasets/{config.DEPOT_ABONNES}/resolve/main/{FICHIER}", headers=_entetes(), timeout=30)
    if r.status_code == 404:                 # aucun abonnement sauvegardé pour l'instant
        return []
    r.raise_for_status()
    return r.json()


def ecrire_distant(lignes):
    """Remplace le fichier du dépôt (API de commit de Hugging Face, une ligne JSON par élément)."""
    contenu = json.dumps(lignes, ensure_ascii=False).encode("utf-8")
    corps = "\n".join(json.dumps(element) for element in (
        {"key": "header", "value": {"summary": f"Abonnements du bot ({len(lignes)})", "description": ""}},
        {"key": "file", "value": {"content": base64.b64encode(contenu).decode("ascii"), "path": FICHIER,
                                  "encoding": "base64"}}))
    r = requests.post(f"{HUB}/api/datasets/{config.DEPOT_ABONNES}/commit/main", data=corps.encode("utf-8"),
                      headers={**_entetes(), "Content-Type": "application/x-ndjson"}, timeout=60)
    r.raise_for_status()


def charger(con):
    """Recopie les abonnements sauvegardés dans la base locale ; renvoie leur nombre."""
    if not actif():
        return 0
    lignes = lire_distant()
    con.executemany("INSERT OR IGNORE INTO abonnes (chat_id, theme) VALUES (?, ?)",
                    [(int(l["chat_id"]), str(l["theme"])) for l in lignes])
    return len(lignes)


def _sauvegarder_maintenant():
    with _verrou:                            # une écriture à la fois : la dernière part de l'état le plus récent
        try:
            with bd.ouvrir() as con:
                lignes = exporter(con)
            ecrire_distant(lignes)
        except Exception:
            log.exception("sauvegarde des abonnements impossible")


def sauvegarder():
    """Après un abonnement : réécrit le fichier en arrière-plan, pour ne pas ralentir le bot."""
    if actif():
        threading.Thread(target=_sauvegarder_maintenant, daemon=True).start()


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO)
    if sys.argv[1:] == ["charger"]:
        if not actif():
            print("Abonnements : pas de dépôt configuré (VEILLE_JO_DEPOT_ABONNES, HF_TOKEN)")
        else:
            try:
                with bd.ouvrir() as c:
                    print(f"Abonnements rechargés depuis Hugging Face : {charger(c)}")
            except Exception as e:            # le service démarre quand même
                print(f"Abonnements non rechargés : {e}")
