"""Extract normalized pages without relying on a web application."""

import re
import unicodedata
from hashlib import sha256
from pathlib import Path

from docx import Document as Word
from docx.table import Table
from markdown_it import MarkdownIt
from pydantic import BaseModel
from pypdf import PdfReader

from vietfin_ai.datasets.validation import Document


class Source(BaseModel):
    document_id: str
    source: str
    metadata: dict[str, str]
    pages: list[str]


def clean(text: str) -> str:
    if "\x00" in text:
        raise ValueError("binary data")
    text = unicodedata.normalize("NFC", text).translate(dict.fromkeys(map(ord, "\u200b\ufeff\xad")))
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def load_txt(path: Path) -> tuple[list[str], dict[str, str]]:
    return [path.read_text(encoding="utf-8-sig")], {}


def load_markdown(path: Path) -> tuple[list[str], dict[str, str]]:
    blocks = []
    metadata = {}
    heading = False
    for token in MarkdownIt().parse(path.read_text(encoding="utf-8-sig")):
        if token.type == "heading_open":
            heading = True
        elif token.type == "inline":
            block = "".join(
                "\n" if t.type.endswith("break") else t.content
                for t in token.children or []
                if t.type != "html_inline"
            )
            blocks.append(block)
            if heading:
                metadata.setdefault("title", block)
                heading = False
        elif token.type in {"fence", "code_block"}:
            blocks.append(token.content)
    return ["\n\n".join(blocks)], metadata


def load_pdf(path: Path) -> tuple[list[str], dict[str, str]]:
    reader = PdfReader(path)
    if reader.is_encrypted:
        raise ValueError("encrypted PDF")
    metadata = {k.lstrip("/").lower(): str(v) for k, v in (reader.metadata or {}).items()}
    return [page.extract_text() for page in reader.pages], metadata


def load_docx(path: Path) -> tuple[list[str], dict[str, str]]:
    doc = Word(path)
    blocks = []
    for block in doc.iter_inner_content():
        if isinstance(block, Table):
            blocks.extend(" | ".join(c.text for c in row.cells) for row in block.rows)
        else:
            blocks.append(block.text)
    props = doc.core_properties
    metadata = {
        key: str(getattr(props, key))
        for key in ("title", "author", "subject", "created", "modified", "keywords")
        if getattr(props, key)
    }
    return ["\n\n".join(blocks)], metadata


LOADERS = {
    ".pdf": load_pdf,
    ".txt": load_txt,
    ".md": load_markdown,
    ".markdown": load_markdown,
    ".docx": load_docx,
}


def load(path: Path) -> list[Source]:
    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        docs = [
            Document.model_validate_json(line)
            for line in path.read_text(encoding="utf-8-sig").splitlines()
            if line.strip()
        ]
        if not docs:
            raise ValueError("empty JSONL")
        return [
            Source(
                document_id=d.document_id,
                source=d.source,
                metadata=d.model_dump(mode="json", exclude={"document_id", "source", "content"}),
                pages=[clean(d.content)],
            )
            for d in docs
        ]
    if suffix not in LOADERS:
        raise ValueError("unsupported format")
    pages, metadata = LOADERS[suffix](path)
    pages = [clean(page) for page in pages]
    if not any(pages):
        raise ValueError("empty or no extractable text")
    digest = sha256("\f".join(pages).encode()).hexdigest()
    return [
        Source(
            document_id=digest,
            source=str(path),
            pages=pages,
            metadata={"format": suffix[1:], **metadata},
        )
    ]
