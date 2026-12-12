#include "framework/core/flight_main.hpp"
#include "iostream"
#include "math.h"
#include "Quaternion/quaternion.hpp"
#include <Eigen/Dense>

const float LOOP_DT = 0.01;

// Quaternion q(1, 0, 0, 0);
Eigen::Quaterniond q = Eigen::Quaterniond::Identity();
Eigen::Vector3d pos_w(0, 0, 0);
Eigen::Vector3d vel_w(0, 0, 0);

ControlStep setup(json sensor_data) {
    return {.control_msg = {}, .execution_time = 0.01};
}

ControlStep loop(json sensor_data) {
    json control_msg = {};

    json jaccel = sensor_data["lsm6dso32"]["accel"];
    json jgyro = sensor_data["bmi323"]["gyro"];

    Eigen::Vector3d accel(jaccel["x"], jaccel["y"], jaccel["z"]);
    Eigen::Quaterniond q_omega(0, jgyro["x"], jgyro["y"], jgyro["z"]);
    // Quaternion q_omega(0, jgyro["x"], jgyro["y"], jgyro["z"]);
    
    Eigen::Quaterniond q_dot(0.5 * (q * q_omega).coeffs());
    q.coeffs() += q_dot.coeffs() * LOOP_DT;
    q.normalize();
    // Quaternion q_dot = q * q_omega * 0.5;
    // q = (q + q_dot * LOOP_DT);
    // q.normalize();

    // Eigen::Vector3d accel_w(accel(0), accel(1), accel(2));
    // float x = accel(0), y = accel(1), z = accel(2);
    // q.rotateVector(x, y, z);
    // Eigen::Vector3d accel_w(x, y, z);
    Eigen::Vector3d accel_w = q * accel;

    vel_w += accel_w * LOOP_DT;
    pos_w += vel_w * LOOP_DT;

    json jpos_w;
    json jvel_w;
    jpos_w["x"] = pos_w(0);
    jpos_w["y"] = pos_w(1);
    jpos_w["z"] = pos_w(2);
    jvel_w["x"] = vel_w(0);
    jvel_w["y"] = vel_w(1);
    jvel_w["z"] = vel_w(2);
    
    control_msg["pos_w"] = jpos_w;
    control_msg["vel_w"] = jvel_w;

    // Quaternion x(1, 2, 3, 4);
    // x.normalize();

    // Eigen::MatrixXd m(2, 2);
    // m(0, 0) = 3;
    // m(1, 0) = 2.5;
    // m(0, 1) = -1;
    // m(1, 1) = m(1, 0) + m(0, 1);
    // std::cout << m << std::endl;

    return {.control_msg = control_msg, .execution_time = LOOP_DT};
}