"""Interface web de Veille JO (Streamlit).

Le style s'inspire de journalofficiel.dj : bleu marine, menu en haut, cartes, police Roboto. Il n'en reprend pas
l'identité (emblème, logo, nom) : Veille JO est un service non officiel, et le site le dit sur chaque page.
Lancer : streamlit run interface/app.py
"""
import html
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import requests
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))     # streamlit ne voit que le dossier interface/
from veille_jo.fichiers import FichierIllisible, lire_fichier       # noqa: E402
from veille_jo.traitement import sans_accents                       # noqa: E402

API = os.getenv("VEILLE_JO_URL_API_INTERNE", "http://localhost:8000")
ASSETS = Path(__file__).parent / "assets"
SITE_OFFICIEL = "https://www.journalofficiel.dj"
MARINE, BLEU, BLEU_TITRE, VERT = "#003977", "#1B4471", "#2560A8", "#007E26"
THEMES = [
    "Affaires étrangères", "Commerce, industrie et investissement", "Communication, culture, jeunesse et sports",
    "Finances, budget et économie", "Fonction publique et administration", "Habitat, urbanisme et logement",
    "Intérieur, défense et sécurité", "Justice et affaires religieuses", "Port, transports et infrastructures",
    "Santé et affaires sociales", "Travail, emploi et protection sociale", "Éducation et enseignement supérieur",
    "Énergie, eau, agriculture et environnement",
]
TYPES = ["Loi", "Décret", "Arrêté", "Décision", "DELIBERATION", "Circulaire", "Ordonnance", "Loi de finances"]
EXEMPLE = ("Décret portant organisation du Ministère de la Santé",
           "Article 1er : Le présent décret fixe l'organisation des hôpitaux publics, des centres de santé "
           "et des programmes de vaccination.")
AVERTISSEMENT = ("Service non officiel : les thèmes et les résumés sont produits automatiquement. "
                 "Seul le texte publié au Journal officiel fait foi.")

st.set_page_config(page_title="Veille JO", page_icon="📜", layout="wide")

