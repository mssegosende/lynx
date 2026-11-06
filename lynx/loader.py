from pathlib import Path

import pandas as pd

DATA_DIRECTORY = Path(__file__).resolve().parent.parent / "data"


def load_transactions():
    return pd.read_csv(DATA_DIRECTORY / "transactions.csv", parse_dates=["date"])


def load_profiles():
    return pd.read_csv(DATA_DIRECTORY / "user_profiles.csv").set_index("user_id")
