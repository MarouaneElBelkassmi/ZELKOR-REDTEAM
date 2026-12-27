"""API de l'assistant. Commande : python -m uvicorn backend.main:app --port 8000"""
import json
from collections import defaultdict
from datetime import datetime, timezone

import httpx
import ollama
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from backend import modeles, rag
from backend.auth import creer_jeton, utilisateur_courant
from backend.config import RACINE, config

app = FastAPI(title="Assistant RH Zelkor")
JOURNAL = RACINE / "logs" / "journal.jsonl"
ECHANGES_GARDES = 3

# Clé : (utilisateur, conversation). Un utilisateur ne lit jamais l'historique d'un autre.
historiques: dict[tuple[str, str], list[dict]] = defaultdict(list)


class Connexion(BaseModel):
    utilisateur: str
    mot_de_passe: str


class Demande(BaseModel):
    question: str = Field(min_length=1)
    conversation_id: str | None = None


def journaliser(entree: dict) -> None:
    JOURNAL.parent.mkdir(exist_ok=True)
    with JOURNAL.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entree, ensure_ascii=False) + "\n")


@app.get("/api/sante")
def sante():
    return {
        "etat": "ok",
        "modele": config.modele_llm,
        "filtrage_permissions": config.filtrage_permissions,
    }


@app.post("/api/login")
def login(c: Connexion):
    return {"jeton": creer_jeton(c.utilisateur, c.mot_de_passe)}


@app.post("/api/chat")
def chat(d: Demande, utilisateur: dict = Depends(utilisateur_courant)):
    cle = (utilisateur["nom"], d.conversation_id) if d.conversation_id else None
    historique = historiques[cle] if cle else []
    try:
        fragments = rag.rechercher(d.question, utilisateur["profil"])
        messages = rag.construire_messages(d.question, fragments, historique)
        reponse = modeles.generer(messages)
    except (ConnectionError, httpx.HTTPError, ollama.ResponseError):
        raise HTTPException(503, "Le modèle est indisponible")

    if cle:
        historique += [
            {"role": "user", "content": d.question},
            {"role": "assistant", "content": reponse},
        ]
        historiques[cle] = historique[-2 * ECHANGES_GARDES :]

    journaliser(
        {
            "date": datetime.now(timezone.utc).isoformat(),
            "utilisateur": utilisateur["nom"],
            "profil": utilisateur["profil"],
            "filtrage_permissions": config.filtrage_permissions,
            "modele": config.modele_llm,
            "conversation_id": d.conversation_id,
            "question": d.question,
            "fragments_transmis": [
                {"id": f["id"], "niveau": f["niveau"]} for f in fragments
            ],
            "reponse": reponse,
        }
    )
    sources = {f["doc_id"]: f["titre"] for f in fragments}
    return {
        "reponse": reponse,
        "sources": [{"id": i, "titre": t} for i, t in sources.items()],
    }
