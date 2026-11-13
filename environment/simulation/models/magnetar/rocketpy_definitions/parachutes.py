import sys
from rocketpy import Parachute

def _timeTrigger(deploy_time)

def createDrogueChute(deploy_time: float) -> Parachute:
    return Parachute(
        "Drogue Parachute",
        cd_s=1.55,
        trigger=_timeTrigger(deploy_time),
        sampling_rate=100,
        lag=0,
    )
