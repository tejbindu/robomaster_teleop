from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='ep_core_teleop',
            executable='teleop_gui',
            name='teleop_gui',
            output='screen',
            parameters=[],
        ),
    ])
