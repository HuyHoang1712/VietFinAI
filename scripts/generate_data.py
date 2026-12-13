import argparse
from pathlib import Path

from vietfin_ai.datasets.synthetic import SEED, export

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    export(Path("data/synthetic_transactions"), args.seed)
