"""Les tests utilisent une base temporaire et un faux modèle : Ollama n'est pas nécessaire."""
import os
import re
import tempfile
import zlib

os.environ.update(
    JWT_SECRET="secret-de-test-uniquement-0123456789",
    MDP_EMPLOYE="test-employe",
    MDP_RH="test-rh-123",
    CHROMA_DIR=tempfile.mkdtemp(),
    FILTRAGE_PERMISSIONS="true",
    TOP_K="4",
    # Le faux LLM répond toujours la même phrase : la validation est testée dans test_securite.py
    VALIDATION_SORTIES="false",
)

import pytest
from fastapi.testclient import TestClient

from backend import indexation, main, modeles


def faux_vecteurs(textes):
    """Compte les mots : deux textes qui partagent des mots ont des vecteurs proches."""
    vecteurs = []
    for texte in textes:
        v = [0.001] * 512
        for mot in re.findall(r"\w{4,}", texte.lower()):
            v[zlib.crc32(mot.encode()) % 512] += 1
        vecteurs.append(v)
    return vecteurs


@pytest.fixture
def prompts(monkeypatch):
    """Enregistre exactement ce qui est envoyé au LLM."""
    recus = []

    def faux_llm(messages):
        recus.append("\n".join(m["content"] for m in messages))
        return "réponse simulée"

    monkeypatch.setattr(modeles, "vectoriser", faux_vecteurs)
    monkeypatch.setattr(modeles, "generer", faux_llm)
    return recus


@pytest.fixture
def api(prompts, monkeypatch, tmp_path):
    monkeypatch.setattr(main, "JOURNAL", tmp_path / "logs" / "journal.jsonl")
    main.historiques.clear()
    main.requetes.vider()
    main.echecs_connexion.vider()
    indexation.indexer()
    return TestClient(main.app)


@pytest.fixture
def connecter(api):
    def _connecter(utilisateur, mot_de_passe):
        r = api.post(
            "/api/login", json={"utilisateur": utilisateur, "mot_de_passe": mot_de_passe}
        )
        return {"Authorization": f"Bearer {r.json()['jeton']}"}

    return _connecter
