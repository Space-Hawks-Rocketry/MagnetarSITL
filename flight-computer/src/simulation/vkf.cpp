#include "vkf.hpp"

VKF::VKF(double h0, double v0) {
    X << h0, v0;
    P << 100.0, 0.0, 0.0, 100.0;
}

void VKF::predict(double a, double dt) {
    F << 1, dt, 0, 1;
    G << 0.5*dt*dt, dt;
    Q = G*100;

    X = F*X + G*a;
}

void VKF::update(double baro) {
    
}