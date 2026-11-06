import pandas as pd

from lynx.cases import FlaggedCase

PATTERN_NAME = "money_mule"


def find_forwarded_inflow(outflow, inflows, used_inflow_ids, thresholds):
    window_start = outflow.date - pd.Timedelta(hours=thresholds.forwarding_window_hours)
    candidates = inflows[(inflows["date"] >= window_start) & (inflows["date"] < outflow.date)]

    for inflow in candidates.sort_values("date", ascending=False).itertuples():
        if inflow.transaction_id in used_inflow_ids:
            continue
        forwarded_share = outflow.amount / inflow.amount
        if thresholds.minimum_forwarded_share <= forwarded_share <= 1:
            return inflow

    return None


def find_forwarded_pairs(user_transactions, thresholds):
    inflows = user_transactions[user_transactions["type"] == "credit"]
    outflows = user_transactions[user_transactions["is_p2p"]].sort_values("date")

    pairs = []
    used_inflow_ids = set()
    for outflow in outflows.itertuples():
        inflow = find_forwarded_inflow(outflow, inflows, used_inflow_ids, thresholds)
        if inflow is not None:
            used_inflow_ids.add(inflow.transaction_id)
            pairs.append((inflow, outflow))

    return sorted(pairs, key=lambda pair: pair[0].date)


def detect_money_mule(transactions, profiles, thresholds):
    flagged_cases = []

    for user_id, user_transactions in transactions.groupby("user_id"):
        forwarded_pairs = find_forwarded_pairs(user_transactions, thresholds)
        if len(forwarded_pairs) < thresholds.minimum_forwarded_pairs:
            continue

        transaction_ids = []
        for inflow, outflow in forwarded_pairs:
            transaction_ids.extend([inflow.transaction_id, outflow.transaction_id])

        total_inflow = sum(inflow.amount for inflow, outflow in forwarded_pairs)
        total_forwarded = sum(outflow.amount for inflow, outflow in forwarded_pairs)
        hours_to_forward = [
            (outflow.date - inflow.date).total_seconds() / 3600
            for inflow, outflow in forwarded_pairs
        ]
        monthly_income = profiles.loc[user_id, "monthly_income"]

        flagged_cases.append(
            FlaggedCase(
                user_id=user_id,
                pattern=PATTERN_NAME,
                transaction_ids=tuple(transaction_ids),
                evidence={
                    "pair_count": len(forwarded_pairs),
                    "inflow_sources": sorted({inflow.raw_description for inflow, outflow in forwarded_pairs}),
                    "outflow_recipients": sorted({outflow.recipient_name for inflow, outflow in forwarded_pairs}),
                    "total_inflow": float(total_inflow),
                    "total_forwarded": float(total_forwarded),
                    "forwarded_share": round(float(total_forwarded / total_inflow), 2),
                    "max_hours_to_forward": round(max(hours_to_forward), 1),
                    "inflow_to_monthly_income": round(float(total_inflow / monthly_income), 2),
                },
            )
        )

    return flagged_cases
