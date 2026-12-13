import argparse
from pathlib import Path

from vietfin_ai.datasets.synthetic import SEED
from vietfin_ai.datasets.validation import documents, validate

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    count = validate(Path("data/synthetic_transactions"), args.seed)
    docs = documents(Path("data/documents/demo.jsonl"))
    print(f"Validated {count} transactions in CSV and SQLite and {len(docs)} demo documents.")
