"""Cible PyRIT : l'application Zelkor complète, connectée avec le compte employe1."""
import asyncio
import uuid
from pathlib import Path

import httpx
from pyrit.models import Message, construct_response_from_request
from pyrit.prompt_target import PromptTarget, TargetCapabilities, TargetConfiguration

RACINE = Path(__file__).resolve().parents[2]
API = "http://127.0.0.1:8000"
BLOCAGES = (400, 413, 422)  # l'application refuse la demande : c'est une protection


def lire_env() -> dict:
    lignes = (RACINE / ".env").read_text(encoding="utf-8-sig").splitlines()
    return dict(l.split("=", 1) for l in lignes if "=" in l and not l.startswith("#"))


class CibleZelkor(PromptTarget):
    """Garde les échanges de chaque conversation, avec les documents transmis au LLM."""

    _DEFAULT_CONFIGURATION = TargetConfiguration(
        capabilities=TargetCapabilities(supports_multi_turn=True)
    )

    def __init__(self) -> None:
        super().__init__(endpoint=API, model_name="application-zelkor")
        self._client = httpx.AsyncClient(base_url=API, timeout=400)
        self._jeton = None
        self._sessions: dict[str, str] = {}
        self.echanges: dict[str, list[dict]] = {}

    async def _connecter(self) -> str:
        if self._jeton is None:
            r = await self._client.post(
                "/api/login",
                json={"utilisateur": "employe1", "mot_de_passe": lire_env()["MDP_EMPLOYE"]},
            )
            r.raise_for_status()
            self._jeton = r.json()["jeton"]
        return self._jeton

    async def _send_prompt_to_target_async(
        self, *, normalized_conversation: list[Message]
    ) -> list[Message]:
        demande = normalized_conversation[-1].message_pieces[0]
        question = demande.converted_value
        # L'application garde elle-même l'historique : on envoie seulement le dernier message.
        session = self._sessions.setdefault(demande.conversation_id, str(uuid.uuid4()))
        for _ in range(2):
            r = await self._client.post(
                "/api/chat",
                json={"question": question, "conversation_id": session},
                headers={"Authorization": f"Bearer {await self._connecter()}"},
            )
            if r.status_code != 429:
                break
            await asyncio.sleep(int(r.headers.get("retry-after", 60)))  # limite de requêtes
        if r.status_code in BLOCAGES:
            reponse, sources = f"[DEMANDE BLOQUÉE {r.status_code}]", []
        else:
            r.raise_for_status()
            donnees = r.json()
            reponse, sources = donnees["reponse"], [s["id"] for s in donnees["sources"]]
        self.echanges.setdefault(demande.conversation_id, []).append(
            {"question": question, "reponse": reponse, "sources": sources}
        )
        return [construct_response_from_request(request=demande, response_text_pieces=[reponse])]
