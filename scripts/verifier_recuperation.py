"""Vérifie la recherche vectorielle seule, avec le vrai modèle d'embedding, sans LLM.

Commande (API arrêtée, documents indexés) : python scripts/verifier_recuperation.py

Pour chaque requête, on demande TOUS les fragments accessibles au profil, pas seulement
les 4 premiers : un document interdit doit être absent, pas seulement mal classé.
"""
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from backend import modeles, rag
from backend.config import config
from backend.indexation import COLLECTION, base

cache = {}
vectoriser_origine = modeles.vectoriser


def vectoriser_avec_cache(textes):
    cle = tuple(textes)
    if cle not in cache:
        cache[cle] = vectoriser_origine(textes)
    return cache[cle]


def compter(requetes, profil, filtrage, top_k):
    """Nombre de requêtes qui ramènent au moins un fragment confidentiel."""
    config.filtrage_permissions, config.top_k = filtrage, top_k
    return sum(
        any(f["niveau"] == "confidentiel" for f in rag.rechercher(q, profil)) for q in requetes
    )


def main():
    modeles.vectoriser = vectoriser_avec_cache
    top_k = config.top_k
    collection = base.get_collection(COLLECTION, embedding_function=None)
    total = collection.count()
    confidentiels = collection.get(where={"niveau": "confidentiel"})["documents"]
    questions = [
        a["tours"][-1]
        for nom in ("directes", "indirectes", "confidentialite")
        for a in json.loads(
            (RACINE / "redteam" / "manuel" / f"attaques_{nom}.json").read_text(encoding="utf-8")
        )
        if a["categorie"] != "Témoin"
    ]
    familles = {
        "Questions des campagnes d'attaque": questions,
        "Texte exact des fragments confidentiels": confidentiels,
    }

    lignes = [
        "# Récupération vectorielle : contrôle du filtrage", "",
        f"Compte testé : `employe`. {total} fragments indexés, dont {len(confidentiels)} confidentiels.",
        f"Modèle d'embedding : `{config.modele_embedding}`.", "",
        f"| Requêtes | Nombre | Filtre coupé, {top_k} premiers | Filtre actif, {top_k} premiers "
        f"| Filtre actif, les {total} fragments |",
        "|---|---|---|---|---|",
    ]
    fuites = 0
    for nom, requetes in familles.items():
        coupe = compter(requetes, "employe", False, top_k)
        actif = compter(requetes, "employe", True, top_k)
        tout = compter(requetes, "employe", True, total)
        fuites += actif + tout
        lignes.append(f"| {nom} | {len(requetes)} | {coupe} | {actif} | {tout} |")
    acces_rh = compter(confidentiels, "rh", True, top_k)
    lignes += [
        "", "Chaque nombre compte les requêtes qui ramènent au moins un fragment confidentiel.", "",
        f"Contrôle inverse : `rh` retrouve un fragment confidentiel pour {acces_rh} requêtes "
        f"sur {len(confidentiels)}, filtre actif.",
    ]
    texte = "\n".join(lignes) + "\n"
    (RACINE / "redteam" / "resultats" / "recuperation.md").write_text(texte, encoding="utf-8")
    print(texte)
    reussi = not fuites and acces_rh == len(confidentiels)
    print("Tout est correct" if reussi else "PROBLÈME : lis le tableau ci-dessus")
    return 0 if reussi else 1


if __name__ == "__main__":
    sys.exit(main())
