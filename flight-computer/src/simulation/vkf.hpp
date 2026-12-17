#pragma once

#include <Eigen/Dense>

class VKF {
public:
  VKF(double h0, double v0);
  void predict(double a, double dt);
  void update(double baro);

  Eigen::Vector2d X;

private:
  Eigen::MatrixXd P;
  Eigen::MatrixXd F;
  Eigen::Vector2d G;
  Eigen::Vector2d Q;
  double R;
};