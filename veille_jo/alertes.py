"""Envoi des alertes Telegram aux abonnés d'un thème."""
import html
import logging
import time

import requests

from . import config

log = logging.getLogger("veille_jo.alertes")


def formater(t):
    """Message Telegram (HTML) pour un texte."""
    return (f"📜 <b>{html.escape(t['type_texte'])}</b> · {html.escape(t['theme'])}\n"
            f"{html.escape(t['resume_titre'] or '')}\n\n"
            f"<i>{html.escape((t['resume'] or '')[:350])}</i>\n\n"
            f"🔗 <a href=\"{html.escape(t['lien'] or '')}\">Texte officiel</a>\n"
            f"<span class=\"tg-spoiler\">Résumé automatique : seul le texte du Journal officiel fait foi.</span>")


def envoyer(chat_id, message):
    if not config.TELEGRAM_TOKEN:
        log.info("[sans jeton Telegram] message pour %s non envoyé", chat_id)
        return False
    r = requests.post(f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage",
                      json={"chat_id": chat_id, "text": message, "parse_mode": "HTML",
                            "disable_web_page_preview": True}, timeout=30)
    if r.status_code != 200:
        log.warning("échec d'envoi à %s : %s", chat_id, r.text[:200])
    return r.status_code == 200


def envoyer_alertes(con, ids):
    """Envoie les textes nouveaux (non nominatifs) aux abonnés de leur thème. Renvoie le nombre de messages."""
    if not ids:
        return 0
    marque = ",".join("?" * len(ids))
    textes = con.execute(f"""SELECT t.id, t.lien, p.type_texte, p.theme, p.resume_titre, p.resume
                             FROM textes t JOIN predictions p ON p.texte_id = t.id
                             WHERE t.id IN ({marque}) AND p.notifie = 0 AND p.nominatif = 0""", ids).fetchall()
    envoyes = 0
    for t in textes:
        abonnes = [r[0] for r in con.execute("SELECT chat_id FROM abonnes WHERE theme = ?", (t["theme"],))]
        for chat_id in abonnes:
            envoyes += envoyer(chat_id, formater(t))
            time.sleep(0.05)                      # limite de Telegram : environ 30 messages par seconde
    con.execute(f"UPDATE predictions SET notifie = 1 WHERE texte_id IN ({marque})", ids)
    con.commit()
    log.info("%s alerte(s) envoyée(s) pour %s texte(s)", envoyes, len(textes))
    return envoyes