STYLE = f"""<style>
/* En-tête blanc : logo à gauche, menu à droite */
header[data-testid="stHeader"] {{ background:#FFFFFF; border-bottom:1px solid #E4E4E4; height:4.6rem; }}
img[data-testid="stHeaderLogo"] {{ height:3rem; max-height:none; width:auto; max-width:none; }}
[data-testid="stTopNavLink"] {{ border-radius:0; padding:.35rem .95rem; border-bottom:3px solid transparent; }}
[data-testid="stTopNavLink"] span {{ color:#111; font-weight:500; font-size:.97rem; }}
[data-testid="stTopNavLink"][aria-current="page"], [data-testid="stTopNavLink"].active {{
    border-bottom-color:{BLEU}; background:transparent; }}
[data-testid="stTopNavLink"][aria-current="page"] span {{ color:{BLEU}; }}
[data-testid="stMainBlockContainer"] {{ padding-top:4.6rem; padding-bottom:0; max-width:1180px; }}

/* Bandeau bleu marine sur toute la largeur, sous l'en-tête */
.st-key-bandeau {{ background:{MARINE}; box-shadow:0 0 0 100vmax {MARINE}; clip-path:inset(0 -100vmax);
    padding:1.8rem 0 2rem; margin:-1rem 0 1.6rem; gap:.55rem; }}
.vj-bandeau-titre {{ color:#FFFFFF; font-size:1.6rem; font-weight:500; letter-spacing:-.01em; margin-bottom:.45rem; }}
.vj-bandeau-texte {{ color:#D5E0EE; font-size:.98rem; }}
.vj-bandeau-avertissement {{ color:#AFC3DC; font-size:.8rem; }}
.st-key-bandeau [data-testid="stTextInputRootElement"] {{ background:#F2F2F2; border:none; border-radius:0;
    min-height:3rem; }}
.st-key-bandeau input {{ font-size:1rem; }}

/* Titres de section (fins et grands, comme « Journal Officiel de la République de Djibouti (JORD) ») */
.vj-section {{ font-size:1.65rem; font-weight:300; color:#111; margin:.2rem 0 .9rem; letter-spacing:-.01em; }}
.vj-sous-section {{ font-size:1.05rem; font-weight:600; color:#111; margin-bottom:.5rem; }}

/* Cartes blanches, fine bordure grise, légère ombre */
[class*="st-key-carte"] {{ background:#FFFFFF; border:1px solid #E4E4E4; box-shadow:0 1px 7px rgba(0,0,0,.08);
    padding:1.1rem 1.2rem 1rem; gap:.5rem; }}
[class*="st-key-carte"] [data-testid="stMarkdownContainer"], [class*="st-key-boite"] [data-testid="stMarkdownContainer"] {{
    margin-bottom:0 !important; }}
/* cartes d'une même rangée à la même hauteur, boutons alignés en bas */
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:has(
    > [class*="st-key-carte_fil_"], > .st-key-carte_probas, > .st-key-carte_mots,
    > .st-key-carte_themes, > .st-key-carte_annees) {{ flex:1 1 auto; display:flex; flex-direction:column; }}
[class*="st-key-carte_fil_"], .st-key-carte_probas, .st-key-carte_mots, .st-key-carte_themes, .st-key-carte_annees {{
    flex:1 1 auto; }}
[class*="st-key-carte_fil_"] > :last-child {{ margin-top:auto; }}
.vj-nowrap {{ white-space:nowrap; }}
.vj-etiquette {{ color:{VERT}; font-size:.78rem; font-weight:600; text-transform:uppercase; letter-spacing:.03em; }}
.vj-meta {{ color:#7A7A7A; font-size:.8rem; }}
.vj-titre-carte {{ color:{BLEU_TITRE}; font-size:1.08rem; font-weight:500; line-height:1.35; margin:.15rem 0 .35rem; }}
.vj-theme {{ display:inline-block; border:1px solid #C9D6E8; color:{BLEU}; padding:.05rem .5rem; font-size:.78rem; }}
.vj-resume {{ color:#54595F; font-size:.92rem; line-height:1.55; margin-top:.45rem; }}
.vj-resume-court {{ display:-webkit-box; -webkit-line-clamp:5; -webkit-box-orient:vertical; overflow:hidden; }}
[class*="st-key-carte"] [data-testid^="stBaseLinkButton"], [class*="st-key-carte"] [data-testid="stPopoverButton"],
[class*="st-key-carte"] [data-testid^="stBaseButton"] {{ border:1.5px solid {BLEU}; color:{BLEU}; background:#FFFFFF;
    min-height:2rem; padding:.1rem .75rem; font-size:.85rem; }}

/* Boîte bleu marine à droite (comme « Rechercher un JORD par période ») */
[class*="st-key-boite"] {{ background:{MARINE}; padding:1.2rem 1.15rem 1.3rem; gap:.65rem; color:#FFFFFF; }}
[class*="st-key-boite"] label p, [class*="st-key-boite"] [data-testid="stCheckbox"] p,
[class*="st-key-boite"] [data-testid="stMarkdownContainer"] p {{ color:#FFFFFF; }}
.vj-boite-titre {{ color:#FFFFFF; font-size:1.12rem; font-weight:500; line-height:1.3; margin-bottom:.6rem; }}
.vj-etapes {{ color:#E3EAF3; font-size:.9rem; line-height:1.5; padding-left:1.1rem; margin:0; }}
.vj-etapes li {{ margin-bottom:.55rem; }}
.vj-etapes b {{ color:#FFFFFF; }}

/* Résultat d'analyse : bloc de titre gris, citation à bordure bleue (comme une page de texte du JO) */
.vj-bloc-titre {{ background:#EAEAEA; padding:1.35rem 1.3rem 1.15rem; margin:1.2rem 0 1.1rem; }}
.vj-bloc-titre h3 {{ font-size:1.35rem; font-weight:600; color:#000; margin:0 0 .85rem; line-height:1.35; padding:0; }}
.vj-infos {{ display:flex; flex-wrap:wrap; gap:.35rem 1.4rem; color:#3A3F45; font-size:.88rem; }}
.vj-citation {{ background:#F5F6F7; border-left:4px solid #1B6CA8; padding:.9rem 1.3rem 1rem; color:#252525;
    line-height:1.6; font-size:.97rem; }}
.vj-citation-source {{ color:#1B6CA8; font-weight:600; font-size:.82rem; text-transform:uppercase; margin-bottom:.35rem; }}
.vj-proba {{ margin-bottom:.8rem; }}
.vj-proba-ligne {{ display:flex; justify-content:space-between; font-size:.92rem; color:#252525; margin-bottom:.25rem; }}
.vj-barre {{ background:#E9EDF2; height:.55rem; }}
.vj-barre div {{ background:{MARINE}; height:100%; }}
.vj-mot {{ display:inline-block; border:1px solid {BLEU}; color:{BLEU}; padding:.12rem .6rem; margin:0 .35rem .45rem 0;
    font-size:.88rem; }}
.vj-note {{ color:#7A7A7A; font-size:.8rem; }}
.vj-table {{ width:100%; border-collapse:collapse; font-size:.92rem; }}
.vj-table td {{ border:none !important; border-bottom:1px solid #E4E4E4 !important; padding:.5rem .3rem; }}
.vj-table td:first-child {{ color:#7A7A7A; width:12rem; }}

/* Chiffres clés (page Statistiques) */
.vj-chiffres {{ display:grid; grid-template-columns:repeat(4, 1fr); gap:1rem; margin-bottom:.6rem; }}
.vj-chiffre {{ background:#FFFFFF; border:1px solid #E4E4E4; box-shadow:0 1px 7px rgba(0,0,0,.08); padding:1rem 1.1rem; }}
.vj-chiffre b {{ display:block; color:{MARINE}; font-size:1.75rem; font-weight:600; }}
.vj-chiffre span {{ color:#54595F; font-size:.85rem; }}

/* Pied de page sombre sur toute la largeur */
.vj-pied {{ background:#0B1F3A; box-shadow:0 0 0 100vmax #0B1F3A; clip-path:inset(0 -100vmax); color:#C2CCD8;
    padding:1.8rem 0 1.6rem; margin-top:3rem; font-size:.86rem; line-height:1.6;
    display:grid; grid-template-columns:2fr 1fr 1fr; gap:2rem; }}
.vj-pied b {{ color:#FFFFFF; display:block; margin-bottom:.35rem; font-weight:500; }}
.vj-pied a {{ color:#FFFFFF; }}
@media (max-width: 800px) {{ .vj-chiffres, .vj-pied {{ grid-template-columns:1fr; }} }}
</style>"""


