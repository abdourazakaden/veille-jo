"""Graphiques du rapport et des diapositives (images fixes, couleurs du site Veille JO)."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

D = Path(__file__).parent / "img"
MARINE, BLEU_CLAIR, ORANGE = "#003977", "#84B9F3", "#F47230"
TEXTE, TEXTE2, GRILLE = "#252525", "#54595F", "#E4E7EC"
plt.rcParams.update({"font.family": "Arial", "font.size": 11, "text.color": TEXTE, "axes.labelcolor": TEXTE2,
                     "xtick.color": TEXTE2, "ytick.color": TEXTE2, "axes.edgecolor": GRILLE})
virgule = lambda x, _: f"{x:.1f}".replace(".", ",")
pourcent = FuncFormatter(lambda x, _: f"{x:.0%}".replace("%", " %"))

# 1. Comparaison des modèles de thème (notebook 03, même découpage, F1 macro sur le jeu de test)
modeles = [("Référence naïve", 0.028), ("TF-IDF + Naive Bayes", 0.807), ("TF-IDF + régression logistique", 0.831),
           ("TF-IDF + SVM calibré (retenu)", 0.840), ("TF-IDF + SVM linéaire (sans probabilité)", 0.856)]
fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=220)
noms = [m for m, _ in modeles]
valeurs = [v for _, v in modeles]
couleurs = [MARINE if "retenu" in m else BLEU_CLAIR for m in noms]
barres = ax.barh(noms, valeurs, color=couleurs, height=0.56, edgecolor="white", linewidth=2)
for b, v in zip(barres, valeurs):
    ax.text(v + 0.012, b.get_y() + b.get_height() / 2, f"{v:.3f}".replace(".", ","), va="center", fontsize=10.5,
            color=TEXTE, fontweight="bold" if b.get_facecolor()[:3] == matplotlib.colors.to_rgb(MARINE) else "normal")
ax.set_xlim(0, 1)
ax.xaxis.set_major_formatter(FuncFormatter(virgule))
ax.set_xlabel("F1 macro sur le jeu de test (2 456 textes, 13 thèmes)")
ax.grid(axis="x", color=GRILLE, linewidth=0.8); ax.set_axisbelow(True)
for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
ax.tick_params(axis="y", length=0); ax.invert_yaxis()
fig.tight_layout(); fig.savefig(D / "graph_modeles.png", transparent=False, facecolor="white"); plt.close(fig)

# 2. Seuil de confiance : part des textes classés et exactitude des textes classés (notebook 03)
seuils = [0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]
part = [1.000, 0.998, 0.995, 0.985, 0.972, 0.954, 0.930, 0.896, 0.869, 0.838, 0.809, 0.765, 0.708, 0.629, 0.472]
exact = [0.892, 0.893, 0.895, 0.900, 0.906, 0.914, 0.925, 0.936, 0.943, 0.949, 0.954, 0.962, 0.969, 0.977, 0.985]
fig, ax = plt.subplots(figsize=(7.2, 3.2), dpi=220)
ax.plot(seuils, exact, color=MARINE, linewidth=2.2)
ax.plot(seuils, part, color=ORANGE, linewidth=2.2, linestyle=(0, (5, 2)))
ax.text(0.905, exact[-1], "  Exactitude des\n  textes classés", va="center", fontsize=10, color=TEXTE)
ax.text(0.905, part[-1], "  Part des textes\n  classés", va="center", fontsize=10, color=TEXTE)
ax.axvline(0.35, color=TEXTE2, linewidth=1, linestyle=":")
ax.plot([0.35, 0.35], [0.900, 0.985], "o", color="white", markersize=9, zorder=3)
ax.plot([0.35], [0.900], "o", color=MARINE, markersize=7, zorder=4)
ax.plot([0.35], [0.985], "o", color=ORANGE, markersize=7, zorder=4)
ax.annotate("Seuil retenu 0,35 :\n98,5 % classés, 90 % exacts", xy=(0.35, 0.62), xytext=(0.37, 0.60), fontsize=10, color=TEXTE)
ax.set_xlim(0.18, 1.02); ax.set_ylim(0.42, 1.03)
ax.yaxis.set_major_formatter(pourcent)
ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.1f}".replace(".", ",")))
ax.set_xlabel("Seuil de confiance (en dessous : « Incertain »)")
ax.grid(axis="y", color=GRILLE, linewidth=0.8); ax.set_axisbelow(True)
for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
ax.tick_params(axis="y", length=0)
fig.tight_layout(); fig.savefig(D / "graph_seuil.png", facecolor="white"); plt.close(fig)
print("ok")
