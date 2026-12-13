"""Sentence Transformers adapter with explicit retrieval prompts."""

from pathlib import Path
from typing import Protocol

from pydantic import PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict


class RetrievalSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VIETFIN_", env_file=".env", extra="ignore")
    embedding_model: str = "intfloat/multilingual-e5-small"
    embedding_device: str = "cpu"
    embedding_batch_size: PositiveInt = 16
    qdrant_path: Path = Path("data/qdrant")


class Encoder(Protocol):
    name: str
    dimension: int

    def encode(self, texts: list[str], *, query: bool = False) -> list[list[float]]: ...


class SentenceEncoder:
    def __init__(self, settings: RetrievalSettings):
        from sentence_transformers import SentenceTransformer

        self.name = settings.embedding_model
        self.batch_size = settings.embedding_batch_size
        self.model = SentenceTransformer(self.name, device=settings.embedding_device)
        dimension = self.model.get_embedding_dimension()
        if not dimension:
            raise ValueError("Unknown embedding dimension")
        self.dimension = dimension

    def encode(self, texts: list[str], *, query: bool = False) -> list[list[float]]:
        if not texts:
            return []
        if Path(self.name).name.startswith("multilingual-e5-"):
            prompt = "query: " if query else "passage: "
            texts = [prompt + t for t in texts]
        vectors = self.model.encode(
            texts,
            batch_size=self.batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return vectors.tolist()
