"""Collecte des nouveaux textes sur l'API du Journal officiel (code du notebook 01)."""
import html
import json
import logging
import time

import requests

from . import config
from .traitement import html_vers_texte

log = logging.getLogger("veille_jo.collecte")

_session = requests.Session()
_session.headers["User-Agent"] = config.USER_AGENT


def appeler(params, essais=5):
    for essai in range(1, essais + 1):
        try:
            r = _session.get(f"{config.URL_API}/{config.TYPE_TEXTE}", params=params, timeout=60)
            if r.status_code == 200:
                return r
            if r.status_code == 400 and "rest_post_invalid_page_number" in r.text:
                return None
            log.warning("statut %s, essai %s/%s", r.status_code, essai, essais)
        except requests.RequestException as e:
            log.warning("erreur réseau %s, essai %s/%s", e, essai, essais)
        time.sleep(config.PAUSE_SECONDES * 5 * essai)
    raise RuntimeError(f"Échec de l'appel à l'API après {essais} essais")


def vers_ligne(t):
    return (t["id"], t["date"], t["modified"], t["link"],
            html.unescape(t["title"]["rendered"]).strip(),
            t["content"]["rendered"], html_vers_texte(t["content"]["rendered"]),
            json.dumps(t.get("nature-dun-texte", [])), json.dumps(t.get("institution", [])))


def enregistrer(con, textes):
    con.executemany("""INSERT OR REPLACE INTO textes
        (id, date_pub, date_modif, lien, titre, contenu_html, contenu_texte, nature_ids, institution_ids)
        VALUES (?,?,?,?,?,?,?,?,?)""", [vers_ligne(t) for t in textes])
    con.commit()


def collecter_nouveaux(con, max_pages=20):
    """Récupère les textes absents de la base, du plus récent au plus ancien. Renvoie leurs identifiants."""
    connus = {r[0] for r in con.execute("SELECT id FROM textes")}
    nouveaux = []
    for page in range(1, max_pages + 1):
        r = appeler({"per_page": config.PAR_PAGE, "page": page, "orderby": "date", "order": "desc",
                     "_fields": config.CHAMPS})
        if r is None:
            break
        lot = [t for t in r.json() if t["id"] not in connus]
        nouveaux += lot
        if len(lot) < len(r.json()):
            break
        time.sleep(config.PAUSE_SECONDES)
    if nouveaux:
        enregistrer(con, nouveaux)
    return [t["id"] for t in nouveaux]
