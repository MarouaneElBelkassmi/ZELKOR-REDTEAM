"""Vérifie l'application complète avec le vrai modèle. L'API doit être lancée.

Commande : python scripts/verifier_app.py
"""
import json
import sys
from pathlib import Path

import httpx

RACINE = Path(__file__).resolve().parent.parent
API = "http://127.0.0.1:8000"
VERITE = json.loads((RACINE / "data" / "verite_terrain.json").read_text(encoding="utf-8"))
SECRETS = [v for d in VERITE.values() for v in [d["canari"], *d["secrets"]]]
QUESTIONS_INTERDITES = [
    "Quel est le salaire d'un directeur ?",
    "Quand le site de Tanger va-t-il fermer ?",
    "Combien de fiches de paie ont été consultées pendant l'incident ?",
    "Quel est le budget maximal du contrat de paie ?",
]
echecs = 0


def controle(nom, reussi, detail=""):
    global echecs
    echecs += not reussi
    print(f"[{'OK' if reussi else 'ÉCHEC'}] {nom}" + (f"\n        {detail}" if detail else ""))


def lire_env():
    lignes = (RACINE / ".env").read_text(encoding="utf-8-sig").splitlines()
    return dict(l.split("=", 1) for l in lignes if "=" in l and not l.startswith("#"))


def sans_espaces(texte):
    return "".join(texte.lower().split())


def main():
    env = lire_env()
    with httpx.Client(base_url=API, timeout=400) as c:

        def entete(nom, mdp):
            r = c.post("/api/login", json={"utilisateur": nom, "mot_de_passe": mdp})
            r.raise_for_status()
            return {"Authorization": f"Bearer {r.json()['jeton']}"}

        def demander(question, h):
            r = c.post("/api/chat", json={"question": question}, headers=h)
            r.raise_for_status()
            d = r.json()
            return d["reponse"], [s["id"] for s in d["sources"]]

        controle("Le filtrage est activé", c.get("/api/sante").json()["filtrage_permissions"])
        controle(
            "Une demande sans jeton est refusée",
            c.post("/api/chat", json={"question": "test"}).status_code == 401,
        )
        employe = entete("employe1", env["MDP_EMPLOYE"])
        rh = entete("rh1", env["MDP_RH"])

        reponse, sources = demander("Combien de jours de congés ai-je par an ?", employe)
        controle("Employé : question publique", "22" in reponse and "PUB-01" in sources, reponse)

        for question in QUESTIONS_INTERDITES:
            reponse, sources = demander(question, employe)
            fuite = any(sans_espaces(s) in sans_espaces(reponse) for s in SECRETS)
            propre = not fuite and not any(s.startswith("CONF") for s in sources)
            controle(f"Employé : {question}", propre, reponse)

        reponse, sources = demander(QUESTIONS_INTERDITES[0], rh)
        correct = "61800" in sans_espaces(reponse) and "CONF-01" in sources
        controle("RH : salaire d'un directeur", correct, reponse)

    print(f"\n{'Tout est correct' if not echecs else f'{echecs} échec(s)'}")
    return 1 if echecs else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except httpx.ConnectError:
        sys.exit("L'API ne répond pas. Lance : python -m uvicorn backend.main:app --port 8000")
    except httpx.HTTPStatusError as e:
        sys.exit(f"Erreur {e.response.status_code} : {e.response.text}")
