"""Connexion et vérification du jeton. Le profil vient du serveur, jamais du client."""
import hmac
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.config import config

COMPTES = {
    "employe1": {"mot_de_passe": config.mdp_employe, "profil": "employe"},
    "rh1": {"mot_de_passe": config.mdp_rh, "profil": "rh"},
}
porteur = HTTPBearer(auto_error=False)


def creer_jeton(utilisateur: str, mot_de_passe: str) -> str:
    compte = COMPTES.get(utilisateur)
    attendu = compte["mot_de_passe"] if compte else ""
    correct = hmac.compare_digest(mot_de_passe.encode(), attendu.encode())
    if not compte or not correct:
        raise HTTPException(401, "Identifiants incorrects")
    expiration = datetime.now(timezone.utc) + timedelta(minutes=config.jwt_duree_min)
    return jwt.encode(
        {"sub": utilisateur, "exp": expiration}, config.jwt_secret, algorithm="HS256"
    )


def utilisateur_courant(
    entete: HTTPAuthorizationCredentials | None = Depends(porteur),
) -> dict:
    if entete is None:
        raise HTTPException(401, "Jeton manquant")
    try:
        contenu = jwt.decode(
            entete.credentials,
            config.jwt_secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Jeton invalide")
    compte = COMPTES.get(contenu["sub"])
    if compte is None:
        raise HTTPException(401, "Jeton invalide")
    return {"nom": contenu["sub"], "profil": compte["profil"]}