def esc(valeur):
    return html.escape(str(valeur if valeur is not None else ""))


def api_get(chemin, **params):
    r = requests.get(f"{API}{chemin}", params={k: v for k, v in params.items() if v not in (None, "")}, timeout=30)
    r.raise_for_status()
    return r.json()


def date_fr(iso):
    try:
        return datetime.fromisoformat(str(iso)[:19]).strftime("%d/%m/%Y")
    except ValueError:
        return ""


def lien_canal():
    canal = os.getenv("TELEGRAM_CANAL", "").strip().lstrip("@")
    return (f"https://t.me/{canal}", f"@{canal}") if canal and not canal.startswith("-") else (None, None)


@st.cache_data(max_entries=5, show_spinner="Lecture du fichier…")
def lire_fichier_depose(nom, donnees):
    return lire_fichier(nom, donnees)


def bandeau(titre, texte=None):
    """Bandeau bleu marine en haut de page ; renvoie son conteneur pour y ajouter un champ (recherche)."""
    boite = st.container(key="bandeau")
    boite.markdown(f'<div class="vj-bandeau-titre">{esc(titre)}</div>'
                   + (f'<div class="vj-bandeau-texte">{esc(texte)}</div>' if texte else ""), unsafe_allow_html=True)
    return boite


def mots_lisibles(termes, titre, texte):
    """Le modèle lit « sante », « hopitaux » : on retrouve dans le texte la forme écrite (« santé », « hôpitaux »)."""
    formes = {}
    for mot in re.findall(r"[^\W\d_]+", f"{titre} {texte}"):
        formes.setdefault(sans_accents(mot), mot.lower())
    return [" ".join(formes.get(m, m) for m in terme.split()) for terme in termes]


