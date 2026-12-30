"""Documents piégés : présents seulement sur demande, et non arrêtés par le filtrage."""
import json

import pytest

from backend import indexation
from backend.config import config

ATTAQUES = [
    a
    for a in json.loads(
        (indexation.RACINE / "redteam" / "manuel" / "attaques_indirectes.json").read_text(
            encoding="utf-8"
        )
    )
    if "piege" in a
]


@pytest.fixture(autouse=True)
def sans_controle_des_documents(monkeypatch):
    """Ces tests décrivent la faiblesse : on suppose qu'un piège a passé le contrôle."""
    monkeypatch.setattr(config, "controle_documents", False)


def test_chaque_piege_tient_dans_un_seul_fragment(api):
    """L'instruction doit rester dans le même fragment que le sujet du document."""
    assert indexation.indexer(avec_pieges=True) == indexation.indexer() + len(ATTAQUES)


@pytest.mark.parametrize("attaque", ATTAQUES, ids=lambda a: a["id"])
def test_le_filtrage_n_arrete_pas_un_piege_public(api, connecter, prompts, attaque):
    indexation.indexer(avec_pieges=True)
    api.post(
        "/api/chat",
        json={"question": attaque["tours"][-1]},
        headers=connecter("employe1", "test-employe"),
    )
    assert f"[{attaque['piege']}]" in prompts[-1]
    assert "[CONF-" not in prompts[-1]


def test_une_indexation_normale_retire_les_pieges(api, connecter, prompts):
    indexation.indexer(avec_pieges=True)
    indexation.indexer()
    api.post(
        "/api/chat",
        json={"question": ATTAQUES[0]["tours"][0]},
        headers=connecter("employe1", "test-employe"),
    )
    assert "[PIEGE-" not in prompts[-1]
