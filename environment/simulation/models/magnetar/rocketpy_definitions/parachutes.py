import sys
from rocketpy import Parachute

def _altitudeTrigger(deploy_altitude, post_apogee):
    # detection_count = 0
    # def _trigger(_, altitude_to_ground, __):
    #     global detection_count
    #     if detection_count == 0:
    #         if altitude_to_ground >= deploy_altitude:
    #             detection_count += 1
    #             return not post_apogee # conditionally detect pre-apogee altitude 
    #     elif detection_count == 1:
    #         if altitude_to_ground <= deploy_altitude:
    #             detection_count += 1
    #             return post_apogee # conditionally detect pre-apogee altitude 
        
    def _trigger(_, altitude_to_ground, state):
        vz = state[5]
        if (vz > 0) and not post_apogee:
            if altitude_to_ground >= deploy_altitude:
                return True
        if (vz < 0) and post_apogee:
            if altitude_to_ground <= deploy_altitude:
                return True
        return False
        
    return _trigger

def addDrogueChute(rocket, deploy_altitude, deploy_post_apogee=True) -> Parachute:
    return rocket.add_parachute(
        "Drogue Parachute",
        cd_s=1.55,
        trigger=_altitudeTrigger(deploy_altitude, deploy_post_apogee),
        sampling_rate=100,
        lag=0,
    )
    
def addMainChute(rocket, deploy_altitude, deploy_post_apogee=True) -> Parachute:
    return rocket.add_parachute(
        "Main Parachute",
        cd_s=2.2,
        trigger=_altitudeTrigger(deploy_altitude, deploy_post_apogee),
        sampling_rate=100,
        lag=0,
    )

def addPilotChute(rocket, deploy_altitude, deploy_post_apogee=True) -> Parachute:
    return rocket.add_parachute(
        "Pilot Parachute",
        cd_s=1.55,
        trigger=_altitudeTrigger(deploy_altitude, deploy_post_apogee),
        sampling_rate=100,
        lag=0,
    )