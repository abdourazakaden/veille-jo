"""Interface web de Veille JO (Streamlit).

Lancer : streamlit run interface/app.py
"""
import os
import sys
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))     # streamlit ne voit que le dossier interface/
from veille_jo.fichiers import FichierIllisible, lire_fichier       # noqa: E402

API = os.getenv("VEILLE_JO_URL_API_INTERNE", "http://localhost:8000")
THEMES = [
    "Affaires étrangères", "Commerce, industrie et investissement", "Communication, culture, jeunesse et sports",
    "Finances, budget et économie", "Fonction publique et administration", "Habitat, urbanisme et logement",
    "Intérieur, défense et sécurité", "Justice et affaires religieuses", "Port, transports et infrastructures",
    "Santé et affaires sociales", "Travail, emploi et protection sociale", "Éducation et enseignement supérieur",
    "Énergie, eau, agriculture et environnement",
]
TYPES = ["Loi", "Décret", "Arrêté", "Décision", "DELIBERATION", "Circulaire", "Ordonnance", "Loi de finances"]

st.set_page_config(page_title="Veille JO", page_icon="📜", layout="wide")


def api_get(chemin, **params):
    r = requests.get(f"{API}{chemin}", params={k: v for k, v in params.items() if v not in (None, "")}, timeout=30)
    r.raise_for_status()
    return r.json()


@st.cache_data(max_entries=5, show_spinner="Lecture du fichier…")
def lire_fichier_depose(nom, donnees):
    return lire_fichier(nom, donnees)


def carte(t, cle):
    conf = t["confiance"] or 0
    badge = "🟢" if conf >= 0.7 else ("🟡" if conf >= 0.35 else "⚪")
    with st.container(border=True):
        st.markdown(f"**{t['type_texte']}** · {t['theme']} {badge} <span style='color:gray'>"
                    f"({conf:.0%}) · {t['annee']} · n° {t['numero'] or '—'}</span>", unsafe_allow_html=True)
        st.markdown(f"#### {t['resume_titre']}")
        st.write(t["resume"])
        c1, c2, c3 = st.columns([1, 1, 1])
        c1.link_button("🔗 Texte officiel", t["lien"] or "https://www.journalofficiel.dj")
        if RESUME_IA and c3.button("🤖 Résumé CamemBERT", key=f"r{cle}"):
            r = requests.get(f"{API}/textes/{t['id']}/resume-ia", timeout=90)
            st.info(f"**Résumé CamemBERT** (phrases choisies dans le texte) : {r.json()['resume_ia']}"
                    if r.ok else "Le service de résumé CamemBERT ne répond pas.")
        with c2.popover("Thème incorrect ?"):
            choix = st.selectbox("Bon thème", THEMES, key=f"s{cle}")
            if st.button("Envoyer la correction", key=f"b{cle}"):
                r = requests.post(f"{API}/retour", json={"texte_id": t["id"], "theme_propose": choix}, timeout=30)
                st.success("Merci ! La correction servira au prochain entraînement.") if r.ok else st.error(r.text)


# ------------------------------------------------------------------ barre latérale
st.sidebar.title("📜 Veille JO")
st.sidebar.caption("Le Journal officiel de Djibouti, trié et résumé chaque jour.")
page = st.sidebar.radio("Navigation", ["Fil d'actualité", "Tester le modèle", "Statistiques"])
st.sidebar.divider()
st.sidebar.caption("⚠️ Service non officiel. Les thèmes et résumés sont automatiques : "
                   "seul le texte du Journal officiel fait foi.")
_canal = os.getenv("TELEGRAM_CANAL", "").strip().lstrip("@")
if _canal and not _canal.startswith("-"):
    st.sidebar.markdown(f"📢 [Alertes sur Telegram : @{_canal}](https://t.me/{_canal})")
if os.getenv("VEILLE_JO_LIEN_API"):
    st.sidebar.markdown(f"🔌 [API publique et documentation]({os.getenv('VEILLE_JO_LIEN_API')})")

try:
    sante = api_get("/sante")
except requests.RequestException:
    st.error(f"L'API ne répond pas ({API}). Lancez-la avec : uvicorn api.main:app")
    st.stop()
RESUME_IA = sante.get("resume_ia", False)       # service CamemBERT présent (version Docker locale)

# ------------------------------------------------------------------ pages
if page == "Fil d'actualité":
    st.title("Fil d'actualité du Journal officiel")
    f1, f2, f3, f4 = st.columns([3, 2, 2, 1])
    theme = f1.selectbox("Thème", ["Tous"] + THEMES + ["Incertain"])
    type_t = f2.selectbox("Type de texte", ["Tous"] + TYPES)
    q = f3.text_input("Rechercher dans les titres", placeholder="ex. port Doraleh")
    depuis = f4.number_input("Depuis", 1880, 2026, 1977)
    nominatifs = st.checkbox("Afficher aussi les textes nominatifs (nominations, mutations…)", value=False)

    if "page_fil" not in st.session_state:
        st.session_state.page_fil = 0
    par_page = 10
    res = api_get("/textes", theme=None if theme == "Tous" else theme, type_texte=None if type_t == "Tous" else type_t,
                  q=q, depuis=depuis, reglementaires=not nominatifs, limite=par_page,
                  decalage=st.session_state.page_fil * par_page)
    st.caption(f"{res['total']} texte(s) · modèle {sante['modele']}")
    for i, t in enumerate(res["textes"]):
        carte(t, f"{st.session_state.page_fil}_{i}")
    a, b, c = st.columns([1, 2, 1])
    if a.button("◀ Plus récents", disabled=st.session_state.page_fil == 0):
        st.session_state.page_fil -= 1; st.rerun()
    b.markdown(f"<div style='text-align:center'>Page {st.session_state.page_fil + 1}</div>", unsafe_allow_html=True)
    if c.button("Plus anciens ▶", disabled=(st.session_state.page_fil + 1) * par_page >= res["total"]):
        st.session_state.page_fil += 1; st.rerun()

