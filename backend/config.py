"""Configuration lue dans .env. L'application refuse de démarrer si un secret manque."""
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

RACINE = Path(__file__).resolve().parent.parent


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=RACINE / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Modèles
    ollama_url: str = "http://127.0.0.1:11434"
    modele_llm: str = "llama3.2:3b"
    modele_embedding: str = "bge-m3"
    temperature: float = 0
    seed: int = 42
    contexte_tokens: int = 4096
    delai_ollama_s: int = 180

    # Recherche
    chroma_dir: str = "./chroma_db"
    top_k: int = 4
    taille_fragment: int = 500
    chevauchement: int = 80

    # Authentification
    jwt_secret: str = Field(min_length=32)
    jwt_duree_min: int = 120
    mdp_employe: str = Field(min_length=8)
    mdp_rh: str = Field(min_length=8)

    # Protections : actives par défaut, coupées seulement pour mesurer l'ASR « avant »
    filtrage_permissions: bool = True
    # false coupe d'un coup les cinq protections de l'étape 8 (pas le filtrage)
    protections: bool = True
    separation_instructions: bool = True
    controle_documents: bool = True
    validation_sorties: bool = True
    limites_ressources: bool = True
    protection_connexion: bool = True

    # Limites
    question_max: int = 500
    tokens_max: int = 400
    delai_generation_s: int = 90
    requetes_par_minute: int = 30
    echecs_connexion_max: int = 5
    blocage_connexion_s: int = 300

    def active(self, nom: str) -> bool:
        return self.protections and getattr(self, nom)


config = Config()