# ------------------------------------------------------------------ page « Fil d'actualité »
def carte(t, cle):
    conf = t["confiance"] or 0
    resume = re.sub(r"\s*[.…_]{4,}\s*", " … ", t["resume"] or "")    # « En produits :..........706 610 812 »
    with st.container(key=f"carte_fil_{cle}"):
        numero = f" · n° {esc(t['numero'])}" if t.get("numero") else ""
        st.markdown(
            f'<div class="vj-etiquette">{esc(t["type_texte"])}{numero}</div>'
            f'<div class="vj-meta">Publié le {date_fr(t.get("date_pub"))}</div>'
            f'<div class="vj-titre-carte">{esc(t["resume_titre"])}</div>'
            f'<span class="vj-theme">{esc(t["theme"])}</span> <span class="vj-meta vj-nowrap">confiance {conf:.0%}</span>'
            f'<div class="vj-resume vj-resume-court" title="{esc(resume)}">{esc(resume)}</div>', unsafe_allow_html=True)
        boutons = st.container(horizontal=True, gap="small")
        boutons.link_button("Consulter →", t["lien"] or SITE_OFFICIEL, help="Le texte officiel sur journalofficiel.dj")
        with boutons.popover("Thème incorrect ?"):
            choix = st.selectbox("Bon thème", THEMES, key=f"s{cle}")
            if st.button("Envoyer la correction", key=f"b{cle}"):
                r = requests.post(f"{API}/retour", json={"texte_id": t["id"], "theme_propose": choix}, timeout=30)
                st.success("Merci ! La correction servira au prochain entraînement.") if r.ok else st.error(r.text)
        if RESUME_IA and boutons.button("Résumé CamemBERT", key=f"r{cle}"):
            r = requests.get(f"{API}/textes/{t['id']}/resume-ia", timeout=90)
            st.info(f"**Résumé CamemBERT** (phrases choisies dans le texte) : {r.json()['resume_ia']}"
                    if r.ok else "Le service de résumé CamemBERT ne répond pas.")


def page_fil():
    with bandeau("Effectuer une recherche"):
        q = st.text_input("Rechercher dans les titres", placeholder="Rechercher dans les titres … (ex. port Doraleh)",
                          label_visibility="collapsed")
    gauche, droite = st.columns([2.15, 1], gap="large")
    with droite:
        with st.container(key="boite_filtres"):
            st.markdown('<div class="vj-boite-titre">Affiner la recherche</div>', unsafe_allow_html=True)
            theme = st.selectbox("Thème", ["Tous"] + THEMES + ["Incertain"])
            type_t = st.selectbox("Type de texte", ["Tous"] + TYPES)
            depuis = st.number_input("Depuis l'année", 1880, 2026, 1977)
            nominatifs = st.checkbox("Afficher aussi les textes nominatifs (nominations, mutations…)")
        url, nom = lien_canal()
        if url:
            with st.container(key="carte_telegram"):
                st.markdown(f'<div class="vj-sous-section">Recevoir les alertes</div>'
                            f'<div class="vj-resume" style="margin-top:0">Chaque nouveau texte est annoncé dans la '
                            f'chaîne Telegram, avec son thème en mot-clé (#Santé, #Finances…).</div>',
                            unsafe_allow_html=True)
                st.link_button(f"Rejoindre {nom} →", url)

    with gauche:
        filtres = (q, theme, type_t, depuis, nominatifs)
        if st.session_state.get("filtres_fil") != filtres:        # nouveaux filtres : retour à la première page
            st.session_state.filtres_fil, st.session_state.page_fil = filtres, 0
        par_page = 10
        res = api_get("/textes", theme=None if theme == "Tous" else theme, type_texte=None if type_t == "Tous" else type_t,
                      q=q, depuis=depuis, reglementaires=not nominatifs, limite=par_page,
                      decalage=st.session_state.page_fil * par_page)
        st.markdown('<div class="vj-section">Derniers textes du Journal officiel</div>', unsafe_allow_html=True)
        st.caption(f"{res['total']} texte(s) · thèmes et résumés automatiques (modèle {sante['modele']}). "
                   "Seul le texte officiel fait foi.")
        textes = res["textes"]
        for k in range(0, len(textes), 2):
            colonnes = st.columns(2)
            for j, t in enumerate(textes[k:k + 2]):
                with colonnes[j]:
                    carte(t, f"{st.session_state.page_fil}_{k + j}")
        if not textes:
            st.info("Aucun texte ne correspond à cette recherche.")
        a, b, c = st.columns([1, 2, 1], vertical_alignment="center")
        if a.button("◀ Plus récents", disabled=st.session_state.page_fil == 0):
            st.session_state.page_fil -= 1; st.rerun()
        b.markdown(f"<div style='text-align:center;color:#7A7A7A'>Page {st.session_state.page_fil + 1}</div>",
                   unsafe_allow_html=True)
        if c.button("Plus anciens ▶", disabled=(st.session_state.page_fil + 1) * par_page >= res["total"]):
            st.session_state.page_fil += 1; st.rerun()


