from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import AnyLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """Launch EP driver and goal-conditioned teleop."""
    
    # Arguments
    conn_type_arg = DeclareLaunchArgument('conn_type', default_value='ap')
    data_dir_arg = DeclareLaunchArgument('data_dir', default_value='~/robomaster_data_goal')
    
    # EP driver
    ep_launch = IncludeLaunchDescription(
        AnyLaunchDescriptionSource([
            PathJoinSubstitution([
                FindPackageShare('robomaster_ros'),
                'launch',
                'main.launch'
            ])
        ]),
        launch_arguments={
            'model': 'ep',
            'conn_type': LaunchConfiguration('conn_type'),
            'gripper': 'true',
        }.items()
    )
    
    # Goal-conditioned teleop
    goal_teleop_node = Node(
        package='ep_core_teleop',
        executable='goal_teleop_gui',
        name='goal_teleop_gui',
        output='screen',
        parameters=[{
            'output_dir': LaunchConfiguration('data_dir')
        }]
    )
    
    return LaunchDescription([
        conn_type_arg,
        data_dir_arg,
        ep_launch,
        goal_teleop_node,
    ])
