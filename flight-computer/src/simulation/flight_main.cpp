#include "framework/core/flight_main.hpp"
#include "iostream"
#include "math.h"
#include "Quaternion/quaternion.hpp"
#include <Eigen/Dense>

const float LOOP_DT = 0.01;

ControlStep setup(json sensor_data) {
    return {.control_msg = {}, .execution_time = 0.01};
}

ControlStep loop(json sensor_data) {
    json control_msg = {};

    Quaternion x(1, 2, 3, 4);
    x.normalize();

    Eigen::MatrixXd m(2, 2);
    m(0, 0) = 3;
    m(1, 0) = 2.5;
    m(0, 1) = -1;
    m(1, 1) = m(1, 0) + m(0, 1);
    std::cout << m << std::endl;

    return {.control_msg = control_msg, .execution_time = LOOP_DT};
}