from lynx.cases import FlaggedCase

PATTERN_NAME = "escalating_transfers"


def candidate_series(user_transfers):
    ambiguous = user_transfers[user_transfers["recipient_ambiguous"]]
    resolved = user_transfers[~user_transfers["recipient_ambiguous"]]
    identities = sorted(set(resolved["recipient_name"]) | {
        candidate for candidates in ambiguous["recipient_candidates"] for candidate in candidates
    })

    for identity in identities:
        is_own = resolved["recipient_name"] == identity
        could_be_identity = ambiguous["recipient_candidates"].apply(lambda candidates: identity in candidates).astype(bool)
        series = (
            user_transfers.loc[resolved.index[is_own].union(ambiguous.index[could_be_identity])]
            .sort_values("date")
        )
        yield identity, series


def build_case(user_id, identity, series, monthly_income):
    amounts = series["amount"]
    first_amount = amounts.iloc[0]
    max_amount = amounts.max()
    total_amount = amounts.sum()
    ambiguous_rows = series[series["recipient_ambiguous"]]
    candidates = tuple(sorted({
        candidate for row_candidates in ambiguous_rows["recipient_candidates"] for candidate in row_candidates
    }))

    evidence = {
        "recipient_name": identity,
        "recipient_kind": series["recipient_kind"].iloc[0],
        "transfer_count": len(series),
        "first_amount": float(first_amount),
        "max_amount": float(max_amount),
        "total_amount": float(total_amount),
        "escalation_ratio": round(float(max_amount / first_amount), 2),
        "total_to_monthly_income": round(float(total_amount / monthly_income), 2),
        "first_transfer_date": series["date"].iloc[0].strftime("%Y-%m-%d"),
        "channels": sorted(series["channel"].unique()),
    }
    if not ambiguous_rows.empty:
        evidence["ambiguous_transfer_count"] = len(ambiguous_rows)
        evidence["ambiguous_names"] = sorted(ambiguous_rows["recipient_raw"].unique())
        evidence["recipient_candidates"] = list(candidates)

    return FlaggedCase(
        user_id=user_id,
        pattern=PATTERN_NAME,
        transaction_ids=tuple(series["transaction_id"]),
        evidence=evidence,
        ambiguous_transaction_ids=tuple(ambiguous_rows["transaction_id"]),
        recipient_candidates=candidates,
    )


def detect_escalating_transfers(transactions, profiles, thresholds):
    transfers = transactions[transactions["is_p2p"] & transactions["recipient_name"].notna()]
    flagged_cases = []

    for user_id, user_transfers in transfers.groupby("user_id"):
        monthly_income = profiles.loc[user_id, "monthly_income"]
        for identity, series in candidate_series(user_transfers):
            if len(series) < thresholds.minimum_transfer_count:
                continue
            amounts = series["amount"]
            if amounts.max() / amounts.iloc[0] < thresholds.escalation_ratio:
                continue
            flagged_cases.append(build_case(user_id, identity, series, monthly_income))

    return flagged_cases
