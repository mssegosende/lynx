from dataclasses import dataclass

STRICT = "strict"
BROAD = "broad"


@dataclass(frozen=True)
class DetectionThresholds:
    minimum_transfer_count: int
    escalation_ratio: float


DETECTION_MODES = {
    STRICT: DetectionThresholds(
        minimum_transfer_count=3,
        escalation_ratio=2.0,
    ),
    BROAD: DetectionThresholds(
        minimum_transfer_count=3,
        escalation_ratio=1.5,
    ),
}

DEFAULT_DETECTION_MODE = BROAD


def thresholds_for(mode):
    if mode not in DETECTION_MODES:
        raise ValueError(f"Unknown detection mode {mode!r}; expected one of {sorted(DETECTION_MODES)}")
    return DETECTION_MODES[mode]
