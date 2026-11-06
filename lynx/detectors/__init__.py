from lynx.detectors.escalating import detect_escalating_transfers
from lynx.detectors.money_mule import detect_money_mule
from lynx.detectors.out_of_profile import detect_out_of_profile_spending

DETECTORS = [
    detect_escalating_transfers,
    detect_money_mule,
    detect_out_of_profile_spending,
]
