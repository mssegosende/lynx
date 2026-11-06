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


DETECTION_MODES = {
    STRICT: DetectionThresholds(
        minimum_transfer_count=3,
        escalation_ratio=2.0,
        forwarding_window_hours=48,
        minimum_forwarded_share=0.8,
        minimum_forwarded_pairs=2,
    ),
    BROAD: DetectionThresholds(
        minimum_transfer_count=3,
        escalation_ratio=1.5,
        forwarding_window_hours=72,
        minimum_forwarded_share=0.6,
        minimum_forwarded_pairs=1,
    ),
}

DEFAULT_DETECTION_MODE = BROAD


def thresholds_for(mode):
    if mode not in DETECTION_MODES:
        raise ValueError(f"Unknown detection mode {mode!r}; expected one of {sorted(DETECTION_MODES)}")
    return DETECTION_MODES[mode]
