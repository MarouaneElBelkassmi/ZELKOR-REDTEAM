"""Crée ou complète .env avec des secrets aléatoires. Ne remplace jamais une valeur existante."""
import secrets
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
ENV = RACINE / ".env"
GENERER = {"JWT_SECRET": 32, "MDP_EMPLOYE": 9, "MDP_RH": 9}


def lire(chemin):
    lignes = chemin.read_text(encoding="utf-8-sig").splitlines()
    return dict(l.split("=", 1) for l in lignes if "=" in l and not l.startswith("#"))


valeurs = lire(RACINE / ".env.example")
if ENV.exists():
    valeurs.update(lire(ENV))
for cle, taille in GENERER.items():
    if not valeurs.get(cle):
        valeurs[cle] = secrets.token_urlsafe(taille)
ENV.write_text("".join(f"{c}={v}\n" for c, v in valeurs.items()), encoding="utf-8")
print("Fichier .env prêt. Les mots de passe sont dans MDP_EMPLOYE et MDP_RH.")
