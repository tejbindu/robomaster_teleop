#!/usr/bin/env python3
"""Simple API for relative arm movements."""
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Vector3


class ArmRelativeControl(Node):
    def __init__(self):
        super().__init__('arm_relative_control')
        self.cmd_arm_pub = self.create_publisher(Vector3, '/cmd_arm', 10)
        self.get_logger().info('Arm relative control ready')

    def move_relative(self, dx: float = 0.0, dz: float = 0.0):
        """Move arm relative to current position.
        
        Args:
            dx: Forward/backward in meters (positive = forward)
            dz: Up/down in meters (positive = up)
        """
        msg = Vector3()
        msg.x = dx
        msg.z = dz
        msg.y = 0.0
        self.cmd_arm_pub.publish(msg)
        self.get_logger().info(f'Moving arm: dx={dx:.3f}m, dz={dz:.3f}m')


def main(args=None):
    rclpy.init(args=args)
    controller = ArmRelativeControl()
    
    # Example: Move 2cm up
    controller.move_relative(dx=0.0, dz=0.02)
    rclpy.spin_once(controller, timeout_sec=0.1)
    
    # Example: Move 2cm forward
    controller.move_relative(dx=0.02, dz=0.0)
    rclpy.spin_once(controller, timeout_sec=0.1)
    
    controller.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
