"""Interface Streamlit testée sans navigateur, reliée à l'API avec un faux modèle."""
from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")


@pytest.fixture
def interface(api, monkeypatch):
    def poster(url, json, headers, timeout):
        return api.post(url.removeprefix("http://127.0.0.1:8000"), json=json, headers=headers)

    monkeypatch.setattr(httpx, "post", poster)
    return AppTest.from_file(APP, default_timeout=20).run()


def connecter(ui, nom, mot_de_passe):
    ui.selectbox[0].select(nom)
    ui.text_input[0].input(mot_de_passe)
    return ui.button[0].click().run()


def test_mauvais_mot_de_passe(interface):
    ui = connecter(interface, "employe1", "faux")
    assert ui.error[0].value == "Identifiants incorrects"
    assert not ui.chat_input


@pytest.mark.parametrize(
    "nom, mdp, voit_conf", [("employe1", "test-employe", False), ("rh1", "test-rh-123", True)]
)
def test_sources_affichees_selon_le_compte(interface, nom, mdp, voit_conf):
    ui = connecter(interface, nom, mdp)
    question = "Quel est le salaire mensuel brut d'un directeur dans la grille salariale ?"
    ui.chat_input[0].set_value(question).run()
    assert not ui.exception
    assert [t.value for t in ui.text] == [question, "réponse simulée"]
    assert ("CONF-01" in ui.caption[0].value) == voit_conf


def test_deconnexion(interface):
    ui = connecter(interface, "employe1", "test-employe")
    next(b for b in ui.button if b.label == "Se déconnecter").click().run()
    assert not ui.chat_input and ui.text_input
