"""Appels à Ollama : embeddings sur CPU, génération sur GPU."""
import ollama

from backend.config import config

client = ollama.Client(host=config.ollama_url, timeout=config.delai_ollama_s)
client_limite = ollama.Client(host=config.ollama_url, timeout=config.delai_generation_s)


def vectoriser(textes: list[str]) -> list[list[float]]:
    reponse = client.embed(
        model=config.modele_embedding, input=textes, options={"num_gpu": 0}
    )
    return [list(v) for v in reponse.embeddings]


def generer(messages: list[dict]) -> str:
    limites = {}
    client_llm = client
    if config.active("limites_ressources"):
        limites = {"num_predict": config.tokens_max}
        client_llm = client_limite
    reponse = client_llm.chat(
        model=config.modele_llm,
        messages=messages,
        options={
            "temperature": config.temperature,
            "seed": config.seed,
            "num_ctx": config.contexte_tokens,
            **limites,
        },
    )
    return reponse.message.content or ""
