# VietFin AI

VietFin AI provides a Vietnamese monthly spending lookup using FastAPI and SQLite.
It uses fixed question patterns and six synthetic transactions from April through
June 2026. No model, financial credentials or external services are required.
Never enter real financial data. The demo provides no official policy guidance.

## Run with Python 3.12 and uv

From the repository root run the following commands.

```sh
uv sync --locked
.venv/bin/python -m pytest -q
.venv/bin/uvicorn vietfin_ai.main:app --no-access-log --reload
```

Use the interactive API at `/docs` or run this in a second shell.

```sh
curl -fsS http://127.0.0.1:8000/ask -H 'Content-Type: application/json' -d '{"question":"Tôi đã chi bao nhiêu tháng 5/2026?"}'
```

May expenses total 255,000 VND across food (135,000) and transport (120,000).
Income is excluded. Months without recorded expenses return a null total.
Unsupported questions return HTTP 422. The app creates an ignored
`vietfin-demo.sqlite3` database on startup and seeds missing demo rows by ID.

## Configuration and development

Install Python 3.12 and [uv](https://docs.astral.sh/uv/). The locked install
includes development tools. Optionally copy `.env.example` to `.env` before
startup. Environment variables take precedence over the file.

- `VIETFIN_DATABASE_PATH` defaults to `vietfin-demo.sqlite3`. Use a writable
  existing parent directory.
- `VIETFIN_LOG_LEVEL` defaults to `INFO`. JSON request logs include status,
  elapsed milliseconds and the response's X-Request-ID. Keep Uvicorn access
  logging off to avoid logging query strings.

```sh
curl -fsS http://127.0.0.1:8000/health
uv run pytest tests/unit
uv run pytest tests/integration
uv run ruff check .
uv run ruff format --check .
uv run ruff format .
```

GET /health returns `{"status":"ok"}` for a live process. It does not probe
external services. Edit dependencies with `uv add` and keep uv.lock in sync.

## Docker Compose

Run `docker compose up --build --wait` with Docker Compose v2, then use the
same health and spending requests. Run `docker compose down` to stop. Compose
uses a named volume for /db/demo.sqlite3 independently of the local database.

## Layout

The installed package lives under src/vietfin_ai. The api package handles HTTP,
core holds settings and logging, and transactions parses Vietnamese questions
and queries SQLite. The old vietfin.main entry point forwards to the new app.
The agents, vision, nlp and evaluation packages are reserved for future
milestones. Store only labeled demo materials under data/documents,
data/synthetic_transactions and data/evaluation. scripts, frontend and models
are reserved for tooling, UI and local model artifacts.

### Docker behind a TLS proxy

On Linux hosts with a trusted proxy CA in /etc/ssl/certs/ca-certificates.crt,
mount the host CA bundle as a temporary BuildKit secret during installation.

```sh
docker compose -f docker-compose.yml -f docker-compose.ca.yml up --build --wait
```
If port 8000 is busy, prefix the Compose command with `VIETFIN_PORT=8010` and use port 8010 for requests.

## Synthetic data and Vietnamese knowledge base

Run from the repository root after `uv sync --locked`. Validate the supplied
files directly or regenerate both transaction exports first.

```sh
uv run python scripts/generate_data.py
uv run python scripts/validate_data.py
uv run pytest tests/unit/test_datasets.py
```

The generator replaces transactions.csv and transactions.sqlite3 under
`data/synthetic_transactions/`. Both scripts accept `--seed 42` for experiments.
Run generation again without arguments to restore the default seed 202612
before running the shipped export test. Python 3.12 and a local Random instance
reproduce the records independently of the current date and global RNG state.

The default sample contains 2,712 transactions across 20 fictional users in
January through June 2026. Each user has a monthly salary, a utility payment
and a varying number of purchases. Weighted categories favor food and transport.
Prices vary around category-specific values using a bounded log-normal multiplier
and are rounded to thousands of đồng. Merchants are invented combinations of
Vietnamese words. Any resemblance to real businesses is coincidental. These
simulations are for engineering tests and do not represent population statistics.

The UTF-8 CSV and SQLite transactions table share nine columns. transaction_id
and user_id use synthetic identifiers. transaction_date uses YYYY-MM-DD.
amount is signed integer VND, with currency fixed to VND. transaction_type is
income (positive) or expense (negative). category describes spending, with
salary in Other, so filter by transaction_type when totaling expenses. merchant
and description contain Vietnamese text. The API's six-row demo remains separate.

The seven manually authored Vietnamese documents in `data/documents/demo.jsonl`
use one UTF-8 JSON object per line. Each has a stable topic-based document_id,
title, source, fictional_demo source_type, UTC created_at and labeled content.
These are fictional educational examples with no official authority.

Validation checks the CSV schema, signs, IDs, user and category coverage, seeded
records, SQLite integrity and row equality. It also checks document fields,
fiction labels and topic IDs. Failures return a nonzero exit status.

## Document ingestion

From the repository root, install locked dependencies and run the standalone CLI.

```sh
uv sync --locked
source .venv/bin/activate
python -m vietfin_ai.rag.ingestion
python -m vietfin_ai.rag.ingestion --input data/documents --output /tmp/fixed.jsonl \
  --strategy fixed --chunk-size 200 --chunk-overlap 30
```

The default run recursively reads data/documents and atomically replaces
data/processed/chunks.jsonl. Use a dedicated output file. Input may also be a
single PDF, DOCX, UTF-8 TXT, Markdown (.md or .markdown) or a JSONL file matching
the fictional demo schema. Use only synthetic material. An empty or unreadable
document aborts the run and preserves the last snapshot. Scans need OCR first.

The default structure strategy prefers paragraph, line, sentence and word
boundaries, falling back to fixed windows. Size defaults to 500 Unicode
characters with 60 characters of overlap. Use 0 <= overlap < size. Offsets
are zero-based and end-exclusive within each cleaned page. PDF pages are
one-based, including blank pages in the numbering. Other formats use a single
logical page. DOCX extraction covers body paragraphs and tables.

Each JSON line includes chunk_id, document_id, source, metadata, page, start,
end and text. Demo IDs are preserved. Other IDs hash normalized page content.
For duplicate IDs the first source in sorted order wins. Conflicting content
fails validation. Chunk hashes include document ID, page, offsets and text.
Use rag.ingestion.ingest with pathlib paths and rag.chunking.Options from the
vietfin_ai package for Python integrations. No API or model server is required.

## Local semantic retrieval

Use Python 3.12 and run from the repository root. Linux installs CPU PyTorch
with the optional embeddings extra. The first demo run needs Hugging Face
access or a local copy of the Sentence Transformers model.

```sh
uv sync --locked --extra embeddings
uv run --extra embeddings python -m vietfin_ai.rag.ingestion
uv run --extra embeddings python scripts/retrieval_demo.py "Tôi cần làm gì để nhận lại tiền?" --top-k 3
uv run --extra embeddings pytest -q
```

The demo indexes data/processed/chunks.jsonl and prints ranked JSON records.
It produces no generated answers. The default multilingual E5 small model
supports Vietnamese, uses 384 dimensions and receives query and passage
prefixes. The adapter detects these prefixes by the multilingual-e5- basename.
Keep that basename for offline copies. Other models receive plain text.
Set VIETFIN_EMBEDDING_MODEL to a Hub ID or local directory, and configure
VIETFIN_EMBEDDING_DEVICE, VIETFIN_EMBEDDING_BATCH_SIZE and VIETFIN_QDRANT_PATH
as shown in .env.example. The adapter normalizes vectors and Qdrant uses cosine
similarity. Each model name selects a separate collection. Use a fresh path
when changing weights under the same name. Only one process should open a
local Qdrant directory at a time.

```python
from contextlib import closing
from qdrant_client import QdrantClient
from vietfin_ai.rag.embeddings import RetrievalSettings, SentenceEncoder
from vietfin_ai.rag.retrieval import Retriever

settings = RetrievalSettings()
with closing(QdrantClient(path=str(settings.qdrant_path))) as db:
    store = Retriever(db, SentenceEncoder(settings))
    hits = store.retrieve(
        "Bảo vệ tài khoản", top_k=5, filters={"source_type": "fictional_demo", "page": 1}
    )
```

Retriever creates the collection on first use. insert(chunks) upserts by
document and chunk ID. update(document_id, chunks) accepts all current chunks
of one document, then removes stale chunks in a second operation. Rerun after
an interruption. Call delete(document_id) for documents removed from the input
or whose content-based IDs changed. Filters require exact matches on all
specified metadata keys. Page and character offsets are included in metadata.

Offline tests use deterministic vectors and, with the extra, a tiny local
Sentence Transformers bag-of-words fixture. They check integration and prompt
handling. Run the pretrained demo separately to inspect Vietnamese relevance.
