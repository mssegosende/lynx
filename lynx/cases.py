from dataclasses import dataclass


@dataclass(frozen=True)
class FlaggedCase:
    user_id: str
    pattern: str
    transaction_ids: tuple
    evidence: dict
