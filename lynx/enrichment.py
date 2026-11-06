import re

import pandas as pd

from lynx.names import resolve_recipients

P2P_CHANNELS = ["zelle", "venmo", "wire"]

TRANSFER_PATTERN = re.compile(
    r"^(?:ZELLE|VENMO|WIRE)\s+(?:PAYMENT\s+|PMT\s+|TRANSFER\s+)?(?:TO\s+)?(?P<recipient>.+)$"
)

RECIPIENT_COLUMNS = ["recipient_name", "recipient_candidates", "recipient_ambiguous", "recipient_kind"]


def enrich_transactions(transactions):
    enriched = transactions.copy()

    enriched["is_p2p"] = (
        enriched["channel"].str.lower().isin(P2P_CHANNELS)
        & (enriched["type"] == "debit")
    )

    p2p_descriptions = enriched.loc[enriched["is_p2p"], "raw_description"]
    enriched["recipient_raw"] = p2p_descriptions.str.extract(TRANSFER_PATTERN)["recipient"]

    recipient_values = {column: {} for column in RECIPIENT_COLUMNS}
    p2p_rows = enriched[enriched["is_p2p"] & enriched["recipient_raw"].notna()]
    for user_id, user_rows in p2p_rows.groupby("user_id"):
        resolutions = resolve_recipients(user_rows["recipient_raw"].unique().tolist())
        for index, raw_name in user_rows["recipient_raw"].items():
            resolution = resolutions[raw_name]
            recipient_values["recipient_name"][index] = resolution.name
            recipient_values["recipient_candidates"][index] = resolution.candidates
            recipient_values["recipient_ambiguous"][index] = resolution.is_ambiguous
            recipient_values["recipient_kind"][index] = resolution.kind

    for column, values in recipient_values.items():
        enriched[column] = pd.Series([values.get(index) for index in enriched.index], index=enriched.index, dtype=object)
    enriched["recipient_ambiguous"] = enriched["recipient_ambiguous"].eq(True)

    return enriched
