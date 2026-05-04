# EP Core Teleop

A polished GUI-based teleoperation package for controlling the DJI Robomaster EP robot.

## Features

- **Live Camera Feed**: Real-time video streaming from the robot's camera
- **ToF Sensor Display**: Shows distance readings from all Time-of-Flight sensors
- **Chassis Control**: 
  - Forward/Backward movement
  - Left/Right strafing
  - Rotation control
  - Emergency stop button
- **Arm Control**: 
  - Adjustable X and Z position sliders
  - Real-time position feedback
- **Gripper Control**: 
  - Open/Close gripper buttons

## Dependencies

- ROS2
- PyQt5
- OpenCV
- cv_bridge
- robomaster_ros package

## Building

```bash
cd ~/ros2_ws3
colcon build --packages-select ep_core_teleop
source install/setup.bash
```

## Usage

### Option 1: Launch Everything Together (Recommended)
```bash
cd ~/ros2_ws3
source install/setup.bash
ros2 launch ep_core_teleop full_teleop.launch.py
```

This will start both the Robomaster EP driver and the teleop GUI in one command.

### Option 2: Launch Separately

First, launch the Robomaster EP driver:
```bash
ros2 launch robomaster_ros ep.launch
```

Then in another terminal, launch the teleop GUI:
```bash
ros2 launch ep_core_teleop teleop_gui.launch.py
```

Or run directly:
```bash
ros2 run ep_core_teleop teleop_gui
```

## Controls

### Chassis
- **↑ Forward**: Move robot forward
- **↓ Backward**: Move robot backward
- **← Left**: Strafe left
- **→ Right**: Strafe right
- **⟲ Rotate Left**: Rotate counterclockwise
- **⟳ Rotate Right**: Rotate clockwise
- **⊗ Stop**: Emergency stop

### Arm
- Use sliders to adjust X and Z positions
- Click "Move Arm to Position" to execute movement

### Gripper
- **Open Gripper**: Opens the gripper
- **Close Gripper**: Closes the gripper

## Topics

### Subscribed
- `/camera/image_raw` (sensor_msgs/Image): Camera feed
- `/range_0`, `/range_1`, `/range_2`, `/range_3` (sensor_msgs/Range): ToF sensors

### Published
- `/cmd_vel` (geometry_msgs/Twist): Chassis velocity commands

### Action Clients
- `/gripper_control` (robomaster_msgs/GripperControl): Gripper control
- `/move_arm` (robomaster_msgs/MoveArm): Arm position control
