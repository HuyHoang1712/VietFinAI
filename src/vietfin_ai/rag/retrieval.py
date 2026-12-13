"""Cosine retrieval over ingestion chunks using local or injected Qdrant."""

from hashlib import sha256
from math import isfinite
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel
from qdrant_client import QdrantClient, models

from .chunking import Chunk
from .embeddings import Encoder


class Result(BaseModel):
    chunk_id: str
    document_id: str
    content: str
    source: str
    similarity_score: float
    metadata: dict[str, str | int]


def condition(key: str, value: str | int) -> models.FieldCondition:
    return models.FieldCondition(key=key, match=models.MatchValue(value=value))


class Retriever:
    def __init__(self, client: QdrantClient, encoder: Encoder):
        self.client = client
        self.encoder = encoder
        fingerprint = sha256(encoder.name.encode()).hexdigest()[:16]
        self.collection = f"vietfin_{fingerprint}"
        self.create_collection()

    def create_collection(self) -> None:
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                self.collection,
                vectors_config=models.VectorParams(
                    size=self.encoder.dimension, distance=models.Distance.COSINE
                ),
            )
        config = self.client.get_collection(self.collection).config.params.vectors
        if (
            not isinstance(config, models.VectorParams)
            or config.size != self.encoder.dimension
            or config.distance != models.Distance.COSINE
        ):
            raise ValueError("Incompatible embedding collection")

    def _vectors(self, texts: list[str], *, query: bool = False) -> list[list[float]]:
        if any(not text.strip() for text in texts):
            raise ValueError("Blank embedding input")
        vectors = self.encoder.encode(texts, query=query)
        if len(vectors) != len(texts) or any(
            len(v) != self.encoder.dimension or not any(v) or not all(map(isfinite, v))
            for v in vectors
        ):
            raise ValueError("Invalid embedding batch")
        return vectors

    def insert(self, chunks: list[Chunk]) -> None:
        """Idempotent upsert by document and chunk ID."""
        if not chunks:
            return
        points = []
        for chunk, vector in zip(chunks, self._vectors([c.text for c in chunks]), strict=True):
            payload = dict(
                document_id=chunk.document_id,
                chunk_id=chunk.chunk_id,
                source=chunk.source,
                content=chunk.text,
                metadata={
                    **chunk.metadata,
                    "page": chunk.page,
                    "start": chunk.start,
                    "end": chunk.end,
                },
            )
            key = uuid5(uuid5(NAMESPACE_URL, chunk.document_id), chunk.chunk_id)
            points.append(models.PointStruct(id=str(key), vector=vector, payload=payload))
        self.client.upsert(self.collection, points=points, wait=True)

    def update(self, document_id: str, chunks: list[Chunk]) -> None:
        """Replace a whole document, pruning old chunks only after successful upsert."""
        if not chunks or any(c.document_id != document_id for c in chunks):
            raise ValueError("Expected all chunks of one document")
        self.insert(chunks)
        stale = models.Filter(
            must=[condition("document_id", document_id)],
            must_not=[
                models.FieldCondition(
                    key="chunk_id", match=models.MatchAny(any=[c.chunk_id for c in chunks])
                )
            ],
        )
        self.client.delete(self.collection, points_selector=stale, wait=True)

    def delete(self, document_id: str) -> None:
        selector = models.Filter(must=[condition("document_id", document_id)])
        self.client.delete(self.collection, points_selector=selector, wait=True)

    def retrieve(
        self, query: str, top_k: int = 5, *, filters: dict[str, str | int] | None = None
    ) -> list[Result]:
        if top_k < 1:
            raise ValueError("top_k must be positive")
        where = (
            models.Filter(must=[condition(f"metadata.{k}", v) for k, v in filters.items()])
            if filters
            else None
        )
        hits = self.client.query_points(
            self.collection,
            query=self._vectors([query], query=True)[0],
            limit=top_k,
            query_filter=where,
            with_payload=True,
        ).points
        return [Result(similarity_score=p.score, **(p.payload or {})) for p in hits]
