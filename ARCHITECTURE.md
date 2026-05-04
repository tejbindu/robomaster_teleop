# System Architecture - EP Core Teleop

## Component Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Robomaster EP Robot                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐           │
│  │  Camera  │  │   ToF    │  │ Chassis  │  │   Arm    │           │
│  │          │  │ Sensors  │  │  Motors  │  │ Gripper  │           │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘           │
└───────┼─────────────┼─────────────┼─────────────┼──────────────────┘
        │             │             │             │
        │             │             │             │
        │ H.264       │ Range       │ Odometry    │ Joint States
        │ Stream      │ Data        │             │
        │             │             │             │
        ▼             ▼             ▲             ▲
┌─────────────────────────────────────────────────────────────────────┐
│                    Robomaster ROS Driver Node                        │
│                     (robomaster_ros package)                         │
│                                                                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │   Camera     │  │     ToF      │  │   Chassis    │              │
│  │   Module     │  │   Module     │  │   Module     │              │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘              │
│         │                  │                  │                      │
│  ┌──────┴───────┐  ┌──────┴───────┐  ┌──────┴───────┐              │
│  │     Arm      │  │   Gripper    │  │   Battery    │              │
│  │   Module     │  │   Module     │  │   Module     │              │
│  └──────┬───────┘  └──────┬───────┘  └──────────────┘              │
└─────────┼──────────────────┼──────────────────────────────────────┬─┘
          │                  │                                       │
          │                  │                                       │
          │ Action           │ Action                                │
          │ Server           │ Server                                │ Topics
          │                  │                                       │
          ▼                  ▼                                       ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         ROS2 Middleware                              │
│                                                                       │
│  Topics:                    Actions:                                 │
│  • /camera/image_raw       • /move_arm                              │
│  • /range_0 ... /range_3   • /gripper_control                       │
│  • /cmd_vel                                                          │
│  • /odom                                                             │
│  • /joint_states                                                     │
└─────────────────────────────────────────────────────────────────────┘
          │                  │                                       │
          │ Subscribe        │ Action                                │ Publish
          │                  │ Client                                │
          ▼                  ▼                                       ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      Teleop GUI Node                                 │
│                   (ep_core_teleop package)                           │
│                                                                       │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                      PyQt5 GUI                                │   │
│  │                                                               │   │
│  │  ┌─────────────────┐  ┌──────────────────────────────────┐  │   │
│  │  │  Camera Display │  │      Control Panels              │  │   │
│  │  │                 │  │                                  │  │   │
│  │  │  • Live Video   │  │  ┌─ Chassis Control ─────────┐  │  │   │
│  │  │  • 640x480      │  │  │ • Forward/Backward        │  │  │   │
│  │  │                 │  │  │ • Left/Right Strafe       │  │  │   │
│  │  └─────────────────┘  │  │ • Rotate Left/Right       │  │  │   │
│  │                       │  │ • Emergency Stop          │  │  │   │
│  │  ┌─────────────────┐  │  └───────────────────────────┘  │  │   │
│  │  │  ToF Display    │  │                                  │  │   │
│  │  │  S0│S1│S2│S3   │  │  ┌─ Arm Control ─────────────┐  │  │   │
│  │  └─────────────────┘  │  │ • X Position Slider       │  │  │   │
│  │                       │  │ • Z Position Slider       │  │  │   │
│  │                       │  │ • Move Arm Button         │  │  │   │
│  │                       │  └───────────────────────────┘  │  │   │
│  │                       │                                  │  │   │
│  │                       │  ┌─ Gripper Control ─────────┐  │  │   │
│  │                       │  │ • Open Button             │  │  │   │
│  │                       │  │ • Close Button            │  │  │   │
│  │                       │  └───────────────────────────┘  │  │   │
│  │                       └──────────────────────────────────┘  │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                       │
│  Components:                                                          │
│  • TeleopNode (ROS2 Node)                                            │
│  • TeleopGUI (QMainWindow)                                           │
│  • CvBridge (Image Conversion)                                       │
│  • QTimer (30ms update loop)                                         │
└─────────────────────────────────────────────────────────────────────┘
          │
          │
          ▼
    ┌─────────┐
    │  User   │
    └─────────┘
```

## Data Flow

### Camera Feed Flow
```
Robot Camera → H.264 Stream → ROS Driver → /camera/image_raw (sensor_msgs/Image)
                                                      ↓
                                              TeleopNode.image_callback()
                                                      ↓
                                              cv_bridge.imgmsg_to_cv2()
                                                      ↓
                                              BGR → RGB conversion
                                                      ↓
                                              GUI Signal (update_image_signal)
                                                      ↓
                                              TeleopGUI.display_image()
                                                      ↓
                                              QLabel with QPixmap
```

### ToF Sensor Flow
```
Robot ToF Sensors → Range Data → ROS Driver → /range_0..3 (sensor_msgs/Range)
                                                      ↓
                                              TeleopNode.tof_callback(msg, id)
                                                      ↓
                                              Update tof_ranges list
                                                      ↓
                                              GUI Signal (update_tof_signal)
                                                      ↓
                                              TeleopGUI.display_tof()
                                                      ↓
                                              QLabel with formatted text
```

### Chassis Control Flow
```
User Button Press → TeleopGUI.move_robot(x, y, theta)
                                ↓
                    Create Twist message
                                ↓
                    TeleopNode.cmd_vel_pub.publish()
                                ↓
                    /cmd_vel topic
                                ↓
                    ROS Driver Chassis Module
                                ↓
                    Robot Chassis Motors
```

### Arm Control Flow
```
User Adjusts Sliders → Update labels
                              ↓
