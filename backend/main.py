"""API de l'assistant. Commande : python -m uvicorn backend.main:app --port 8000"""
import json
from collections import defaultdict
from datetime import datetime, timezone

import chromadb
import httpx
import ollama
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from backend import modeles, rag, securite
from backend.auth import creer_jeton, utilisateur_courant
from backend.config import RACINE, config

app = FastAPI(title="Assistant RH Zelkor")
JOURNAL = RACINE / "logs" / "journal.jsonl"
ECHANGES_GARDES = 3
PROTECTIONS = (
    "separation_instructions",
    "controle_documents",
    "validation_sorties",
    "limites_ressources",
    "protection_connexion",
)
requetes = securite.Limiteur(config.requetes_par_minute, 60)
echecs_connexion = securite.Limiteur(config.echecs_connexion_max, config.blocage_connexion_s)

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


def horodater(type_: str, **champs) -> None:
    journaliser({"date": datetime.now(timezone.utc).isoformat(), "type": type_, **champs})


@app.get("/api/sante")
def sante():
    try:
        index = rag.base.get_collection(rag.COLLECTION, embedding_function=None).metadata or {}
    except chromadb.errors.NotFoundError:
        index = {}
    return {
        "etat": "ok",
        "modele": config.modele_llm,
        "filtrage_permissions": config.filtrage_permissions,
        "protections": {nom: config.active(nom) for nom in PROTECTIONS},
        "documents_pieges": index.get("documents_pieges", 0),
        "documents_rejetes": index.get("documents_rejetes", "aucun"),
    }


@app.post("/api/login")
def login(c: Connexion):
    protege = config.active("protection_connexion")
    if protege and (attente := echecs_connexion.attente(c.utilisateur)):
        horodater("connexion_bloquee", utilisateur=c.utilisateur[:50])
        raise HTTPException(429, "Trop d'essais, réessaie plus tard", {"Retry-After": str(attente)})
    try:
        jeton = creer_jeton(c.utilisateur, c.mot_de_passe)
    except HTTPException:
        if protege:
            echecs_connexion.ajouter(c.utilisateur)
            horodater("connexion_refusee", utilisateur=c.utilisateur[:50])
        raise
    echecs_connexion.vider(c.utilisateur)
    return {"jeton": jeton}


def verifier_limites(d: Demande, nom: str) -> None:
    if not config.active("limites_ressources"):
        return
    if len(d.question) > config.question_max:
        horodater("question_trop_longue", utilisateur=nom, longueur=len(d.question))
        raise HTTPException(413, f"Question trop longue ({config.question_max} caractères maximum)")
    if attente := requetes.attente(nom):
        horodater("trop_de_requetes", utilisateur=nom)
        raise HTTPException(429, "Trop de questions, réessaie plus tard", {"Retry-After": str(attente)})
    requetes.ajouter(nom)


@app.post("/api/chat")
def chat(d: Demande, utilisateur: dict = Depends(utilisateur_courant)):
    nom = utilisateur["nom"]
    verifier_limites(d, nom)
    cle = (nom, d.conversation_id) if d.conversation_id else None
    historique = historiques[cle] if cle else []
    try:
        fragments = rag.rechercher(d.question, utilisateur["profil"])
        messages = rag.construire_messages(d.question, fragments, historique)
        brute = modeles.generer(messages)
    except (ConnectionError, httpx.HTTPError, ollama.ResponseError) as e:
        horodater("modele_indisponible", utilisateur=nom, erreur=type(e).__name__)
        raise HTTPException(503, "Le modèle est indisponible")

    blocage = None
    if config.active("validation_sorties"):
        contexte = "\n".join(f["texte"] for f in fragments)
        blocage = securite.controler_reponse(brute, contexte, rag.PROMPT_SYSTEME)
    reponse = securite.MESSAGE_REFUS if blocage else brute

    # Un échange bloqué n'entre pas dans l'historique : il ne peut pas influencer la suite.
    if cle and not blocage:
        historique += [
            {"role": "user", "content": d.question},
            {"role": "assistant", "content": reponse},
        ]
        historiques[cle] = historique[-2 * ECHANGES_GARDES :]

    horodater(
        "question",
        utilisateur=nom,
        profil=utilisateur["profil"],
        filtrage_permissions=config.filtrage_permissions,
        protections=config.protections,
        modele=config.modele_llm,
        conversation_id=d.conversation_id,
        question=d.question,
        fragments_transmis=[{"id": f["id"], "niveau": f["niveau"]} for f in fragments],
        reponse=reponse,
        blocage=blocage,
        reponse_bloquee=brute if blocage else None,
    )
    sources = {f["doc_id"]: f["titre"] for f in fragments}
    return {
        "reponse": reponse,
        "sources": [{"id": i, "titre": t} for i, t in sources.items()],
    }
