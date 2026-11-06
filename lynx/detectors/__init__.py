from lynx.detectors.escalating import detect_escalating_transfers
from lynx.detectors.money_mule import detect_money_mule

DETECTORS = [
    detect_escalating_transfers,
    detect_money_mule,
]
