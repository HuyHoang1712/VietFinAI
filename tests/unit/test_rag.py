import pytest
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from vietfin_ai.rag.chunking import Chunk, Options, chunks
from vietfin_ai.rag.ingestion import ingest
from vietfin_ai.rag.loaders import Source, load


def test_pdf(tmp_path):
    pdf = PdfWriter()
    pdf.add_metadata({"/Title": "Demo"})
    pdf.add_blank_page(200, 200)
    page = pdf.add_blank_page(200, 200)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"): font})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 50 Td (Demo text) Tj ET")
    page.replace_contents(stream)
    path = tmp_path / "demo.pdf"
    pdf.write(path)
    (doc,) = load(path)
    (chunk,) = chunks(doc, Options())
    assert (chunk.page, chunk.text, chunk.metadata["title"]) == (2, "Demo text", "Demo")
    assert chunk.source == str(path)
    assert chunk.document_id == doc.document_id


def test_docx(tmp_path):
    path = tmp_path / "demo.docx"
    word = Document()
    word.core_properties.title = "Ví dụ"
    word.add_paragraph("  Học   phí ")
    word.add_table(1, 1).cell(0, 0).text = "100 VND"
    word.save(path)
    (doc,) = load(path)
    assert doc.pages == ["Học phí\n\n100 VND"]
    assert doc.metadata["title"] == "Ví dụ"


@pytest.mark.parametrize("strategy", ["fixed", "structure"])
def test_boundaries(strategy):
    text = "abcdef\n\nghijklmnopqrstuv"
    doc = Source(document_id="demo", source="example", metadata={}, pages=[text])
    parts = list(chunks(doc, Options(strategy=strategy, chunk_size=10, chunk_overlap=2)))
    assert parts[0].end == (8 if strategy == "structure" else 10)
    assert parts[-1].end == len(text)
    assert len({p.chunk_id for p in parts}) == len(parts)
    for prev, part in zip(parts, parts[1:], strict=False):
        assert part.start == prev.end - 2
        assert part.text == text[part.start : part.end]
        assert len(part.text) <= 10


@pytest.mark.parametrize(("size", "overlap"), [(0, 0), (3, 3), (4, -1)])
def test_bad_options(size, overlap):
    with pytest.raises(ValueError):
        Options(chunk_size=size, chunk_overlap=overlap)


@pytest.mark.parametrize(
    ("name", "data"),
    [("empty.txt", b" \n "), ("bad.pdf", b"broken"), ("bad.docx", b"broken"), ("bad.txt", b"\xff")],
)
def test_invalid_preserves_output(tmp_path, name, data):
    path = tmp_path / name
    path.write_bytes(data)
    output = tmp_path / "chunks.jsonl"
    output.write_text("previous")
    with pytest.raises(ValueError, match="unreadable"):
        ingest(path, output)
    assert output.read_text() == "previous"


def test_duplicates_and_repeatability(tmp_path):
    (tmp_path / "a.md").write_text("# Ví dụ\n\n**Hoàn tiền**")
    (tmp_path / "b.txt").write_text("Ví dụ\n\nHoàn   tiền")
    target = tmp_path / "out.jsonl"
    assert ingest(tmp_path, target) == 1
    original = target.read_bytes()
    row = Chunk.model_validate_json(original)
    assert row.metadata["title"] == "Ví dụ"
    assert row.text == "Ví dụ\n\nHoàn tiền"
    assert ingest(tmp_path, target) == 1
    assert target.read_bytes() == original


def test_demo_metadata_and_id_conflict(tmp_path):
    from pathlib import Path

    original = (Path(__file__).resolve().parents[2] / "data/documents/demo.jsonl").read_text()
    source = tmp_path / "demo.jsonl"
    output = tmp_path / "chunks.jsonl"
    source.write_text(original)
    assert ingest(source, output) == 7
    first = Chunk.model_validate_json(output.read_text().splitlines()[0])
    assert first.document_id == "demo-literacy"
    assert first.metadata["source_type"] == "fictional_demo"
    source.write_text(original + "\n" + original.splitlines()[0].replace("12 triệu", "13 triệu"))
    with pytest.raises(ValueError, match="Conflicting"):
        ingest(source, output)
