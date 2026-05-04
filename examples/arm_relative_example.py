#!/usr/bin/env python3
"""Example: Using relative arm movements via ROS2 topics."""
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Vector3
import time


def main():
    rclpy.init()
    node = Node('arm_relative_example')
    cmd_arm_pub = node.create_publisher(Vector3, '/cmd_arm', 10)
    
    # Wait for publisher to be ready
    time.sleep(0.5)
    
    print("Moving arm 2cm up...")
    msg = Vector3()
    msg.x = 0.0
    msg.z = 0.02  # 2cm up
    cmd_arm_pub.publish(msg)
    time.sleep(1.0)
    
    print("Moving arm 2cm forward...")
    msg = Vector3()
    msg.x = 0.02  # 2cm forward
    msg.z = 0.0
    cmd_arm_pub.publish(msg)
    time.sleep(1.0)
    
    print("Moving arm 2cm down...")
    msg = Vector3()
    msg.x = 0.0
    msg.z = -0.02  # 2cm down
    cmd_arm_pub.publish(msg)
    time.sleep(1.0)
    
    print("Moving arm 2cm backward...")
    msg = Vector3()
    msg.x = -0.02  # 2cm backward
    msg.z = 0.0
    cmd_arm_pub.publish(msg)
    
    print("Done!")
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
