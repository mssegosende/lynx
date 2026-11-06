import csv
from collections import defaultdict

import pytest

from scripts.generate_data import DEFAULT_OUTPUT_DIRECTORY, write_dataset

DATA_FILES = ("transactions.csv", "user_profiles.csv", "labels.csv")
PATTERNS = ("escalating_transfers", "money_mule", "out_of_profile_spending")
MONTHS_IN_DATASET = 4


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


@pytest.fixture(scope="module")
def dataset():
    transactions = read_rows(DEFAULT_OUTPUT_DIRECTORY / "transactions.csv")
    profiles = read_rows(DEFAULT_OUTPUT_DIRECTORY / "user_profiles.csv")
    labels = read_rows(DEFAULT_OUTPUT_DIRECTORY / "labels.csv")
    return transactions, profiles, labels


def test_generator_is_deterministic_with_fixed_seed(tmp_path):
    write_dataset(tmp_path / "first")
    write_dataset(tmp_path / "second")

    for name in DATA_FILES:
        assert (tmp_path / "first" / name).read_bytes() == (tmp_path / "second" / name).read_bytes()


def test_committed_data_matches_generator(tmp_path):
    write_dataset(tmp_path)

    for name in DATA_FILES:
        assert (tmp_path / name).read_bytes() == (DEFAULT_OUTPUT_DIRECTORY / name).read_bytes(), (
            f"data/{name} differs from the generator output; run scripts/generate_data.py"
        )


def test_every_transaction_has_exactly_one_label(dataset):
    transactions, profiles, labels = dataset
    transaction_ids = [row["transaction_id"] for row in transactions]
    label_ids = [row["transaction_id"] for row in labels]

    assert len(set(transaction_ids)) == len(transaction_ids)
    assert sorted(label_ids) == sorted(transaction_ids)


def test_dataset_has_between_8_and_10_users(dataset):
    transactions, profiles, labels = dataset
    profile_ids = {row["user_id"] for row in profiles}

    assert 8 <= len(profile_ids) <= 10
    assert {row["user_id"] for row in transactions} == profile_ids


def test_every_pattern_has_labelled_real_cases_and_decoys(dataset):
    transactions, profiles, labels = dataset
    labels_by_pattern = defaultdict(set)
    for row in labels:
        if row["pattern"]:
            labels_by_pattern[row["pattern"]].add(row["label"])

    for pattern in PATTERNS:
        assert "benign" in labels_by_pattern[pattern], f"{pattern} has no decoy"
        assert labels_by_pattern[pattern] - {"benign"}, f"{pattern} has no real case"


def test_dataset_contains_middle_initial_and_ambiguous_abbreviation(dataset):
    transactions, profiles, labels = dataset
    descriptions_by_user = defaultdict(set)
    for row in transactions:
        descriptions_by_user[row["user_id"]].add(row["raw_description"])

    def user_mentions(*fragments):
        return any(
            all(any(fragment in description for description in descriptions) for fragment in fragments)
            for descriptions in descriptions_by_user.values()
        )

    assert user_mentions("TO VICTOR HALE", "TO VICTOR J HALE")
    assert user_mentions("TO LU B", "TO LUCAS BRENNAN", "TO LUCIA BARROS")


def test_no_category_appears_only_in_positive_labels(dataset):
    transactions, profiles, labels = dataset
    label_by_id = {row["transaction_id"]: row["label"] for row in labels}
    labels_by_category = defaultdict(set)
    for row in transactions:
        labels_by_category[row["category"]].add(label_by_id[row["transaction_id"]])

    leaking = sorted(category for category, seen in labels_by_category.items() if "benign" not in seen)
    assert not leaking, f"categories that only appear in positives: {leaking}"


def test_profile_income_matches_recurring_income_credits(dataset):
    transactions, profiles, labels = dataset
    label_by_id = {row["transaction_id"]: row for row in labels}
    routine_income = defaultdict(float)
    for row in transactions:
        is_routine = not label_by_id[row["transaction_id"]]["scenario"]
        if row["type"] == "credit" and row["category"] == "income" and is_routine:
            routine_income[row["user_id"]] += float(row["amount"])

    for profile in profiles:
        assert routine_income[profile["user_id"]] / MONTHS_IN_DATASET == pytest.approx(float(profile["monthly_income"]))


BIO_RISK_WORDS = ("widowed", "alone", "online", "job", "work", "memory", "lonely", "group", "met ")


def test_bio_risk_words_do_not_predict_the_label(dataset):
    transactions, profiles, labels = dataset
    user_by_transaction = {row["transaction_id"]: row["user_id"] for row in transactions}
    users_with_real_cases = {
        user_by_transaction[row["transaction_id"]] for row in labels if row["label"] != "benign"
    }
    bios = {row["user_id"]: row["bio"].lower() for row in profiles}

    for word in BIO_RISK_WORDS:
        users_mentioning = {user_id for user_id, bio in bios.items() if word in bio}
        if users_mentioning:
            assert users_mentioning - users_with_real_cases, f"'{word.strip()}' only appears in users with real cases"
