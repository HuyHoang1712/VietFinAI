"""Page-scoped character windows with optional natural boundaries."""

from collections.abc import Iterator
from hashlib import sha256
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from .loaders import Source


class Options(BaseModel, frozen=True):
    chunk_size: int = Field(default=500, gt=0)
    chunk_overlap: int = Field(default=60, ge=0)
    strategy: Literal["fixed", "structure"] = "structure"

    @model_validator(mode="after")
    def validate_overlap(self) -> Self:
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        return self


class Chunk(BaseModel):
    chunk_id: str
    document_id: str
    source: str
    metadata: dict[str, str]
    page: int
    start: int
    end: int
    text: str


def chunks(doc: Source, options: Options) -> Iterator[Chunk]:
    for page, text in enumerate(doc.pages, 1):
        start = 0
        while start < len(text):
            end = min(start + options.chunk_size, len(text))
            if options.strategy == "structure" and end < len(text):
                # Avoid tiny slices and guarantee progress even with high overlap.
                minimum = start + max(options.chunk_overlap, options.chunk_size // 2)
                for sep in ("\n\n", "\n", ". ", "? ", "! ", " "):
                    boundary = text.rfind(sep, minimum, end)
                    if boundary != -1:
                        end = boundary + len(sep)
                        break
            part = text[start:end]
            if part.strip():
                key = f"{doc.document_id}:{page}:{start}:{end}:{part}"
                yield Chunk(
                    chunk_id=sha256(key.encode()).hexdigest(),
                    document_id=doc.document_id,
                    source=doc.source,
                    metadata=doc.metadata,
                    page=page,
                    start=start,
                    end=end,
                    text=part,
                )
            if end == len(text):
                break
            start = end - options.chunk_overlap
