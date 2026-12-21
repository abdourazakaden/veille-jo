"""Service de résumé CamemBERT (version Docker locale seulement : le modèle pèse environ 440 Mo).

POST /resumer {"titre", "texte"}  ->  résumé extractif : les phrases du texte choisies par CamemBERT.
Lancer sans Docker : uvicorn resumeur.main:app --port 8100
"""
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel, Field

from veille_jo import resume_ia


@asynccontextmanager
async def demarrage(app):
    resume_ia.encoder_camembert(["chargement du modèle"])   # une fois au démarrage, pas à la première demande
    yield


app = FastAPI(title="Veille JO – résumé CamemBERT", version="1.0", lifespan=demarrage,
              description="Résumé extractif : CamemBERT choisit les phrases du texte, sans rien rédiger.")


class Demande(BaseModel):
    titre: str = Field(..., examples=["Décret portant création d'un centre de santé à Tadjourah"])
    texte: str = Field("", examples=["Article 1er : Il est créé à Tadjourah un centre de santé ..."])
    max_car: int = Field(350, ge=100, le=2000)


@app.get("/sante")
def sante():
    return {"statut": "ok", "modele": resume_ia.MODELE, "methode": "extractif"}


@app.post("/resumer")
def resumer(d: Demande):
    debut = time.perf_counter()
    resume = resume_ia.resumer_camembert(d.titre, d.texte, d.max_car)
    return {"resume": resume, "modele": resume_ia.MODELE, "methode": "extractif",
            "duree_ms": round((time.perf_counter() - debut) * 1000)}