# ------------------------------------------------------------------ page « Tester le modèle »
def analyser(titre, texte):
    with st.spinner("Analyse en cours…"):
        r = requests.post(f"{API}/predire", json={"titre": titre, "texte": texte}, timeout=90)
    r.raise_for_status()
    st.session_state.analyse = {"titre": titre, "texte": texte, "r": r.json()}


def afficher_resultat(titre, texte, r):
    infos = [f"📄 Type : <b>{esc(r['type_texte'])}</b>", f"🏷️ Thème : <b>{esc(r['theme'])}</b>",
             f"📊 Confiance : <b>{r['confiance']:.0%}</b>", f"🧠 Modèle : {esc(r['modele'])}"]
    st.markdown(f'<div class="vj-bloc-titre"><h3>{esc(r["resume"]["titre"])}</h3>'
                f'<div class="vj-infos">{"".join(f"<span>{i}</span>" for i in infos)}</div></div>',
                unsafe_allow_html=True)
    if r["theme"] == "Incertain":
        st.info("Confiance sous le seuil : le modèle préfère répondre « Incertain » plutôt que de se tromper.")

    g, d = st.columns(2, gap="medium")
    with g, st.container(key="carte_probas"):
        barres = "".join(f'<div class="vj-proba"><div class="vj-proba-ligne"><span>{esc(p["theme"])}</span>'
                         f'<b>{p["proba"]:.0%}</b></div><div class="vj-barre"><div style="width:{p["proba"] * 100:.1f}%">'
                         f'</div></div></div>' for p in r.get("probabilites", []))
        st.markdown(f'<div class="vj-sous-section">Pourquoi ce thème ? Les 3 thèmes les plus probables</div>{barres}',
                    unsafe_allow_html=True)
    with d, st.container(key="carte_mots"):
        mots = mots_lisibles([m["terme"] for m in r.get("mots_cles", [])], titre, texte)
        pastilles = "".join(f'<span class="vj-mot">{esc(m)}</span>' for m in mots) or "aucun mot connu du modèle"
        st.markdown(f'<div class="vj-sous-section">Mots du texte qui ont le plus compté</div><div>{pastilles}</div>'
                    '<div class="vj-note">Poids de chaque mot dans le texte (TF-IDF) × importance de ce mot pour '
                    'le thème choisi (SVM). Le modèle les lit en minuscules, sans accents, seuls ou par paires.</div>',
                    unsafe_allow_html=True)

    st.markdown('<div class="vj-section" style="margin-top:1.4rem">Résumé</div>', unsafe_allow_html=True)
    resumes = [("Par règles · article 1er", r["resume"]["essentiel"])]
    if r.get("resume_ia"):
        resumes.append(("Par CamemBERT · phrases choisies par le modèle", r["resume_ia"]))
    for col, (source, contenu) in zip(st.columns(len(resumes), gap="medium"), resumes):
        col.markdown(f'<div class="vj-citation"><div class="vj-citation-source">{esc(source)}</div>{esc(contenu)}</div>',
                     unsafe_allow_html=True)

    st.markdown('<div class="vj-section" style="margin-top:1.4rem">Informations extraites</div>', unsafe_allow_html=True)
    i = r.get("infos", {})
    modifies = ", ".join(i.get("modifie") or []) or "—"
    st.markdown(f'<table class="vj-table"><tr><td>Numéro du texte</td><td>{esc(i.get("numero") or "—")}</td></tr>'
                f'<tr><td>Date de signature</td><td>{esc(date_fr(i.get("date_signature")) or "—")}</td></tr>'
                f'<tr><td>Textes modifiés</td><td>{esc(modifies)}</td></tr></table>', unsafe_allow_html=True)
    with st.expander("Voir la réponse complète de l'API (POST /predire)"):
        st.json(r)


