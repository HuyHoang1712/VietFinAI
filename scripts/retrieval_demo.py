"""Index the demo corpus and print ranked Vietnamese search results."""

import argparse
from contextlib import closing
from itertools import groupby
from pathlib import Path

from qdrant_client import QdrantClient

from vietfin_ai.rag.chunking import Chunk
from vietfin_ai.rag.embeddings import RetrievalSettings, SentenceEncoder
from vietfin_ai.rag.retrieval import Retriever


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="?", default="Làm sao để theo dõi khoản hoàn tiền?")
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()
    settings = RetrievalSettings()
    encoder = SentenceEncoder(settings)
    rows = Path("data/processed/chunks.jsonl").read_text(encoding="utf-8").splitlines()
    chunks = sorted((Chunk.model_validate_json(row) for row in rows), key=lambda c: c.document_id)
    with closing(QdrantClient(path=str(settings.qdrant_path))) as client:
        store = Retriever(client, encoder)
        for doc, group in groupby(chunks, key=lambda c: c.document_id):
            store.update(doc, list(group))
        for result in store.retrieve(args.query, args.top_k):
            print(result.model_dump_json())


if __name__ == "__main__":
    main()