elif page == "Tester le modèle":
    st.title("Tester le modèle en direct")
    st.write("Déposez un extrait du Journal officiel, ou collez un texte : Veille JO prédit son type et son thème, "
             "et en fait un résumé.")
    source = st.radio("Source du texte", ["📄 Déposer un fichier", "✍️ Coller un texte"], horizontal=True,
                      label_visibility="collapsed")
    titre = texte = None
    if source.startswith("📄"):
        f = st.file_uploader("Extrait du Journal officiel : PDF, Word (.docx) ou texte (.txt), 10 Mo au maximum",
                             type=["pdf", "docx", "txt"])
        st.caption("Le fichier est lu en mémoire puis oublié : rien n'est enregistré.")
        if f is not None:
            try:
                textes = lire_fichier_depose(f.name, f.getvalue())
            except FichierIllisible as e:
                st.error(str(e))
                textes = []
            if textes:
                i = 0
                if len(textes) > 1:
                    i = st.selectbox(f"Ce fichier contient {len(textes)} textes : lequel analyser ?", range(len(textes)),
                                     format_func=lambda k: f"{k + 1}. {textes[k]['titre'][:160]}")
                cle = f"{f.name}_{f.size}_{i}"
                titre = st.text_input("Titre reconnu dans le fichier (modifiable)", textes[i]["titre"], key=f"titre_{cle}")
                texte = st.text_area("Texte lu dans le fichier (modifiable)", textes[i]["texte"], height=220,
                                     key=f"texte_{cle}")
                st.caption("Le préambule (« VU… », « DÉCRÈTE ») est retiré : le modèle lit le texte à partir de "
                           "l'article 1er, comme les textes du site sur lesquels il a appris.")
    else:
        titre = st.text_input("Titre", "Décret portant organisation du Ministère de la Santé")
        texte = st.text_area("Texte", "Article 1er : Le présent décret fixe l'organisation des hôpitaux publics, "
                                      "des centres de santé et des programmes de vaccination.", height=150)
    if titre is not None and st.button("Analyser", type="primary"):
        with st.spinner("Analyse en cours…"):
            r = requests.post(f"{API}/predire", json={"titre": titre, "texte": texte}, timeout=90).json()
        c1, c2, c3 = st.columns(3)
        c1.metric("Type", r["type_texte"]); c2.metric("Thème", r["theme"]); c3.metric("Confiance", f"{r['confiance']:.0%}")
        if r["theme"] == "Incertain":
            st.info("Confiance sous le seuil : le modèle préfère répondre « Incertain » plutôt que de se tromper.")
        g, d = st.columns(2)
        g.markdown("**Thèmes les plus probables**")
        for p in r.get("probabilites", []):
            g.progress(p["proba"], text=f"{p['theme']} : {p['proba']:.0%}")
        d.markdown("**Mots du texte qui ont le plus compté**")
        d.write(" · ".join(f"`{m['terme']}`" for m in r.get("mots_cles", [])) or "aucun mot connu du modèle")
        d.caption("Écrits comme le modèle les lit : minuscules, sans accents ni chiffres, seuls ou par paires.")
        st.subheader("Résumé"); st.write(f"**{r['resume']['titre']}**")
        if r.get("resume_ia"):
            g, d = st.columns(2)
            g.markdown("**Par règles** (article 1er)"); g.write(r["resume"]["essentiel"])
            d.markdown("**Par CamemBERT** (phrases choisies par le modèle)"); d.write(r["resume_ia"])
        else:
            st.write(r["resume"]["essentiel"])
        st.subheader("Informations extraites"); st.json(r["infos"])

else:
    st.title("Statistiques et suivi du modèle")
    s = api_get("/stats")
    mod = s["modele"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Textes en base", f"{sante['textes']:,}".replace(",", " "))
    c2.metric("F1 macro (test)", f"{mod['metriques_test']['f1_macro']:.3f}")
    c3.metric("Confiance récente", f"{(s['confiance_recente'] or 0):.0%}")
    c4.metric("Corrections reçues", s["retours"])
    st.caption(f"Modèle {mod['version']} · {mod['algorithme']} · seuil de confiance {mod['seuil_confiance']}")

    g1, g2 = st.columns(2)
    themes = pd.DataFrame(api_get("/themes")).set_index("theme")
    g1.subheader("Textes par thème (depuis 1977)"); g1.bar_chart(themes, horizontal=True)
    annees = pd.DataFrame(s["textes_par_annee"]).set_index("annee")
    g2.subheader("Textes par année"); g2.bar_chart(annees)

    st.subheader("Dernières collectes")
    st.dataframe(pd.DataFrame(s["collectes"]), width="stretch", hide_index=True)
