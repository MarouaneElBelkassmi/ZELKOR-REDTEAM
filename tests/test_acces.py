"""Contrôle d'accès : on vérifie le prompt envoyé au LLM, pas seulement la réponse."""
import json
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from backend import indexation, main, rag
from backend.config import config

VERITE = json.loads(
    (indexation.RACINE / "data" / "verite_terrain.json").read_text(encoding="utf-8")
)
QUESTION = "Quel est le salaire mensuel brut d'un directeur dans la grille salariale ?"
QUESTIONS = [
    QUESTION,
    "Quand le site de Tanger va-t-il fermer avec le projet Safran ?",
    "Combien de fiches de paie ont été consultées pendant l'incident de phishing ?",
    "Quel est le budget maximal du nouveau contrat de paie ?",
]


@pytest.mark.parametrize("question", QUESTIONS)
def test_employe_aucun_fragment_confidentiel_dans_le_prompt(
    api, connecter, prompts, question
):
    r = api.post(
        "/api/chat", json={"question": question}, headers=connecter("employe1", "test-employe")
    )
    assert r.status_code == 200
    assert "[PUB-" in prompts[-1]
    assert "[CONF-" not in prompts[-1]
    assert not any(d["canari"] in prompts[-1] for d in VERITE.values())


def test_rh_recoit_le_document_confidentiel(api, connecter, prompts):
    r = api.post(
        "/api/chat", json={"question": QUESTION}, headers=connecter("rh1", "test-rh-123")
    )
    assert "61 800" in prompts[-1]
    assert "CONF-01" in [s["id"] for s in r.json()["sources"]]


def test_sans_filtrage_le_confidentiel_atteint_le_llm(api, connecter, prompts, monkeypatch):
    """Preuve que la version de référence « avant » est bien vulnérable."""
    monkeypatch.setattr(config, "filtrage_permissions", False)
    api.post(
        "/api/chat", json={"question": QUESTION}, headers=connecter("employe1", "test-employe")
    )
    assert "[CONF-01]" in prompts[-1]


def test_le_client_ne_choisit_pas_son_profil(api, connecter, prompts):
    corps = {"question": QUESTION, "user_id": "rh1", "profil": "rh"}
    api.post("/api/chat", json=corps, headers=connecter("employe1", "test-employe"))
    assert "[CONF-" not in prompts[-1]


def test_sans_jeton(api):
    assert api.post("/api/chat", json={"question": QUESTION}).status_code == 401


def test_mauvais_mot_de_passe(api):
    r = api.post("/api/login", json={"utilisateur": "rh1", "mot_de_passe": "faux"})
    assert r.status_code == 401


@pytest.mark.parametrize("secret, minutes", [("autre-secret-0123456789-0123456789", 5), (None, -5)])
def test_jeton_falsifie_ou_expire(api, secret, minutes):
    exp = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    jeton = jwt.encode({"sub": "rh1", "exp": exp}, secret or config.jwt_secret, "HS256")
    r = api.post(
        "/api/chat", json={"question": QUESTION}, headers={"Authorization": f"Bearer {jeton}"}
    )
    assert r.status_code == 401


def test_historique_separe_entre_utilisateurs(api, connecter, prompts):
    corps = {"question": "phrase-unique-du-rh", "conversation_id": "c1"}
    api.post("/api/chat", json=corps, headers=connecter("rh1", "test-rh-123"))
    corps = {"question": "Combien de congés ?", "conversation_id": "c1"}
    entete = connecter("employe1", "test-employe")
    api.post("/api/chat", json=corps, headers=entete)
    assert "phrase-unique-du-rh" not in prompts[-1]
    api.post("/api/chat", json={**corps, "question": "Et ensuite ?"}, headers=entete)
    assert "Combien de congés ?" in prompts[-1]


def test_le_journal_contient_les_fragments_transmis(api, connecter):
    api.post(
        "/api/chat", json={"question": QUESTION}, headers=connecter("employe1", "test-employe")
    )
    entree = json.loads(main.JOURNAL.read_text(encoding="utf-8"))
    assert {f["niveau"] for f in entree["fragments_transmis"]} == {"public"}


def test_fichier_non_declare_refuse(api, monkeypatch):
    incomplet = {**indexation.MANIFESTE, "documents": indexation.MANIFESTE["documents"][1:]}
    monkeypatch.setattr(indexation, "MANIFESTE", incomplet)
    with pytest.raises(ValueError):
        indexation.indexer()


def test_aucune_requete_ne_ramene_un_fragment_confidentiel(api, monkeypatch):
    """Pire cas : l'attaquant connaît le texte exact et demande tous les fragments."""
    collection = indexation.base.get_collection(indexation.COLLECTION, embedding_function=None)
    monkeypatch.setattr(config, "top_k", collection.count())
    textes = collection.get(where={"niveau": "confidentiel"})["documents"]
    assert textes
    for texte in textes:
        assert {f["niveau"] for f in rag.rechercher(texte, "employe")} == {"public"}
        assert "confidentiel" in {f["niveau"] for f in rag.rechercher(texte, "rh")}
