#include "framework/core/flight_main.hpp"
#include "iostream"
#include "math.h"
#include <Eigen/Dense>
#include "vkf.hpp"


const float LOOP_DT = 0.01;


Eigen::Quaterniond q = Eigen::Quaterniond::Identity(); // body-to-world quaternion
Eigen::Vector3d pos_w(0, 0, 10); // Rocketpy env.elevation = 10 apparently (I checked it)
Eigen::Vector3d vel_w(0, 0, 0);

float last_alt = 0;
bool drogue_deployed = false;
bool main_deployed = false;
VKF *vkf = new VKF(10.0, 0.0);

ControlStep setup(json sensor_data) {
    return {.control_msg = {}, .execution_time = 0.01};
}

ControlStep loop(json sensor_data) {
    json control_msg;
    //// Read sensor data
    // json jaccel = sensor_data["lsm6dso32"]["accel"];
    // json jgyro = sensor_data["lsm6dso32"]["gyro"];
    json jaccel = sensor_data["truth"]["accel"];
    json jgyro = sensor_data["truth"]["gyro"];
    float baro = sensor_data["truth"]["baro"];

    //// Serialize sensor data (ENU)
    Eigen::Vector3d accel_b(jaccel["x"], jaccel["y"], jaccel["z"]);
    Eigen::Quaterniond q_omega(0, jgyro["x"], jgyro["y"], jgyro["z"]); // quaternionized angular rate

    //// Integrate world quaternion
    Eigen::Quaterniond q_dot(0.5 * (q * q_omega).coeffs());
    q.coeffs() += q_dot.coeffs() * LOOP_DT;
    q.normalize();

    //// Transform body-frame accel to world-frame
    Eigen::Vector3d accel_w = q * accel_b;

    vkf->predict(accel_w(2), LOOP_DT);

    //// Integrate linear transforms
    vel_w += accel_w * LOOP_DT;
    pos_w += vel_w * LOOP_DT;

    /// Detect apogee and deploy (naive approach)
    if ((last_alt > pos_w(2)) && (!drogue_deployed)) {
        control_msg["deploy_drogue"] = true;
        drogue_deployed = true;
    }
    if ((pos_w(2) <= 1200) && (!main_deployed) && drogue_deployed) {
        control_msg["deploy_main"] = true;
        main_deployed = true;
    }
    last_alt = pos_w(2);

    //// Construct control message    
    json jpos_w = {{"x", pos_w(0)}, {"y", pos_w(1)}, {"z", pos_w(2)}};
    json jvel_w = {{"x", vel_w(0)}, {"y", vel_w(1)}, {"z", vel_w(2)}};
    json jaccel_w = {{"x", accel_w(0)}, {"y", accel_w(1)}, {"z", accel_w(2)}};
    Eigen::Vector3d omega_w = q_dot.toRotationMatrix().eulerAngles(0,1,2);
    json jomega_w = {{"x", omega_w(0)}, {"y", omega_w(1)}, {"z", omega_w(2)}};
    json jreport;
    jreport["pos_w"] = jpos_w;
    jreport["vel_w"] = jvel_w;
    jreport["accel_w"] = jaccel_w;
    jreport["omega_w"] = jomega_w;

    control_msg["report"] = jreport;

    return {.control_msg = control_msg, .execution_time = LOOP_DT};
}