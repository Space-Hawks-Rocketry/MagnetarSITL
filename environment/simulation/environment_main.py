from framework.core.SITL_handle import SITLHandle
## ------------------------------------------
## Entry point to the user-defined environment simulation.
## ------------------------------------------
import numpy as np
import matplotlib.pyplot as plt

from .models.magnetar.magnetar_model import MagnetarModel
from .sim_report import SimReport
magnetar = MagnetarModel()

reported_t = []
reported_att_x = []
flip_flop = False

pos_data = []
vel_data = []
t_data = []



reporter = SimReport()

def getFlightWorldOmega(flight, t):
  '''Get the angular rate in world frame of flight at a particular time'''
  # Find closest RocketPy simulation time
  idx = np.argmin(np.abs(flight.time - t))
  t_closest = flight.time[idx]
  
  state = flight.get_solution_at_time(t_closest)
  e0, e1, e2, e3 = state[7:11] # Quaternion (scalar first)
  # Angular velocity in body frame (rad/s)
  omega_b = np.array(state[11:14])
  R = np.array([
    [1 - 2*(e2**2 + e3**2), 2*(e1*e2 - e0*e3),     2*(e1*e3 + e0*e2)],
    [2*(e1*e2 + e0*e3),     1 - 2*(e1**2 + e3**2), 2*(e2*e3 - e0*e1)],
    [2*(e1*e3 - e0*e2),     2*(e2*e3 + e0*e1),     1 - 2*(e1**2 + e2**2)]
  ])
  omega_w = R @ omega_b
  return omega_w

def splitJSONVec(jvec=None):
  if jvec is None:
    return None
  return jvec["x"], jvec["y"], jvec["z"]

def processReportMessage(report, t):
  '''Track, plot, and report live sim data coming from flight computer.'''
  jpos_w = report.get("pos_w")
  jvel_w = report.get("vel_w")
  jaccel_w = report.get("accel_w")
  jomega_w = report.get("omega_w")
  reporter.reportStateEstimate(
    t,
    splitJSONVec(jpos_w),
    splitJSONVec(jvel_w),
    splitJSONVec(jaccel_w),
    splitJSONVec(jomega_w)
  )
  
def SITL_setup(sitl: SITLHandle):
  '''Called before starting simulation. Use this to schedule events.'''
  
  #sitl.scheduleAtTime(5, name_of_function)
  
  
  pass
  print("\nSTATUS: Running SITL simulation...")

def SITL_physicsUpdate(sitl: SITLHandle, t: float, dt: float):
  '''Called at each time step. Use this to integrate models forward in time.'''
  magnetar.update(t)
  
  pos_w_true = magnetar.flight.x(t), magnetar.flight.y(t), magnetar.flight.z(t)
  vel_w_true = magnetar.flight.vx(t), magnetar.flight.vy(t), magnetar.flight.vz(t)
  accel_w_true = magnetar.flight.ax(t), magnetar.flight.az(t), magnetar.flight.az(t)
  omega_w_true = getFlightWorldOmega(magnetar.flight, t)
  reporter.reportStateTruth(
    t,
    pos_w_true,
    vel_w_true,
    accel_w_true,
    omega_w_true
  )

def SITL_controlUpdate(sitl: SITLHandle, control_msg: dict):
  '''Called when a control message is received from the simulated flight computer. 
    The control_msg contents is defined by flight_main.cpp.'''
  if "pos_w" in control_msg:
    jpos_w = control_msg["pos_w"]
    jvel_w = control_msg["vel_w"]
    pos_data.append((jpos_w["x"], jpos_w["y"], jpos_w["z"]))
    vel_data.append((jvel_w["x"], jvel_w["y"], jvel_w["z"]))
    t_data.append(sitl.t)
   
  if "report" in control_msg:
    processReportMessage(control_msg["report"], sitl.t)
  
  if ("deploy_drogue" in control_msg) and (control_msg["deploy_drogue"]):
    # deploy drogue chute
    magnetar.deployDrogueChute()
    reporter.reportEvent(sitl.t, "Drogue Chute Deployed")
  if ("deploy_main" in control_msg) and (control_msg["deploy_main"]):
    # deploy main chute
    magnetar.deployMainChute()
    reporter.reportEvent(sitl.t, "Main & Pilot Chute Deployed")
    

def SITL_createSensorData(sitl: SITLHandle) -> dict:
  '''Must return sensor data to be parsed by the simulated flight computer.
    Returned dict structure is defined here and utilized by flight_main.cpp.'''
  return magnetar.measure()

def SITL_finish(sitl: SITLHandle):
  '''Called immediately before stopping the simulation.'''
  print("STATUS: Finished SITL simulation.")
  
  # # plt.plot(reported_t, reported_att_x, 'r*')
  # pos_z = [pos[2] for pos in pos_data]
  # plt.plot(t_data, pos_z)
  # plt.show()
  
  # magnetar.flight.z.plot()
  
  reporter.generateReport("reports")
  reporter.plot("reports")
  