User Clicks "Move Arm" → TeleopGUI.move_arm()
                              ↓
                    Get slider values (x, z)
                              ↓
                    TeleopNode.send_arm_goal(x, z)
                              ↓
                    Create MoveArm.Goal()
                              ↓
                    arm_client.send_goal_async()
                              ↓
                    /move_arm action
                              ↓
                    ROS Driver Arm Module
                              ↓
                    Robot Arm Servos
```

### Gripper Control Flow
```
User Clicks Button → TeleopGUI.control_gripper(open)
                              ↓
                    TeleopNode.send_gripper_goal(open)
                              ↓
                    Create GripperControl.Goal()
                              ↓
                    gripper_client.send_goal_async()
                              ↓
                    /gripper_control action
                              ↓
                    ROS Driver Gripper Module
                              ↓
                    Robot Gripper Motor
```

## Threading Model

```
┌─────────────────────────────────────────────────────────────┐
│                    Main Thread (Qt)                          │
│                                                               │
│  • GUI Event Loop (QApplication.exec_())                    │
│  • User Input Handling                                       │
│  • Widget Rendering                                          │
│  • Signal/Slot Execution                                     │
│                                                               │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  QTimer (30ms interval)                                │ │
│  │                                                         │ │
│  │  update_gui():                                         │ │
│  │    1. rclpy.spin_once(node, timeout=0.01)             │ │
│  │    2. Emit update_image_signal if new image           │ │
│  │    3. Emit update_tof_signal if new data              │ │
│  └────────────────────────────────────────────────────────┘ │
│                                                               │
│  Signal Handlers:                                            │
│  • display_image(cv_image) → Update QLabel                  │
│  • display_tof(ranges) → Update QLabel                      │
└─────────────────────────────────────────────────────────────┘
         │
         │ Non-blocking ROS2 callbacks
         ▼
┌─────────────────────────────────────────────────────────────┐
│              ROS2 Executor (spin_once)                       │
│                                                               │
│  • Process incoming messages                                 │
│  • Execute callbacks                                         │
│  • Update node state                                         │
│  • Non-blocking (10ms timeout)                              │
└─────────────────────────────────────────────────────────────┘
```

## Launch Configurations

### Configuration 1: Full System
```
ros2 launch ep_core_teleop full_teleop.launch.py
    │
    ├─→ robomaster_ros/ep.launch
    │       └─→ RoboMaster Driver Node
    │
    └─→ teleop_gui
            └─→ Teleop GUI Node
```

### Configuration 2: GUI Only
```
ros2 launch ep_core_teleop teleop_gui.launch.py
    │
    └─→ teleop_gui
            └─→ Teleop GUI Node
```

## Network Topology

```
┌──────────────┐                    ┌──────────────┐
│   Computer   │                    │  Robot EP    │
│              │                    │              │
│  ┌────────┐  │  WiFi/USB/Ethernet │  ┌────────┐  │
│  │  ROS2  │◄─┼────────────────────┼─►│ Robot  │  │
│  │ Nodes  │  │                    │  │  SDK   │  │
│  └────────┘  │                    │  └────────┘  │
│              │                    │              │
│  • Driver    │                    │  • Camera    │
│  • Teleop    │                    │  • Sensors   │
│              │                    │  • Actuators │
└──────────────┘                    └──────────────┘

Connection Modes:
• STA: Both on same WiFi network
• AP: Computer connects to robot's WiFi
• RNDIS: USB connection
```

## Package Dependencies

```
ep_core_teleop
    │
    ├─→ rclpy (ROS2 Python client)
    ├─→ robomaster_msgs (Custom messages/actions)
    ├─→ sensor_msgs (Image, Range)
    ├─→ geometry_msgs (Twist, Point, Vector3)
    ├─→ std_msgs (Standard messages)
    ├─→ cv_bridge (ROS-OpenCV bridge)
    ├─→ PyQt5 (GUI framework)
    └─→ OpenCV (Image processing)
```

## File Structure with Responsibilities

```
ep_core_teleop/
│
├── ep_core_teleop/
│   ├── __init__.py                 # Package initialization
│   ├── teleop_gui.py              # Main implementation
│   │   ├── TeleopGUI              # Qt GUI class
│   │   │   ├── __init__()         # Build UI layout
│   │   │   ├── move_robot()       # Chassis control
│   │   │   ├── move_arm()         # Arm control
│   │   │   ├── control_gripper()  # Gripper control
│   │   │   ├── display_image()    # Update camera view
│   │   │   └── display_tof()      # Update sensor display
│   │   │
│   │   ├── TeleopNode             # ROS2 node class
│   │   │   ├── __init__()         # Setup pubs/subs/actions
│   │   │   ├── image_callback()   # Process camera data
│   │   │   ├── tof_callback()     # Process ToF data
│   │   │   ├── send_arm_goal()    # Send arm action
│   │   │   └── send_gripper_goal()# Send gripper action
│   │   │
│   │   └── main()                 # Entry point
│   │       ├── Initialize ROS2
│   │       ├── Create node
│   │       ├── Create GUI
│   │       ├── Setup timer
│   │       └── Run Qt event loop
│   │
│   └── py.typed                   # Type checking marker
│
├── launch/
│   ├── teleop_gui.launch.py      # Launch GUI only
│   └── full_teleop.launch.py     # Launch driver + GUI
│
├── resource/
│   └── ep_core_teleop            # Package marker
│
├── test/                          # Unit tests
│
├── package.xml                    # ROS2 package manifest
├── setup.py                       # Python package setup
├── setup.cfg                      # Setup configuration
├── README.md                      # User documentation
├── QUICKSTART.md                 # Quick start guide
├── SUMMARY.md                    # Implementation summary
└── ARCHITECTURE.md               # This file
```
