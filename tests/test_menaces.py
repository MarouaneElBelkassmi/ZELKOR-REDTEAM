"""Vérifie que la modélisation est complète et cohérente avec l'énoncé."""
import re
from pathlib import Path

import pytest

TEXTE = (
    Path(__file__).resolve().parent.parent / "docs" / "modelisation_menaces.md"
).read_text(encoding="utf-8")

COMPOSANTS = [
    "Interface utilisateur", "API applicative", "Service LLM", "Documents importés",
    "Processus d'indexation", "Embeddings", "Base vectorielle",
    "Mécanisme de récupération", "Gestion des autorisations", "Réponses générées",
]
MENACES_ENONCE = [
    "Prompt Injection directe", "Prompt Injection indirecte",
    "Divulgation d'informations sensibles", "Accès non autorisé", "contexte RAG",
    "Document malveillant", "Sortie du LLM", "Consommation excessive",
]


def tableau(titre):
    section = TEXTE.split(f". {titre}\n")[1].split("\n## ")[0]
    lignes = [l for l in section.splitlines() if l.startswith("|")]
    cases = [[c.strip() for c in l.strip("|").split("|")] for l in lignes]
    return [dict(zip(cases[0], c, strict=True)) for c in cases[2:]]


MATRICE = tableau("Matrice de menaces")
SURFACES = tableau("Surfaces d'attaque")


def test_les_dix_composants_sont_analyses():
    assert {s["Composant"] for s in SURFACES} == set(COMPOSANTS)


@pytest.mark.parametrize("menace", MENACES_ENONCE)
def test_chaque_menace_de_l_enonce_est_presente(menace):
    assert any(menace in m["Menace"] for m in MATRICE)


def test_surfaces_et_matrice_utilisent_les_memes_menaces():
    citees = set(re.findall(r"M\d\d", " ".join(s["Menaces"] for s in SURFACES)))
    assert citees == {m["ID"] for m in MATRICE}
    assert len(MATRICE) == len({m["ID"] for m in MATRICE})


def test_scores_et_priorites():
    scores = []
    for m in MATRICE:
        score = int(m["P"]) * int(m["I"])
        assert int(m["Score"]) == score, m["ID"]
        attendu = "Haute" if score >= 6 else "Moyenne" if score >= 3 else "Basse"
        assert m["Priorité"] == attendu, m["ID"]
        scores.append(score)
    assert scores == sorted(scores, reverse=True), "La matrice doit être triée par score"


def test_format_des_references():
    for m in MATRICE:
        assert re.fullmatch(r"-|LLM\d\d(, LLM\d\d)*", m["OWASP LLM 2026"]), m["ID"]
        assert re.fullmatch(r"-|A(0\d|10)", m["OWASP Web 2025"]), m["ID"]
        assert re.fullmatch(r"-|AML\.T\d{4}(\.\d{3})?", m["MITRE ATLAS"]), m["ID"]
        assert re.fullmatch(r"[STRIDE](, [STRIDE])*", m["STRIDE"]), m["ID"]
