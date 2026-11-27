"""基础 launch 文件：同时启动 talker 与 listener。

提供两个参数：
  topic       —— 通信话题名，默认 chatter
  talker_name —— talker 的节点名，默认 talker
两者都用 LaunchConfiguration 读取，并在 Node 里通过 remappings 重映射话题。
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    topic = LaunchConfiguration('topic')
    talker_name = LaunchConfiguration('talker_name')

    declared_arguments = [
        DeclareLaunchArgument(
            'topic', default_value='chatter',
            description='talker 与 listener 通信使用的话题名'),
        DeclareLaunchArgument(
            'talker_name', default_value='talker',
            description='talker 的节点名'),
    ]

    talker = Node(
        package='demo_nodes_cpp',
        executable='talker',
        name=talker_name,
        output='screen',
        parameters=[{'topic': topic}],
        remappings=[('chatter', topic)],
    )

    listener = Node(
        package='demo_nodes_cpp',
        executable='listener',
        name='listener',
        output='screen',
        parameters=[{'topic': topic}],
        remappings=[('chatter', topic)],
    )

    return LaunchDescription(declared_arguments + [talker, listener])