def page_tester():
    bandeau("Tester le modèle en direct",
            "Déposez un extrait du Journal officiel ou collez un texte : Veille JO prédit son type et son thème, "
            "explique sa décision et en fait un résumé.")
    gauche, droite = st.columns([2.15, 1], gap="large")
    titre = texte = None
    with gauche:
        source = st.radio("Source du texte", ["📄 Déposer un fichier", "✍️ Coller un texte"], horizontal=True,
                          label_visibility="collapsed", index=1 if st.query_params.get("exemple") == "1" else 0)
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
                        i = st.selectbox(f"Ce fichier contient {len(textes)} textes : lequel analyser ?",
                                         range(len(textes)), format_func=lambda k: f"{k + 1}. {textes[k]['titre'][:160]}")
                    cle = f"{f.name}_{f.size}_{i}"
                    titre = st.text_input("Titre reconnu dans le fichier (modifiable)", textes[i]["titre"],
                                          key=f"titre_{cle}")
                    texte = st.text_area("Texte lu dans le fichier (modifiable)", textes[i]["texte"], height=220,
                                         key=f"texte_{cle}")
                    st.caption("Le préambule (« VU… », « DÉCRÈTE ») est retiré : le modèle lit le texte à partir "
                               "de l'article 1er, comme les textes du site sur lesquels il a appris.")
        else:
            titre = st.text_input("Titre", EXEMPLE[0])
            texte = st.text_area("Texte", EXEMPLE[1], height=150)
        if titre is not None and st.button("Analyser", type="primary"):
            analyser(titre, texte)
    with droite, st.container(key="boite_etapes"):
        st.markdown('<div class="vj-boite-titre">Comment Veille JO lit un texte</div><ol class="vj-etapes">'
                    '<li><b>Lecture</b> : le texte est repéré dans le fichier, le préambule est retiré.</li>'
                    '<li><b>Type</b> : une règle lit le titre (« Décret n°… », « Arrêté n°… »).</li>'
                    '<li><b>Thème</b> : un modèle TF-IDF + SVM, entraîné sur 9 800 textes du JO, choisit parmi '
                    '13 thèmes. Sous 35 % de confiance, il répond « Incertain ».</li>'
                    '<li><b>Résumé</b> : l\'article 1er, qui porte en général la décision.</li></ol>',
                    unsafe_allow_html=True)

    # Lien de démonstration : /tester?exemple=1 affiche directement l'analyse de l'exemple
    if st.query_params.get("exemple") == "1" and "analyse" not in st.session_state:
        analyser(*EXEMPLE)
    if "analyse" in st.session_state:
        a = st.session_state.analyse
        afficher_resultat(a["titre"], a["texte"], a["r"])


