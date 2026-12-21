"""Démonstration de bout en bout sur le service en ligne : collecte → classement → résumé → alerte Telegram.

Usage : python -m scripts.demo_bout_en_bout [texte_id]
Le mot de passe administrateur est demandé sans s'afficher à l'écran (ou lu dans VEILLE_JO_TOKEN_ADMIN).
Le service oublie le texte, le retélécharge sur journalofficiel.dj, le classe, le résume et l'annonce dans la chaîne.
"""
import getpass
import os
import sys
import time

import requests

URL = os.getenv("URL_VEILLE_JO", "https://veille-jo.onrender.com")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    texte_id = sys.argv[1] if len(sys.argv) > 1 else None
    jeton = os.getenv("VEILLE_JO_TOKEN_ADMIN") or getpass.getpass("Mot de passe administrateur : ")

    print("Réveil du service en ligne…")
    requests.get(f"{URL}/api/sante", timeout=180)
    debut = time.perf_counter()
    r = requests.post(f"{URL}/api/alertes/test-complet", params={"texte_id": texte_id} if texte_id else None,
                      headers={"X-Token": jeton}, timeout=300)
    if not r.ok:
        try:
            detail = r.json().get("detail")
        except ValueError:
            detail = r.text[:200]
        print(f"Échec (HTTP {r.status_code}) : {detail}")
        sys.exit(1)

    d = r.json()
    c, a = d["2_classement"], d["4_alerte"]
    print(f"\nTexte {d['texte_id']} : {d['titre']}\n{d['lien_officiel']}\n")
    print(f"1. Collecte   : {d['1_collecte']['statut']} — texte retéléchargé sur journalofficiel.dj")
    print(f"2. Classement : {c['type']} · {c['theme']} (confiance {c['confiance']:.0%}, modèle {c['modele']})")
    print(f"3. Résumé     : {d['3_resume']}")
    print(f"4. Alerte     : {a['messages_envoyes']} message(s) publié(s) dans {a['canal']}"
          + (f" ({a['remarque']})" if a["remarque"] else ""))
    print(f"\nChaîne complète en {time.perf_counter() - debut:.1f} s")


if __name__ == "__main__":
    main()
