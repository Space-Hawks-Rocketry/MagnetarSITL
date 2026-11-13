from .rocketpy_definitions import magnetar_rocket as rocket
from .rocketpy_definitions.environment import env
from rocketpy import Flight

from bisect import bisect_left

def _nearest_reading(sensor, t):
    """Return the (time, *values) row in sensor.measured_data closest to t."""
    data = sensor.measured_data
    if not data:
        return None
    times = [row[0] for row in data]
    idx = bisect_left(times, t)
    if idx == 0:
        return data[0]
    if idx == len(times):
        return data[-1]
    before, after = data[idx - 1], data[idx]
    return before if (t - before[0]) <= (after[0] - t) else after


class MagnetarModel:

    def __init__(self, t0=0.0):
        self.t = t0
        print("\nSTATUS: Simulating RocketPy flight...")
        self.flight = Flight(
            rocket=rocket.rocket,
            environment=env,
            rail_length=5.2,
            inclination=85,
            heading=0,
        )
        print("STATUS: Finished RocketPy flight simulation.")
        
        self.drogue_is_deployed = False
        self.main_is_deployed = False
        self.deploy_drogue = False
        self.deploy_main = False
        
    def deployDrogueChute(self):
        self.deploy_drogue = True
        
    def deployMainChute(self):
        self.deploy_main = True
        
    def update(self, t: float):
        self.t = t
        
        if (self.deploy_drogue and not self.drogue_is_deployed):
            # rerun rocketpy sim with drogue chute at current t
        if (self.deploy_main and not self.main_is_deployed):
            # rerun rocketpy sim with main chute at current t
        
    def measure(self):
        bmi323_a   = _nearest_reading(rocket.bmi323_accel, self.t)
        bmi323_g   = _nearest_reading(rocket.bmi323_gyro, self.t)
        lsm_a      = _nearest_reading(rocket.lsm6dso32_accel, self.t)
        lsm_g      = _nearest_reading(rocket.lsm6dso32_gyro, self.t)
        adxl_a     = _nearest_reading(rocket.adxl375_accel, self.t)
        bmm_m      = _nearest_reading(rocket.bmm150_mag, self.t)
        rm_m       = _nearest_reading(rocket.rm3100_mag, self.t)
        bmp390_b   = _nearest_reading(rocket.bmp390_baro, self.t)
        bmp581_b   = _nearest_reading(rocket.bmp581_baro, self.t)
        max_gnss   = _nearest_reading(rocket.max_f10s_gnss, self.t)
        truth_a    = _nearest_reading(rocket.truth_accel, self.t)
        truth_g    = _nearest_reading(rocket.truth_gyro, self.t)
        truth_b    = _nearest_reading(rocket.truth_baro, self.t)
        truth_m    = _nearest_reading(rocket.truth_mag, self.t)
        truth_gnss = _nearest_reading(rocket.truth_gnss, self.t)

        def vec3(row):
            if row is None:
                return {"x": None, "y": None, "z": None}
            _, x, y, z = row
            return {"x": x, "y": y, "z": z}

        def baro(row):
            if row is None:
                return {"baro": None}
            pressure = row[1]
            return {"baro": pressure}

        return {
            "timestamp": self.t,
            "gnss": {
                "pos": vec3(max_gnss)
            },

            "bmi323": {
                "accel": vec3(bmi323_a),
                "gyro": vec3(bmi323_g),
            },

            "lsm6dso32": {
                "accel": vec3(lsm_a),
                "gyro": vec3(lsm_g),
            },

            "adxl375": {
                "accel": vec3(adxl_a),
            },

            "bmm150": {
                "mag": vec3(bmm_m),
            },
            "rm": {
                "mag": vec3(rm_m),
            },

            "bmp390": baro(bmp390_b),

            "bmp581": baro(bmp581_b),

            "main_battery": None,
            "pyro": {
                "battery": None,
                "pyro_0_continuity": None,
                "pyro_0_status": None,
                "pyro_1_continuity": None,
                "pyro_1_status": None
            }
        }