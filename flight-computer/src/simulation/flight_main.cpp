#include "framework/core/flight_main.hpp"
#include "iostream"
#include "math.h"

/// Treat these functions like the Arduino setup() and loop() functions. Sensor data
/// is given to you out-of-the-box instead of through your sensor firmware.

const float LOOP_DT = 0.01;
static float t = 0.0f;

//// Parachute deployment sim test
bool deployed_drogue = false;
bool deployed_main = false;
float drogue_deployment_time = 4;
float main_deployment_time = 8;

float last_alt = 0;

ControlStep setup(json sensor_data) {
    return {.control_msg = {}, .execution_time = 0.01};
}

ControlStep loop(json sensor_data) {
    json control_msg = {};

    // read sensors
    
    // estimate state

    // make decisions
    // control_msg["deploy_parachute"] = true;

    control_msg["t"] = t;

    json report;

    report["alt_est"]    = 0;    
    report["vert_v_est"] = 0;
    report["vert_a_est"] = 0;

    json att_est;

    att_est["x"] = 0;
    att_est["y"] = 0;
    att_est["z"] = 0;

    report["att_est"] = att_est;


    

    control_msg["report"] = report;

    // //// Parachute deployment sim test
    // if ((t >= drogue_deployment_time) && (!deployed_drogue)) {
        // deployed_drogue = true;
        // control_msg["deploy_drogue"] = true;
        // std::cout << "COMPUTER: deploy drogue at " << t << "s" << std::endl;
    // }
    // if ((t >= main_deployment_time) && (!deployed_main)) {
    //     deployed_main = true;
    //     control_msg["deploy_main"] = true;
    // }

    float true_alt = sensor_data["truth"]["gnss_pos"]["x"];
    if ((last_alt > true_alt) && (!deployed_drogue)) {
        deployed_drogue = true;
        control_msg["deploy_drogue"] = true;
        std::cout << "COMPUTER: deploy drogue at " << t << "s" << std::endl;
    }
    if ((200 > true_alt) && (!deployed_main) && (deployed_drogue)) {
        deployed_main = true;
        control_msg["deploy_main"] = true;
        std::cout << "COMPUTER: deploy main at " << t << "s" << std::endl;
    }
    last_alt = true_alt;

    // output commands
    
    t += LOOP_DT; // step forward
    return {.control_msg = control_msg, .execution_time = LOOP_DT};
}