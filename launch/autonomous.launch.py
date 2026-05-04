from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import AnyLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """Launch EP driver and autonomous control together."""
    
    # Arguments
    conn_type_arg = DeclareLaunchArgument('conn_type', default_value='ap')
    model_path_arg = DeclareLaunchArgument('model_path', description='Path to model checkpoint')
    model_type_arg = DeclareLaunchArgument('model_type', default_value='resnet18')
    frame_stack_arg = DeclareLaunchArgument('frame_stack', default_value='1')
    control_freq_arg = DeclareLaunchArgument('control_freq', default_value='10')
    data_dir_arg = DeclareLaunchArgument('data_dir', default_value='~/robomaster_data')
    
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
    
    # Autonomous control
    autonomous_node = Node(
        package='ep_core_teleop',
        executable='autonomous_control',
        name='autonomous_control',
        output='screen',
        arguments=[
            '--model', LaunchConfiguration('model_path'),
            '--model_type', LaunchConfiguration('model_type'),
            '--frame_stack', LaunchConfiguration('frame_stack'),
            '--control_freq', LaunchConfiguration('control_freq'),
        ]
    )
    
    # Data recorder
    recorder_node = Node(
        package='ep_core_teleop',
        executable='data_recorder',
        name='data_recorder',
        output='screen',
        arguments=['--data_dir', LaunchConfiguration('data_dir')]
    )
    
    return LaunchDescription([
        conn_type_arg,
        model_path_arg,
        model_type_arg,
        frame_stack_arg,
        control_freq_arg,
        data_dir_arg,
        ep_launch,
        autonomous_node,
        recorder_node,
    ])
