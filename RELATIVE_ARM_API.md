# Relative Arm Movement API

## Overview

The arm can now be controlled with **relative movements** (e.g., "move 2cm up" or "2cm forward") in addition to absolute positioning.

## Three Ways to Control the Arm

### 1. **Keyboard Controls (in GUI)**
Press these keys while the teleop GUI is focused:
- **I** - Move 2cm up
- **K** - Move 2cm down  
- **J** - Move 2cm backward
- **L** - Move 2cm forward

### 2. **ROS2 Topic (Command Line)**
```bash
# Move 2cm up
ros2 topic pub --once /cmd_arm geometry_msgs/msg/Vector3 "{x: 0.0, y: 0.0, z: 0.02}"

# Move 2cm forward
ros2 topic pub --once /cmd_arm geometry_msgs/msg/Vector3 "{x: 0.02, y: 0.0, z: 0.0}"

# Move 2cm down
ros2 topic pub --once /cmd_arm geometry_msgs/msg/Vector3 "{x: 0.0, y: 0.0, z: -0.02}"

# Move 2cm backward
ros2 topic pub --once /cmd_arm geometry_msgs/msg/Vector3 "{x: -0.02, y: 0.0, z: 0.0}"
```

### 3. **Python API**
```python
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Vector3

rclpy.init()
node = Node('my_arm_controller')
cmd_arm_pub = node.create_publisher(Vector3, '/cmd_arm', 10)

# Move 2cm up
msg = Vector3()
msg.x = 0.0
msg.z = 0.02
cmd_arm_pub.publish(msg)
```

See `examples/arm_relative_example.py` for a complete working example.

## Coordinate System

- **X-axis**: Forward (+) / Backward (-)
- **Z-axis**: Up (+) / Down (-)
- **Units**: Meters (e.g., 0.02 = 2cm)

## How It Works

The `/cmd_arm` topic accepts `geometry_msgs/Vector3` messages with relative deltas. The wrapper API:
1. Tracks the current arm position (x, z)
2. Adds the delta to current position
3. Sends absolute position command to hardware
4. Updates tracked position

This approach works around quirks in the robomaster SDK's native relative mode while providing a clean relative movement interface.

## Example Use Cases

**Incremental adjustment:**
```bash
# Fine-tune arm position with small movements
ros2 topic pub --once /cmd_arm geometry_msgs/msg/Vector3 "{x: 0.01, z: 0.0}"
```

**Scripted movements:**
```python
# Move in a square pattern
for _ in range(4):
    move_relative(0.03, 0.0)   # forward
    move_relative(0.0, 0.03)   # up
    move_relative(-0.03, 0.0)  # backward
    move_relative(0.0, -0.03)  # down
```

## Notes

- Movements are relative to the **current position**, not the home position
- The arm tracks position internally, so relative movements accumulate
- Large movements are automatically broken into smaller steps for smooth motion
- Position limits still apply (X: 0.05-0.25m, Z: -0.05-0.20m)
