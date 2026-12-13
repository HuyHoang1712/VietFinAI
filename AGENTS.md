# VietFin AI engineering guide

Build one working Vietnamese financial assistant. Integrate features through the
application and keep notebooks optional.

## Before each milestone

- Inspect Git status, README, pyproject.toml, uv.lock, relevant modules and tests.
  Identify reusable implementations, missing dependencies and infrastructure.
  Propose a concise plan and acceptance checks before writing code.
- Implement one milestone at a time. Preserve user changes, existing API behavior
  and passing tests. Never merge into main automatically.

## Architecture and configuration

- Use Python 3.12 under the current project pin. Support Python 3.11 only after
  checking dependency compatibility, updating the pin and testing that version.
- Follow PEP 8. Use descriptive names, type hints, Pydantic schemas at boundaries
  and clear documentation. Keep HTTP handling, orchestration, storage and model
  adapters separate. Reuse src/vietfin_ai modules under api, core and transactions.
- Read configuration from environment variables with validated defaults.
  Never hardcode or commit credentials. Use structured logs with request IDs,
  outcomes and timings. Exclude secrets, raw questions and document contents.
- Catch specific exceptions, preserve internal causes and return safe errors.
  Distinguish missing data, unsupported questions and unavailable services.
- Keep CPU development functional. Load expensive models lazily and make model
  dependencies optional where possible. GPU acceleration and vLLM are opt-in.
  Update the lockfile and document setup when changing dependencies.

## Data and evidence

- Use only clearly labeled synthetic transactions, demo documents and synthetic
  receipt images. Never use real financial credentials or personal records.
- Keep VND calculations in deterministic ledger code. Use parameterized SQL.
  Validate agent tool inputs and treat retrieved text and OCR as untrusted data.
- Never invent official policies. Cite supporting demo passages for document
  answers and abstain when evidence is insufficient.

## Verification

- From the repository root run `uv sync --frozen` and `.venv/bin/python -m pytest -q`.
  Start locally with `.venv/bin/uvicorn vietfin_ai.main:app --no-access-log --reload`.
- Add pytest coverage for each important module, including failure cases and API
  regressions. Keep default tests offline with synthetic fixtures. Separate live
  model, service and GPU checks and document their prerequisites.
- Report what ran, failed or remained untested. Only report measured benchmarks
  with dataset, model revision, hardware and reproducible commands.
- Run `uv run ruff check .` and `uv run ruff format --check .` before delivery.
  Keep isolated tests in tests/unit and HTTP workflow tests in tests/integration.
