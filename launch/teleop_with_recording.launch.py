from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import AnyLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """
    Launch file to start Robomaster EP driver, teleop GUI, and data recorder.
    
    Usage:
        ros2 launch ep_core_teleop teleop_with_recording.launch.py
    """
    
    conn_type_arg    = DeclareLaunchArgument('conn_type',  default_value='ap',    description='Connection type: sta, ap, or rndis')
    gripper_arg      = DeclareLaunchArgument('gripper',    default_value='true',  description='Enable the gripper module')
    tof_0_arg        = DeclareLaunchArgument('tof_0',      default_value='True', description='Enable ToF sensor #0')
    tof_1_arg        = DeclareLaunchArgument('tof_1',      default_value='False', description='Enable ToF sensor #1')
    tof_2_arg        = DeclareLaunchArgument('tof_2',      default_value='False', description='Enable ToF sensor #2')
    tof_3_arg        = DeclareLaunchArgument('tof_3',      default_value='False', description='Enable ToF sensor #3')
    tof_rate_arg     = DeclareLaunchArgument('tof_rate',   default_value='10',    description='ToF sensor update rate')

    # Include the main robomaster_ros launch file with model=ep
    ep_launch = IncludeLaunchDescription(
        AnyLaunchDescriptionSource([
            PathJoinSubstitution([
                FindPackageShare('robomaster_ros'),
                'launch',
                'main.launch'
            ])
        ]),
        launch_arguments={
            'model':     'ep',
            'conn_type': LaunchConfiguration('conn_type'),
            'gripper':   LaunchConfiguration('gripper'),
            'tof_0':     LaunchConfiguration('tof_0'),
            'tof_1':     LaunchConfiguration('tof_1'),
            'tof_2':     LaunchConfiguration('tof_2'),
            'tof_3':     LaunchConfiguration('tof_3'),
            'tof_rate':  LaunchConfiguration('tof_rate'),
        }.items()
    )
    
    # Launch the teleop GUI
    teleop_gui_node = Node(
        package='ep_core_teleop',
        executable='teleop_gui',
        name='teleop_gui',
        output='screen',
    )
    
    # Launch the data recorder
    data_recorder_node = Node(
        package='ep_core_teleop',
        executable='data_recorder',
        name='data_recorder',
        output='screen',
        parameters=[
            {'output_dir': '~/robomaster_data'}
        ]
    )
    
    return LaunchDescription([
        conn_type_arg, gripper_arg,
        tof_0_arg, tof_1_arg, tof_2_arg, tof_3_arg, tof_rate_arg,
        ep_launch,
        teleop_gui_node,
        data_recorder_node,
    ])
