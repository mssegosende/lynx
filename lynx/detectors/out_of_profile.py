import pandas as pd

from lynx.cases import FlaggedCase

PATTERN_NAME = "out_of_profile_spending"

CARD_CHANNEL = "POS"


def location_code(description):
    last_word = description.split()[-1]
    return last_word if len(last_word) == 2 and last_word.isalpha() else None


def has_online_marker(description):
    return any(word == "ONLINE" or word.startswith("WWW.") or word.endswith(".COM") for word in description.split())


def is_card_not_present(description):
    return has_online_marker(description) or location_code(description) is None


def home_location_code(profile_location):
    return profile_location.split(",")[-1].strip()


def find_heaviest_window(charges, window_days):
    heaviest_window = charges.iloc[0:0]

    for start_date in charges["date"]:
        window_end = start_date + pd.Timedelta(days=window_days)
        window = charges[(charges["date"] >= start_date) & (charges["date"] < window_end)]
        if window["amount"].sum() > heaviest_window["amount"].sum():
            heaviest_window = window

    return heaviest_window


def find_incident_charges(user_spending, heaviest_window, home_code, window_days):
    window_start = heaviest_window["date"].min()
    window_end = window_start + pd.Timedelta(days=window_days)
    card_charges = user_spending[user_spending["channel"] == CARD_CHANNEL]
    candidates = card_charges[
        (card_charges["date"] >= window_start)
        & (card_charges["date"] < window_end)
        & ~card_charges["transaction_id"].isin(heaviest_window["transaction_id"])
    ]
    flagged_descriptions = heaviest_window.loc[heaviest_window["channel"] == CARD_CHANNEL, "raw_description"]

    away_codes = {location_code(description) for description in flagged_descriptions} - {None, home_code}
    is_away_incident = candidates["raw_description"].apply(lambda description: location_code(description) in away_codes)

    is_online_incident = pd.Series(False, index=candidates.index)
    if any(is_card_not_present(description) for description in flagged_descriptions):
        known_merchants = set(card_charges.loc[card_charges["date"] < window_start, "raw_description"])
        is_online_incident = candidates["raw_description"].apply(
            lambda description: is_card_not_present(description) and description not in known_merchants
        )

    return candidates[is_away_incident.astype(bool) | is_online_incident.astype(bool)]


def detect_out_of_profile_spending(transactions, profiles, thresholds):
    spending = transactions[(transactions["type"] == "debit") & (~transactions["is_p2p"])]
    flagged_cases = []

    for user_id, user_spending in spending.groupby("user_id"):
        typical_charge = user_spending["amount"].median()
        unusual_charges = user_spending[
            user_spending["amount"] >= thresholds.unusual_amount_multiplier * typical_charge
        ].sort_values("date")

        heaviest_window = find_heaviest_window(unusual_charges, thresholds.spending_window_days)
        window_total = heaviest_window["amount"].sum()
        profile = profiles.loc[user_id]
        if heaviest_window.empty or window_total < thresholds.spending_to_income_ratio * profile["monthly_income"]:
            continue

        incident_charges = find_incident_charges(
            user_spending, heaviest_window, home_location_code(profile["location"]), thresholds.spending_window_days
        )
        case_charges = pd.concat([heaviest_window, incident_charges]).sort_values("date")

        flagged_cases.append(
            FlaggedCase(
                user_id=user_id,
                pattern=PATTERN_NAME,
                transaction_ids=tuple(case_charges["transaction_id"]),
                evidence={
                    "charge_count": len(case_charges),
                    "unusual_charge_count": len(heaviest_window),
                    "incident_charge_count": len(incident_charges),
                    "window_start": heaviest_window["date"].min().strftime("%Y-%m-%d"),
                    "window_end": case_charges["date"].max().strftime("%Y-%m-%d"),
                    "window_total": float(window_total),
                    "case_total": float(case_charges["amount"].sum()),
                    "typical_charge": round(float(typical_charge), 2),
                    "largest_charge": float(heaviest_window["amount"].max()),
                    "window_to_monthly_income": round(float(window_total / profile["monthly_income"]), 2),
                    "locations": sorted({location_code(description) for description in case_charges["raw_description"]} - {None}),
                    "online_charge_count": int(case_charges["raw_description"].apply(has_online_marker).sum()),
                    "merchants": case_charges["raw_description"].tolist(),
                },
            )
        )

    return flagged_cases
