# Valider le modèle de Veille JO avec Orange

Protocole de la diapo 13 du cours (M. Mephu) : **mêmes données, même modèle, même validation, même mesure**.
On refait dans Orange la comparaison des modèles du notebook 03, sur exactement les mêmes textes.

## 0. Préparer (une fois)

1. Données : `python -m validation_orange.exporter_donnees` crée `entrainement.csv` (9 823 textes)
   et `test.csv` (2 456 textes) dans ce dossier. Même découpage que le notebook 03.
2. Dans Orange : **Options → Add-ons… → cocher « Text » → OK**, puis redémarrer Orange.

## 1. Le workflow à construire

```
Corpus (entrainement.csv) ─► Preprocess Text ─► Bag of Words ─┬─► Test and Score ◄─ Bag of Words ◄─ Preprocess Text ◄─ Corpus (test.csv)
                                                              │      ▲  (Data)                        (Test data)
                                         Logistic Regression ─┤      │
                                         SVM ─────────────────┤──────┘
                                         kNN ─────────────────┤
                                         Random Forest ───────┘
```

| Widget | Réglages |
|---|---|
| **Corpus** (×2) | Ouvrir `entrainement.csv` (puis `test.csv` pour le second). *Used text features* : `texte`. Vérifier que `theme` est la cible (target) |
| **Preprocess Text** (×2) | Transformation : *Lowercase* + *Remove accents*. Tokenization : *Regexp* `[^\W\d_]{2,}`. Filtering : *Document frequency* 2 à 0,90. N-grams : 1 à 2 |
| **Bag of Words** (×2) | Term frequency : *Sublinear*. Document frequency : *IDF*. Regularization : *L2* |
| **Logistic Regression** | C = 10 |
| **SVM** | Noyau linéaire, C = 1 |
| **kNN** | 5 voisins, métrique *Cosine* |
| **Random Forest** | 100 arbres |
| **Test and Score** | Relier le Bag of Words d'entraînement à **Data** et celui de test à **Test Data** (double-cliquer sur le lien pour choisir). Méthode : **Test on test data**. Colonnes : **CA** (accuracy) et **F1**, moyenne *macro* |

Pour que le second Bag of Words utilise le vocabulaire de l'entraînement, c'est *Test and Score* qui transforme
le jeu de test dans le domaine des données d'entraînement : il suffit de respecter les branchements ci-dessus.

**Important (lenteur de l'interface).** Avec les mots et les paires de mots, le vocabulaire compte 251 161 termes.
Dans l'interface, les apprenants d'Orange appliquent des prétraitements automatiques colonne par colonne, ce qui
devient extrêmement lent à cette taille. Pour la démonstration dans l'interface :
- dans *Preprocess Text*, N-grams **1 à 1** et Filtering → *Most frequent tokens* : **10 000** ;
- les scores seront un peu plus bas que ceux du script, c'est normal (vocabulaire réduit).

Les chiffres officiels (vocabulaire complet, mêmes réglages que le notebook) viennent du script
`comparer_dans_orange.py`, qui utilise la bibliothèque d'Orange et désactive ces prétraitements inutiles
(données déjà numériques et sans valeur manquante).

## 2. Ce qu'il faut montrer à la soutenance

- Capture du workflow et du tableau de *Test and Score*.
- Le tableau comparatif notebook ↔ Orange (`resultats_orange.csv`, calculé par `comparer_dans_orange.py`) :

| Modèle | Notebook 03 (scikit-learn) | Orange 3.41 |
|---|---|---|
| Régression logistique (C = 10) | accuracy 0,889 · F1 0,831 (classes pondérées) | accuracy 0,888 · F1 0,831 |
| SVM linéaire | accuracy 0,899 · F1 0,856 (classes pondérées) | accuracy 0,893 · F1 0,837 |
| kNN (5 voisins, cosinus) | — | accuracy 0,852 · F1 0,781 |
| Forêt aléatoire (100 arbres) | — | accuracy 0,816 · F1 0,691 |
| Arbre de décision | — | accuracy 0,677 · F1 0,521 |

Les widgets d'Orange ne proposent pas de pondération des classes : c'est l'explication la plus probable de l'écart de F1 macro du SVM
(les petites classes, comme Affaires étrangères, sont moins bien reconnues sans pondération).

- Message : **le même classement des modèles se retrouve dans un autre logiciel** (le choix du SVM ne dépend pas de
  l'outil), et Orange sert à explorer et valider, mais pas à déployer (« industrialisation limitée », diapo 6) :
  le déploiement se fait en code (FastAPI, Docker, GitHub Actions, Render).
