"""Bot Telegram de Veille JO.

Commandes : /start  /themes  /abonnements  /derniers  /chercher <mots>  /aide
Lancer : python -m bot.bot   (variable d'environnement TELEGRAM_TOKEN obligatoire)
Les alertes de tous les thèmes sont aussi publiées dans la chaîne TELEGRAM_CANAL (veille_jo/alertes.py).
"""
import html
import logging

import requests
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

from veille_jo import abonnes_hf, bd, config
from veille_jo.alertes import formater
from veille_jo.traitement import THEMES

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)

CHAINE = (f"📢 <b>Chaîne {config.TELEGRAM_CANAL}</b> : chaque nouveau texte y est publié, avec un mot-clé par thème "
          "(#Finances, #Santé…) pour filtrer. Rejoignez-la : elle garde tous les textes, même quand notre "
          "serveur redémarre.\n\n"
          if config.TELEGRAM_CANAL.startswith("@") else "")
AIDE = ("<b>Veille JO</b> vous prévient quand un nouveau texte du Journal officiel de Djibouti concerne "
        "un thème qui vous intéresse.\n\n" + CHAINE +
        "/themes – choisir vos thèmes\n/abonnements – voir vos thèmes\n"
        "/derniers – les 5 derniers textes de vos thèmes\n/chercher mots – chercher dans les titres\n"
        "/aide – cette aide\n\n<i>Service non officiel : seul le texte du Journal officiel fait foi.</i>")


def themes_de(chat_id):
    with bd.ouvrir() as con:
        return {r[0] for r in con.execute("SELECT theme FROM abonnes WHERE chat_id = ?", (chat_id,))}


def clavier(chat_id):
    abonnes = themes_de(chat_id)
    boutons = [[InlineKeyboardButton(("✅ " if t in abonnes else "▫️ ") + t, callback_data=f"t:{i}")]
               for i, t in enumerate(THEMES)]
    return InlineKeyboardMarkup(boutons)


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(AIDE, parse_mode=ParseMode.HTML)
    await update.message.reply_text("Choisissez vos thèmes :", reply_markup=clavier(update.effective_chat.id))


async def aide(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(AIDE, parse_mode=ParseMode.HTML)


async def themes(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Touchez un thème pour vous abonner ou vous désabonner :",
                                    reply_markup=clavier(update.effective_chat.id))


async def basculer(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    theme = THEMES[int(q.data.split(":")[1])]
    chat_id = q.message.chat.id
    with bd.ouvrir() as con:
        if con.execute("SELECT 1 FROM abonnes WHERE chat_id=? AND theme=?", (chat_id, theme)).fetchone():
            con.execute("DELETE FROM abonnes WHERE chat_id=? AND theme=?", (chat_id, theme))
            msg = f"Désabonné : {theme}"
        else:
            con.execute("INSERT INTO abonnes (chat_id, theme) VALUES (?, ?)", (chat_id, theme))
            msg = f"Abonné : {theme}"
    abonnes_hf.sauvegarder()             # en ligne : survit aux redémarrages du service gratuit
    await q.answer(msg)
    await q.edit_message_reply_markup(reply_markup=clavier(chat_id))


async def abonnements(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    t = sorted(themes_de(update.effective_chat.id))
    texte = "Vos thèmes :\n" + "\n".join(f"• {x}" for x in t) if t else "Aucun thème. Utilisez /themes."
    await update.message.reply_text(texte)


def api_textes(**params):
    r = requests.get(f"{config.URL_API_INTERNE}/textes", params=params, timeout=30)
    r.raise_for_status()
    return r.json()["textes"]


async def derniers(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    t = sorted(themes_de(update.effective_chat.id))
    if not t:
        await update.message.reply_text("Choisissez d'abord vos thèmes avec /themes.")
        return
    vus = []
    for theme in t:
        vus += api_textes(theme=theme, limite=5)
    vus = sorted(vus, key=lambda x: (x["date_pub"], x["id"]), reverse=True)[:5]
    for x in vus:
        await update.message.reply_text(formater(x), parse_mode=ParseMode.HTML, disable_web_page_preview=True)


async def chercher(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    mots = " ".join(ctx.args)
    if not mots:
        await update.message.reply_text("Exemple : /chercher port Doraleh")
        return
    res = api_textes(q=mots, limite=5)
    if not res:
        await update.message.reply_text("Aucun texte trouvé.")
    for x in res:
        await update.message.reply_text(formater(x), parse_mode=ParseMode.HTML, disable_web_page_preview=True)


def main():
    if not config.TELEGRAM_TOKEN:
        raise SystemExit("Variable TELEGRAM_TOKEN manquante (jeton donné par @BotFather).")
    app = Application.builder().token(config.TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("aide", aide))
    app.add_handler(CommandHandler("themes", themes))
    app.add_handler(CommandHandler("abonnements", abonnements))
    app.add_handler(CommandHandler("derniers", derniers))
    app.add_handler(CommandHandler("chercher", chercher))
    app.add_handler(CallbackQueryHandler(basculer, pattern=r"^t:\d+$"))
    app.run_polling()


if __name__ == "__main__":
    main()
