from dataclasses import dataclass

STRICT = "strict"
BROAD = "broad"


@dataclass(frozen=True)
class DetectionThresholds:
    minimum_transfer_count: int
    escalation_ratio: float
    forwarding_window_hours: int
    minimum_forwarded_share: float
    minimum_forwarded_pairs: int
    unusual_amount_multiplier: float
    spending_window_days: int
    spending_to_income_ratio: float


DETECTION_MODES = {
    STRICT: DetectionThresholds(
        minimum_transfer_count=3,
        escalation_ratio=2.0,
        forwarding_window_hours=48,
        minimum_forwarded_share=0.8,
        minimum_forwarded_pairs=2,
        unusual_amount_multiplier=3,
        spending_window_days=10,
        spending_to_income_ratio=1.0,
    ),
    BROAD: DetectionThresholds(
        minimum_transfer_count=3,
        escalation_ratio=1.5,
        forwarding_window_hours=72,
        minimum_forwarded_share=0.6,
        minimum_forwarded_pairs=1,
        unusual_amount_multiplier=3,
        spending_window_days=10,
        spending_to_income_ratio=0.5,
    ),
}

DEFAULT_DETECTION_MODE = BROAD


def thresholds_for(mode):
    if mode not in DETECTION_MODES:
        raise ValueError(f"Unknown detection mode {mode!r}; expected one of {sorted(DETECTION_MODES)}")
    return DETECTION_MODES[mode]


RULES_ONLY = "rules_only"
WITH_PROFILE = "with_profile"
WITHOUT_PROFILE = "without_profile"
PROMPT_VARIANTS = (WITH_PROFILE, WITHOUT_PROFILE)
PIPELINE_VARIANTS = (RULES_ONLY, *PROMPT_VARIANTS)

PRIMARY_MODEL = "gemini-3.5-flash"
COMPARISON_MODEL = "gemini-3.5-flash-lite"
TEMPERATURE = 0.0
MAXIMUM_RETRIES = 3
RETRY_WAIT_SECONDS = 10

RECENT_HISTORY_DAYS = 30

ALERT_CONFIDENCE_THRESHOLD = 0.6
DISMISS_CONFIDENCE_THRESHOLD = 0.8
