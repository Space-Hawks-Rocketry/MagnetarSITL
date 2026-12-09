from rocketpy import Accelerometer

import numpy as np

from rocketpy.mathutils.vector_matrix import Matrix, Vector
from rocketpy.prints.sensors_prints import _InertialSensorPrints
from rocketpy.sensors.sensor import InertialSensor


class PatchedAccelerometer(Accelerometer):
    
    '''Overriden'''
    def measure(self, time, **kwargs):
        """Measure the acceleration of the rocket

        Parameters
        ----------
        time : float
            Current time in seconds.
        kwargs : dict
            Keyword arguments dictionary containing the following keys:

            - u : np.array
                State vector of the rocket.
            - u_dot : np.array
                Derivative of the state vector of the rocket.
            - relative_position : np.array
                Position of the sensor relative to the rocket center of mass.
            - environment : Environment
                Environment object containing the atmospheric conditions.
        """
        u = kwargs["u"]
        u_dot = kwargs["u_dot"]
        relative_position = kwargs["relative_position"]
        gravity = kwargs["environment"].gravity.get_value_opt(u[3])

        # Linear acceleration of rocket cdm in inertial frame
        gravity = (
            Vector([0, 0, gravity]) if self.consider_gravity else Vector([0, 0, 0])
        )
        inertial_acceleration = Vector(u_dot[3:6]) + gravity

        # Vector from rocket cdm to sensor in rocket frame
        r = relative_position

        # Angular velocity and accel of rocket
        omega = Vector(u[10:13])
        omega_dot = Vector(u_dot[10:13])

        # Measured acceleration at sensor position in inertial frame
        A = (
            inertial_acceleration
            + Vector.cross(omega_dot, r)
            + Vector.cross(omega, Vector.cross(omega, r))
        )
        # Transform to sensor frame
        inertial_to_sensor = (
            self._total_rotation_sensor_to_body
            @ Matrix.transformation(u[6:10]).transpose
        )
        A = inertial_to_sensor @ A

        # Apply noise + bias and quantize
        A = self.apply_noise(A)
        A = self.apply_temperature_drift(A)
        A = self.quantize(A)
        
        self.measurement = tuple([*A])
        self._save_data((time, *A))