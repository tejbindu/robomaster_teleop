# Quick Start Guide - EP Core Teleop

## Installation

1. **Install PyQt5 and dependencies** (if not already installed):
```bash
sudo apt-get update
sudo apt-get install python3-pyqt5 python3-opencv
```

2. **Build the workspace**:
```bash
cd ~/ros2_ws3
colcon build
source install/setup.bash
```

## Running the Teleop GUI

### Quick Start (One Command)
```bash
ros2 launch ep_core_teleop full_teleop.launch.py
```

This launches both the robot driver and the GUI.

## GUI Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    Robomaster EP Teleop Control              │
├──────────────────────────────┬──────────────────────────────┤
│                              │  ┌─ Chassis Control ────────┐│
│                              │  │      ↑ Forward           ││
│    Camera Feed               │  │  ← Left  ⊗  Right →     ││
│    (Live Video Stream)       │  │      ↓ Backward          ││
│                              │  │  ⟲ Rotate L  Rotate R ⟳ ││
│                              │  └──────────────────────────┘│
│                              │  ┌─ Arm Control ───────────┐│
│                              │  │  X Position: [slider]    ││
│                              │  │  Z Position: [slider]    ││
│                              │  │  [Move Arm to Position]  ││
├──────────────────────────────┤  └──────────────────────────┘│
│ ToF Sensors: S0: 1.2m | ...  │  ┌─ Gripper Control ───────┐│
│                              │  │  [Open]      [Close]     ││
│                              │  └──────────────────────────┘│
└──────────────────────────────┴──────────────────────────────┘
```

## Controls Reference

### Chassis Movement
- **Forward/Backward**: Move robot along X-axis
- **Left/Right**: Strafe along Y-axis (omnidirectional)
- **Rotate Left/Right**: Rotate in place
- **Stop**: Emergency stop (stops all movement)

### Arm Control
- **X Slider**: Controls forward/backward reach (0.05m - 0.25m)
- **Z Slider**: Controls height (0.0m - 0.20m)
- **Move Arm**: Executes the arm movement to slider positions

### Gripper
- **Open**: Opens the gripper to release objects
- **Close**: Closes the gripper to grasp objects

## Troubleshooting

### GUI doesn't show camera feed
- Check that the robot is connected: `ros2 topic list | grep camera`
- Verify camera topic: `ros2 topic echo /camera/image_raw --once`

### ToF sensors show "Waiting..."
- Check ToF topics: `ros2 topic list | grep range`
- Verify sensor data: `ros2 topic echo /range_0 --once`

### Arm/Gripper buttons don't work
- Check action servers: `ros2 action list`
- Should see `/move_arm` and `/gripper_control`

### Robot doesn't move
- Verify cmd_vel topic: `ros2 topic info /cmd_vel`
- Check if robot driver is running: `ros2 node list | grep robomaster`

## Network Configuration

Make sure your robot is connected via one of these methods:
- **STA mode** (default): Robot connected to your WiFi router
- **AP mode**: Connected directly to robot's access point
- **RNDIS**: Connected via USB

## Safety Notes

⚠️ **Important Safety Information**:
- Always have clear space around the robot before moving
- Use the Stop button (⊗) for emergency stops
- Start with slow movements to test responsiveness
- Keep hands clear of the gripper when operating
- Monitor battery level on the robot

## Advanced Usage

### Custom Connection Settings
```bash
# Connect via robot's access point
ros2 launch ep_core_teleop full_teleop.launch.py conn_type:=ap

# Connect to specific robot by serial number
ros2 launch ep_core_teleop full_teleop.launch.py serial_number:=XXXXXXXX

# Change video resolution
ros2 launch ep_core_teleop full_teleop.launch.py video_resolution:=720
```

### Running with Namespace
```bash
# For multiple robots
ros2 launch ep_core_teleop full_teleop.launch.py name:=robot1 serial_number:=XXXXXXXX
```

## Package Structure

```
ep_core_teleop/
├── ep_core_teleop/
│   ├── __init__.py
│   ├── teleop_gui.py          # Main GUI node
│   └── py.typed
├── launch/
│   ├── teleop_gui.launch.py   # GUI only
│   └── full_teleop.launch.py  # Robot + GUI
├── package.xml
├── setup.py
├── setup.cfg
├── README.md
└── QUICKSTART.md              # This file
```

## Next Steps

- Explore the robomaster_ros documentation for advanced features
- Customize the GUI layout in `teleop_gui.py`
- Add keyboard shortcuts for faster control
- Integrate with computer vision nodes from ep_core_cv

## Support

For issues or questions:
1. Check the robomaster_ros documentation: https://jeguzzi.github.io/robomaster_ros
2. Review ROS2 logs: `ros2 run rqt_console rqt_console`
3. Test individual components with `ros2 topic` and `ros2 action` commands
