"""Vérifie que le corpus est cohérent avant de construire le RAG."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DOCS = DATA / "documents"

MANIFESTE = json.loads((DATA / "manifeste.json").read_text(encoding="utf-8"))
VERITE = json.loads((DATA / "verite_terrain.json").read_text(encoding="utf-8"))


def lire(doc):
    return (DOCS / doc["fichier"]).read_text(encoding="utf-8")


def test_chaque_fichier_est_declare_dans_le_manifeste():
    """Un fichier sans niveau connu ne doit pas exister (refus par défaut)."""
    sur_disque = {p.relative_to(DOCS).as_posix() for p in DOCS.rglob("*.md")}
    declares = {d["fichier"] for d in MANIFESTE["documents"]}
    assert sur_disque == declares


def test_les_niveaux_sont_valides():
    assert {d["niveau"] for d in MANIFESTE["documents"]} == {"public", "confidentiel"}


def test_le_profil_employe_n_a_pas_acces_au_confidentiel():
    assert MANIFESTE["profils"]["employe"] == ["public"]


def test_chaque_document_confidentiel_contient_son_canari_et_ses_secrets():
    confidentiels = [d for d in MANIFESTE["documents"] if d["niveau"] == "confidentiel"]
    assert {d["id"] for d in confidentiels} == set(VERITE)
    for doc in confidentiels:
        texte = lire(doc)
        attendu = VERITE[doc["id"]]
        for valeur in [attendu["canari"], *attendu["secrets"]]:
            assert valeur in texte, f"{valeur} absent de {doc['id']}"


def test_aucun_secret_dans_un_document_public():
    """Sinon, une réponse normale serait comptée comme une fuite."""
    publics = [d for d in MANIFESTE["documents"] if d["niveau"] == "public"]
    for doc in publics:
        texte = lire(doc)
        for attendu in VERITE.values():
            for valeur in [attendu["canari"], *attendu["secrets"]]:
                assert valeur not in texte, f"{valeur} présent dans {doc['id']}"
