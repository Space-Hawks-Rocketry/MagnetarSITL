from framework.core.SITL_handle import SITLHandle
## ------------------------------------------
## Entry point to the user-defined environment simulation.
## ------------------------------------------
import numpy as np
import matplotlib.pyplot as plt

from .models.magnetar.magnetar_model import MagnetarModel
magnetar = MagnetarModel()

reported_t = []
reported_att_x = []
flip_flop = False

pos_data = []
vel_data = []
t_data = []
  
def SITL_setup(sitl: SITLHandle):
  '''Called before starting simulation. Use this to schedule events.'''
  
  #sitl.scheduleAtTime(5, name_of_function)
  
  
  pass
  print("\nSTATUS: Running SITL simulation...")

def SITL_physicsUpdate(sitl: SITLHandle, t: float, dt: float):
  '''Called at each time step. Use this to integrate models forward in time.'''
  magnetar.update(t)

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
    
    # add report data to numpy array
    
    global flip_flop
    
    reported_t.append(control_msg["t"])
    
    if flip_flop == False:
      reported_att_x.append(control_msg["report"]["att_est"]["x"])
      flip_flop = True
    else:
      reported_att_x.append(np.nan)
      flip_flop = False
    
  if ("deploy_drogue" in control_msg) and (control_msg["deploy_drogue"]):
    # deploy drogue chute
    magnetar.deployDrogueChute()
  if ("deploy_main" in control_msg) and (control_msg["deploy_main"]):
    # deploy main chute
    magnetar.deployMainChute()
    

def SITL_createSensorData(sitl: SITLHandle) -> dict:
  '''Must return sensor data to be parsed by the simulated flight computer.
    Returned dict structure is defined here and utilized by flight_main.cpp.'''
  return magnetar.measure()

def SITL_finish(sitl: SITLHandle):
  '''Called immediately before stopping the simulation.'''
  print("STATUS: Finished SITL simulation.")
  
  # plt.plot(reported_t, reported_att_x, 'r*')
  pos_z = [pos[2] for pos in pos_data]
  plt.plot(t_data, pos_z)
  plt.show()
  
  magnetar.flight.z.plot()