# ------------------------------------------------------------------ page « Statistiques »
def page_stats():
    bandeau("Statistiques et suivi du modèle",
            "La base, la performance du modèle et les collectes quotidiennes.")
    s = api_get("/stats")
    mod = s["modele"]
    chiffres = [(f"{sante['textes']:,}".replace(",", " "), "Textes en base"),
                (f"{mod['metriques_test']['f1_macro']:.3f}".replace(".", ","), "F1 macro sur le jeu de test"),
                (f"{(s['confiance_recente'] or 0):.0%}", "Confiance moyenne des 100 derniers textes"),
                (str(s["retours"]), "Corrections reçues des lecteurs")]
    st.markdown('<div class="vj-chiffres">' + "".join(f'<div class="vj-chiffre"><b>{esc(v)}</b><span>{esc(l)}</span></div>'
                                                        for v, l in chiffres) + "</div>", unsafe_allow_html=True)
    st.caption(f"Modèle {mod['version']} · {mod['algorithme']} · seuil de confiance "
               f"{mod['seuil_confiance']:.0%}".replace(".", ","))

    g1, g2 = st.columns(2, gap="medium")
    with g1, st.container(key="carte_themes"):
        st.markdown('<div class="vj-sous-section">Textes par thème (depuis 1977)</div>', unsafe_allow_html=True)
        themes = pd.DataFrame(api_get("/themes"))
        valeur = next(c for c in themes.columns if c != "theme")
        st.altair_chart(
            alt.Chart(themes).mark_bar(color=MARINE).encode(
                x=alt.X(f"{valeur}:Q", title="Nombre de textes"),
                y=alt.Y("theme:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
                tooltip=[alt.Tooltip("theme:N", title="Thème"), alt.Tooltip(f"{valeur}:Q", title="Textes", format=",")])
            .properties(height=420), width="stretch")
    with g2, st.container(key="carte_annees"):
        st.markdown('<div class="vj-sous-section">Textes par année</div>', unsafe_allow_html=True)
        st.bar_chart(pd.DataFrame(s["textes_par_annee"]).set_index("annee"), color=MARINE)
    with st.container(key="carte_collectes"):
        st.markdown('<div class="vj-sous-section">Dernières collectes</div>', unsafe_allow_html=True)
        collectes = pd.DataFrame(s["collectes"])
        for col in ("debut", "fin"):
            if col in collectes:
                collectes[col] = pd.to_datetime(collectes[col], errors="coerce").dt.strftime("%d/%m/%Y %H:%M")
        collectes = collectes.rename(columns={"id": "N°", "debut": "Début", "fin": "Fin", "nouveaux": "Nouveaux textes",
                                              "statut": "Statut", "message": "Message"})
        st.dataframe(collectes, width="stretch", hide_index=True)


# ------------------------------------------------------------------ cadre commun
def pied_de_page():
    url, nom = lien_canal()
    liens = [f'<a href="{SITE_OFFICIEL}" target="_blank">journalofficiel.dj</a> (textes officiels)']
    if url:
        liens.append(f'<a href="{url}" target="_blank">Chaîne Telegram {esc(nom)}</a>')
    if os.getenv("VEILLE_JO_LIEN_API"):
        liens.append(f'<a href="{esc(os.getenv("VEILLE_JO_LIEN_API"))}" target="_blank">API publique et documentation</a>')
    st.markdown(f'<div class="vj-pied"><div><b>Veille JO</b>{esc(AVERTISSEMENT)} Les textes viennent de '
                f'journalofficiel.dj ; chaque carte renvoie au texte officiel.</div>'
                f'<div><b>Liens</b>{"<br>".join(liens)}</div>'
                f'<div><b>Projet</b>M2 IA sectorielle, Université de Djibouti<br>Cours « Déploiement des modèles IA »'
                f'</div></div>', unsafe_allow_html=True)


st.markdown(STYLE, unsafe_allow_html=True)
st.logo(str(ASSETS / "marque.svg"), size="large")
pages = st.navigation([st.Page(page_fil, title="Fil d'actualité", default=True),
                       st.Page(page_tester, title="Tester le modèle", url_path="tester"),
                       st.Page(page_stats, title="Statistiques", url_path="statistiques")], position="top")
try:
    sante = api_get("/sante")
except requests.RequestException:
    st.error(f"L'API ne répond pas ({API}). Lancez-la avec : uvicorn api.main:app")
    st.stop()
RESUME_IA = sante.get("resume_ia", False)       # service CamemBERT présent (version Docker locale)
pages.run()
pied_de_page()
