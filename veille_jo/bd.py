"""Accès à la base SQLite de Veille JO."""
import sqlite3
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS textes (
    id              INTEGER PRIMARY KEY,
    date_pub        TEXT,
    date_modif      TEXT,
    lien            TEXT,
    titre           TEXT,
    contenu_html    TEXT,
    contenu_texte   TEXT,
    nature_ids      TEXT,
    institution_ids TEXT,
    collecte_le     TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS termes (
    taxonomie TEXT, id INTEGER, nom TEXT, slug TEXT, nombre INTEGER,
    PRIMARY KEY (taxonomie, id)
);
CREATE TABLE IF NOT EXISTS predictions (
    texte_id        INTEGER PRIMARY KEY REFERENCES textes(id),
    annee           INTEGER,
    type_texte      TEXT,
    theme           TEXT,
    confiance       REAL,
    resume_titre    TEXT,
    resume          TEXT,
    numero          TEXT,
    date_signature  TEXT,
    modifie         TEXT,
    nominatif       INTEGER,
    version_modele  TEXT,
    notifie         INTEGER DEFAULT 0,
    predit_le       TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS retours (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    texte_id      INTEGER REFERENCES textes(id),
    theme_predit  TEXT,
    theme_propose TEXT,
    commentaire   TEXT,
    cree_le       TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS abonnes (
    chat_id  INTEGER,
    theme    TEXT,
    cree_le  TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (chat_id, theme)
);
CREATE TABLE IF NOT EXISTS journal_collecte (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    debut TEXT, fin TEXT, nouveaux INTEGER, statut TEXT, message TEXT
);
CREATE TABLE IF NOT EXISTS progression (cle TEXT PRIMARY KEY, valeur TEXT);
CREATE INDEX IF NOT EXISTS idx_textes_date ON textes(date_pub);
CREATE INDEX IF NOT EXISTS idx_pred_theme ON predictions(theme);
CREATE INDEX IF NOT EXISTS idx_pred_annee ON predictions(annee);
"""


def connexion(chemin=None):
    chemin = chemin or config.CHEMIN_BD
    chemin.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(chemin, timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    return con


@contextmanager
def ouvrir(chemin=None):
    con = connexion(chemin)
    try:
        yield con
        con.commit()
    finally:
        con.close()
