"""Build an atomic JSONL snapshot from a file or directory."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from .chunking import Options, chunks
from .loaders import LOADERS, load


def ingest(source: Path, output: Path, options: Options | None = None) -> int:
    if output.suffix.lower() != ".jsonl" or source.resolve() == output.resolve():
        raise ValueError("Choose a separate JSONL output")
    options = options or Options()
    paths = [source]
    if source.is_dir():
        paths = sorted(
            p
            for p in source.rglob("*")
            if p.is_file()
            and p.suffix.lower() in {*LOADERS, ".jsonl"}
            and p.resolve() != output.resolve()
        )
    seen = {}
    count = 0
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        snapshot = Path(temp) / "chunks.jsonl"
        with snapshot.open("w", encoding="utf-8") as stream:
            for path in paths:
                try:
                    docs = load(path)
                except Exception as exc:
                    # Parsers expose different exceptions. Keep their cause out of CLI logs.
                    raise ValueError(f"Empty, unsupported or unreadable document: {path}") from exc
                for doc in docs:
                    fingerprint = sha256("\f".join(doc.pages).encode()).digest()
                    if doc.document_id in seen:
                        if seen[doc.document_id] != fingerprint:
                            raise ValueError(f"Conflicting document ID in {path}")
                        continue
                    seen[doc.document_id] = fingerprint
                    for chunk in chunks(doc, options):
                        stream.write(chunk.model_dump_json() + "\n")
                        count += 1
        if not count:
            raise ValueError("No extractable documents")
        snapshot.replace(output)
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/documents"))
    parser.add_argument("--output", type=Path, default=Path("data/processed/chunks.jsonl"))
    parser.add_argument("--chunk-size", type=int, default=500)
    parser.add_argument("--chunk-overlap", type=int, default=60)
    parser.add_argument("--strategy", choices=["fixed", "structure"], default="structure")
    args = parser.parse_args()
    try:
        options = Options(
            chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap, strategy=args.strategy
        )
        count = ingest(args.input, args.output, options)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps({"chunks": count, "output": str(args.output)}))


if __name__ == "__main__":
    main()
