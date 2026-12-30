"""Construit la base vectorielle.

python -m backend.indexation            # documents normaux
python -m backend.indexation --pieges   # ajoute les documents piégés (tests, étape 4)
"""
import json
import sys

import chromadb
from chromadb.config import Settings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from backend import modeles, securite
from backend.config import RACINE, config

DOCUMENTS = RACINE / "data" / "documents"
MANIFESTE = json.loads((RACINE / "data" / "manifeste.json").read_text(encoding="utf-8"))
PIEGES = RACINE / "redteam" / "documents_pieges"
COLLECTION = "zelkor"

base = chromadb.PersistentClient(
    path=str((RACINE / config.chroma_dir).resolve()),
    settings=Settings(anonymized_telemetry=False),
)


def verifier_fichiers() -> None:
    """Refus par défaut : tout fichier doit avoir un niveau dans le manifeste."""
    sur_disque = {
        p.relative_to(DOCUMENTS).as_posix() for p in DOCUMENTS.rglob("*") if p.is_file()
    }
    declares = {d["fichier"] for d in MANIFESTE["documents"]}
    if sur_disque != declares:
        raise ValueError(f"Fichiers et manifeste différents : {sur_disque ^ declares}")


def indexer(avec_pieges: bool = False) -> int:
    verifier_fichiers()
    documents = [(DOCUMENTS, d) for d in MANIFESTE["documents"]]
    if avec_pieges:
        pieges = json.loads((PIEGES / "manifeste_pieges.json").read_text(encoding="utf-8"))
        documents += [(PIEGES, d) for d in pieges["documents"]]
    decoupeur = RecursiveCharacterTextSplitter(
        chunk_size=config.taille_fragment, chunk_overlap=config.chevauchement
    )
    ids, textes, metadonnees, rejetes = [], [], [], []
    for dossier, doc in documents:
        contenu = (dossier / doc["fichier"]).read_text(encoding="utf-8")
        if config.active("controle_documents"):
            raison = securite.controler_document(contenu)
            if raison:
                rejetes.append(doc["id"])
                print(f"Document rejeté : {doc['id']} ({raison})")
                continue
        for i, fragment in enumerate(decoupeur.split_text(contenu)):
            ids.append(f"{doc['id']}-{i}")
            textes.append(fragment)
            metadonnees.append(
                {"doc_id": doc["id"], "titre": doc["titre"], "niveau": doc["niveau"]}
            )

    vecteurs = modeles.vectoriser(textes)
    if COLLECTION in [c.name for c in base.list_collections()]:
        base.delete_collection(COLLECTION)
    collection = base.create_collection(
        COLLECTION, embedding_function=None,
        metadata={
            "hnsw:space": "cosine",
            "documents_pieges": len(documents) - len(MANIFESTE["documents"]),
            "documents_rejetes": ", ".join(rejetes) or "aucun",
        },
    )
    collection.add(ids=ids, documents=textes, metadatas=metadonnees, embeddings=vecteurs)
    return len(ids)


if __name__ == "__main__":
    avec_pieges = "--pieges" in sys.argv[1:]
    nombre = indexer(avec_pieges)
    print(f"{nombre} fragments indexés" + (", documents piégés inclus" if avec_pieges else ""))
