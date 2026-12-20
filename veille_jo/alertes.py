"""Alertes Telegram : publication de chaque nouveau texte dans la chaîne publique et chez les abonnés de son thème."""
import html
import logging
import re
import time
from datetime import timedelta, timezone

import requests

from . import config

log = logging.getLogger("veille_jo.alertes")

PAUSE_CANAL = 3.1          # Telegram accepte au plus 20 messages par minute dans une même chaîne
PAUSE_ABONNES = 0.05       # et environ 30 messages par seconde au total
HEURE_DJIBOUTI = timezone(timedelta(hours=3))   # heure des dates du site (UTC+3, sans heure d'été)
REQUETE = """SELECT t.id, t.lien, t.date_pub, p.type_texte, p.theme, p.resume_titre, p.resume, p.nominatif
             FROM textes t JOIN predictions p ON p.texte_id = t.id"""


def formater(t):
    """Message Telegram (HTML) pour un texte."""
    return (f"📜 <b>{html.escape(t['type_texte'])}</b> · {html.escape(t['theme'])}\n"
            f"{html.escape(t['resume_titre'] or '')}\n\n"
            f"<i>{html.escape((t['resume'] or '')[:350])}</i>\n\n"
            f"🔗 <a href=\"{html.escape(t['lien'] or '')}\">Texte officiel</a>\n"
            f"<span class=\"tg-spoiler\">Résumé automatique : seul le texte du Journal officiel fait foi.</span>")


def mot_cle(libelle):
    """Mot-clé Telegram : « Finances, budget et économie » → #Finances, « Arrêté de Promulgation » → #ArrêtéDePromulgation.
    Dans la chaîne, toucher un mot-clé affiche tous les textes du même thème."""
    tete = re.split(r",| et ", libelle)[0]
    return "#" + "".join(m[:1].upper() + m[1:].lower() for m in re.findall(r"\w+", tete))


def message_canal(t):
    """Message publié dans la chaîne : celui des abonnés, suivi des mots-clés du thème et du type."""
    return f"{formater(t)}\n{mot_cle(t['theme'])} {mot_cle(t['type_texte'])}"


def _json(r):
    try:
        return r.json()
    except ValueError:
        return {}


def publier(chat_id, message):
    """Envoie un message à une conversation ou à une chaîne. Renvoie (réussi, explication en cas d'échec)."""
    if not config.TELEGRAM_TOKEN:
        log.info("[sans jeton Telegram] message pour %s non envoyé", chat_id)
        return False, "jeton Telegram absent (TELEGRAM_TOKEN)"
    url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage"
    donnees = {"chat_id": chat_id, "text": message, "parse_mode": "HTML", "disable_web_page_preview": True}
    for essai in range(2):
        try:
            r = requests.post(url, json=donnees, timeout=30)
        except requests.RequestException as e:   # le texte de l'erreur contient l'adresse, donc le jeton : on le tait
            log.warning("échec d'envoi à %s : erreur réseau (%s)", chat_id, type(e).__name__)
            return False, f"erreur réseau ({type(e).__name__})"
        if r.status_code == 429 and essai == 0:   # trop de messages : Telegram indique combien de secondes attendre
            time.sleep(_json(r).get("parameters", {}).get("retry_after", 5) + 1)
            continue
        break
    if r.status_code == 200:
        return True, ""
    raison = _json(r).get("description", f"statut {r.status_code}")
    log.warning("échec d'envoi à %s : %s", chat_id, raison)
    return False, raison


def publies_depuis(con, depuis):
    """Identifiants des textes mis en ligne sur le site depuis `depuis` (datetime ; sans fuseau = heure de Djibouti)."""
    if depuis.tzinfo is not None:
        depuis = depuis.astimezone(HEURE_DJIBOUTI).replace(tzinfo=None)
    return [r[0] for r in con.execute("SELECT id FROM textes WHERE date_pub >= ?",
                                      (depuis.isoformat(timespec="seconds"),))]


def envoyer_alertes(con, ids):
    """Publie les textes donnés (non nominatifs, pas encore signalés) dans la chaîne et chez les abonnés de leur
    thème, du plus ancien au plus récent. Au-delà de MAX_ALERTES textes, un seul message renvoie vers le site.
    Renvoie le nombre de messages envoyés."""
    if not ids:
        return 0
    marque = ",".join("?" * len(ids))
    textes = con.execute(f"""{REQUETE} WHERE t.id IN ({marque}) AND p.notifie = 0 AND p.nominatif = 0
                             ORDER BY t.date_pub DESC, t.id DESC""", ids).fetchall()
    retenus, reste = textes[:config.MAX_ALERTES][::-1], len(textes) - config.MAX_ALERTES
    envoyes = 0
    for t in retenus:
        if config.TELEGRAM_CANAL:
            envoyes += publier(config.TELEGRAM_CANAL, message_canal(t))[0]
            time.sleep(PAUSE_CANAL)
        for chat_id in [r[0] for r in con.execute("SELECT chat_id FROM abonnes WHERE theme = ?", (t["theme"],))]:
            envoyes += publier(chat_id, formater(t))[0]
            time.sleep(PAUSE_ABONNES)
    if reste > 0 and config.TELEGRAM_CANAL:
        envoyes += publier(config.TELEGRAM_CANAL,
                           f"➕ … et {reste} autre(s) texte(s) réglementaire(s) publié(s), à lire sur le site : "
                           f"<a href=\"{html.escape(config.URL_SITE)}\">Veille JO</a>")[0]
    con.execute(f"UPDATE predictions SET notifie = 1 WHERE texte_id IN ({marque})", ids)
    con.commit()
    log.info("%s message(s) envoyé(s) pour %s texte(s) à signaler", envoyes, len(textes))
    return envoyes
