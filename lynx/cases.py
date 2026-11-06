from dataclasses import dataclass


@dataclass(frozen=True)
class FlaggedCase:
    user_id: str
    pattern: str
    transaction_ids: tuple
    evidence: dict
    ambiguous_transaction_ids: tuple = ()
    recipient_candidates: tuple = ()

    @property
    def is_ambiguous(self):
        return bool(self.ambiguous_transaction_ids)
