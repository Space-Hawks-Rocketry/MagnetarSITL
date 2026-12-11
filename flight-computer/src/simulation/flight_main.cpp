#include "framework/core/flight_main.hpp"
#include "iostream"
#include "math.h"
#include "Quaternion/quaternion.hpp"

const float LOOP_DT = 0.01;

ControlStep setup(json sensor_data) {
    return {.control_msg = {}, .execution_time = 0.01};
}

ControlStep loop(json sensor_data) {
    json control_msg = {};

    Quaternion x(1, 2, 3, 4);
    x.normalize();

    return {.control_msg = control_msg, .execution_time = LOOP_DT};
}