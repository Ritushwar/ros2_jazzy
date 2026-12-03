import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution, Command
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    my_pkg = get_package_share_directory('my_robot_description')
    rviz_config = os.path.join(my_pkg, 'rviz', 'rviz.rviz')
    gazebo_models_path, ignore_last_dir = os.path.split(my_pkg)
    os.environ["GZ_SIM_RESOURCE_PATH"] = os.environ.get("GZ_SIM_RESOURCE_PATH", "") + os.pathsep + gazebo_models_path

    rviz_launch_arg = DeclareLaunchArgument(
        name='rviz', default_value='true',
        description='Open RViz.'
    )

    world_arg = DeclareLaunchArgument(
        name='world', default_value='empty_world.sdf',
        description='Name of the Gazebo world file to load'
    )

    model_arg = DeclareLaunchArgument(
        name='model', default_value='my_bot.urdf',
        description='Name of the URDF description to load'
    )

    # Define the path to your URDF or Xacro file
    urdf_file_path = PathJoinSubstitution([
        my_pkg,  # Replace with your package name
        "urdf",
        LaunchConfiguration('model')  # Replace with your URDF or Xacro file
    ])

    # Launch Gazebo
    world_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(my_pkg, 'launch', 'gazebo.launch.py'),
        ),
        launch_arguments={
        'world': LaunchConfiguration('world'),
        }.items()
    )

    # Launch Rviz optional
    rviz_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(my_pkg, 'launch', 'rviz_urdf.launch.py'),
        ),
        condition=IfCondition(LaunchConfiguration('rviz')),
        launch_arguments={
        'world': LaunchConfiguration('world'),
        'gui':'true',
        'rvizconfig': rviz_config,
        'model': LaunchConfiguration('model')
        }.items(),
    )

    # Spawn the URDF model using the `/world/<world_name>/create` service
    spawn_urdf_node = Node(
        package="ros_gz_sim",
        executable="create",
        arguments=[
            "-name", "my_robot",
            "-topic", "robot_description",
            "-x", "0.0", "-y", "0.0", "-z", "0.5", "-Y", "0.0"  # Initial spawn position
        ],
        output="screen",
        parameters=[
            {'use_sim_time': True},
        ]
    )

    robot_state_publisher_node = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[
            {'robot_description': ParameterValue(Command(['xacro', ' ', urdf_file_path]),value_type=str),
             'use_sim_time': True},
        ],
        remappings=[
            ('/tf', 'tf'),
            ('/tf_static', 'tf_static')
        ]
    )

    # Node to bridge messages like /cmd_vel and /odom
    gz_bridge_params_path = os.path.join(
        get_package_share_directory("my_robot_description"),
        "config",
        "gz_bridge.yaml"
    )

    gz_bridge_node = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        arguments=[
            # "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock",
            # "/cmd_vel@geometry_msgs/msg/Twist@gz.msgs.Twist",
            # "/odom@nav_msgs/msg/Odometry@gz.msgs.Odometry",
            # "/joint_states@sensor_msgs/msg/JointState@gz.msgs.Model",
            # # "/tf@tf2_msgs/msg/TFMessage@gz.msgs.Pose_V",
            # "/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan",
            # "imu@sensor_msgs/msg/Imu@gz.msgs.IMU"
            '--ros-args', '-p',
            f'config_file:={gz_bridge_params_path}'
        ],
        output="screen",
        parameters=[
            {'use_sim_time': True},
        ]
    )
    # Trajectory node from Mogi_ROS
    trajectory_node = Node(
        package='mogi_trajectory_server',
        executable='mogi_trajectory_server',
        name='mogi_trajectory_server',
        parameters=[{'reference_frame_id': 'map',
                    'robot_frame_id': 'base_footprint',
                    'use_sim_time': True}]
    )

    ekf_node = Node(
        package='robot_localization',
        executable='ekf_node',
        name='ekf_filter_node',
        output='screen',
        parameters=[
            os.path.join(my_pkg, 'config', 'ekf.yaml'),
            {'use_sim_time': True},
             ]
    )
    trajectory_odom_topic_node = Node(
        package='mogi_trajectory_server',
        executable='mogi_trajectory_server_topic_based',
        name='mogi_trajectory_server_odom_topic',
        parameters=[{'trajectory_topic': 'trajectory_raw'},
                    {'odometry_topic': 'odom'}]
    )

    interactive_marker_config_file_path = os.path.join(
        get_package_share_directory('interactive_marker_twist_server'),
        'config',
        'planar.yaml'
    )

    interactive_marker_twist_server_node = Node(
        package='interactive_marker_twist_server',
        executable='marker_server',
        name='twist_server_node',
        parameters=[interactive_marker_config_file_path],
        output='screen',
    )

    ldo = LaunchDescription()
    # ldo.add_action(rviz_launch_arg)
    ldo.add_action(world_arg)
    ldo.add_action(model_arg)
    ldo.add_action(world_launch)
    ldo.add_action(robot_state_publisher_node)
    ldo.add_action(spawn_urdf_node)
    # ldo.add_action(rviz_launch)
    ldo.add_action(gz_bridge_node)
    ldo.add_action(trajectory_node)
    ldo.add_action(ekf_node)
    # ldo.add_action(trajectory_odom_topic_node)
    # ldo.add_action(interactive_marker_twist_server_node)

    return ldo