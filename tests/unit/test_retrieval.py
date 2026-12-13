from contextlib import closing
from math import hypot

import pytest
from qdrant_client import QdrantClient

from vietfin_ai.rag.chunking import Chunk
from vietfin_ai.rag.embeddings import RetrievalSettings, SentenceEncoder
from vietfin_ai.rag.retrieval import Retriever


class FixtureEncoder:
    name = "fixture"
    dimension = 2

    def encode(self, texts, *, query=False):
        return [[1.0, 0.0] if "hoàn" in text else [0.0, 1.0] for text in texts]


def item(doc: str, key: str, text: str) -> Chunk:
    return Chunk(
        document_id=doc,
        chunk_id=key,
        source="demo",
        metadata={"topic": doc},
        text=text,
        page=1,
        start=0,
        end=len(text),
    )


def test_persistent_search(tmp_path):
    rows = [item("refund", "a", "hoàn tiền"), item("safety", "b", "bảo mật")]
    with closing(QdrantClient(path=str(tmp_path))) as db:
        store = Retriever(db, FixtureEncoder())
        store.insert(rows)
        store.insert(rows)
    with closing(QdrantClient(path=str(tmp_path))) as db:
        store = Retriever(db, FixtureEncoder())
        hits = store.retrieve("hoàn")
        assert [h.chunk_id for h in hits] == ["a", "b"]
        assert hits[0].content == "hoàn tiền"
        assert hits[0].similarity_score == pytest.approx(1.0)
        assert len(store.retrieve("hoàn", 1)) == 1
        filtered = store.retrieve("hoàn", filters={"topic": "safety", "page": 1})
        assert [h.document_id for h in filtered] == ["safety"]
        assert not store.retrieve("hoàn", filters={"page": 2})


def test_replacement_and_deletion():
    with closing(QdrantClient(":memory:")) as db:
        store = Retriever(db, FixtureEncoder())
        store.insert([item("a", "1", "old"), item("a", "2", "old"), item("b", "3", "keep")])
        store.update("a", [item("a", "4", "hoàn tiền")])
        assert [h.chunk_id for h in store.retrieve("hoàn")] == ["4", "3"]
        store.delete("a")
        assert [h.chunk_id for h in store.retrieve("hoàn")] == ["3"]


def test_reject_invalid_inputs():
    with closing(QdrantClient(":memory:")) as db:
        model = FixtureEncoder()
        store = Retriever(db, model)
        with pytest.raises(ValueError):
            store.retrieve(" ")
        with pytest.raises(ValueError):
            store.retrieve("test", 0)
        model.dimension = 3
        with pytest.raises(ValueError, match="dimension|batch"):
            store.insert([item("a", "1", "text")])
        with pytest.raises(ValueError, match="Incompatible"):
            Retriever(db, model)


def test_local_sentence_transformer(tmp_path):
    st = pytest.importorskip("sentence_transformers")
    from sentence_transformers.sentence_transformer.modules import BoW

    model = st.SentenceTransformer(modules=[BoW(["hoàn", "tiền", "chi"])], device="cpu")
    model.save(str(tmp_path))
    encoder = SentenceEncoder(
        RetrievalSettings(embedding_model=str(tmp_path), embedding_batch_size=1)
    )
    vectors = encoder.encode(["hoàn tiền", "chi"])
    assert encoder.dimension == 3
    assert len(vectors) == 2
    assert all(len(v) == 3 and hypot(*v) == pytest.approx(1.0) for v in vectors)
    with closing(QdrantClient(":memory:")) as db:
        store = Retriever(db, encoder)
        store.insert([item("a", "1", "hoàn tiền"), item("b", "2", "chi")])
        assert store.retrieve("hoàn", 1)[0].document_id == "a"


def test_e5_prompts(monkeypatch):
    st = pytest.importorskip("sentence_transformers")
    from unittest.mock import MagicMock

    model = MagicMock()
    model.get_embedding_dimension.return_value = 384
    monkeypatch.setattr(st, "SentenceTransformer", lambda name, device: model)
    encoder = SentenceEncoder(
        RetrievalSettings(embedding_model="intfloat/multilingual-e5-small", embedding_batch_size=2)
    )
    encoder.encode(["A", "B"])
    encoder.encode(["C"], query=True)
    passage, query = model.encode.call_args_list
    assert passage.args[0] == ["passage: A", "passage: B"]
    assert query.args[0] == ["query: C"]
    assert passage.kwargs["normalize_embeddings"]
    assert passage.kwargs["batch_size"] == 2
