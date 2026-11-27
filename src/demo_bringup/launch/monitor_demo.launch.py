"""验证 monitor 的订阅 + 落盘 + 关闭日志（组长补充说明中"验收第 4 条"要求的那一场）。

和 chain.launch.py 的区别：
  - monitor 在这里被"喂"到消息：talker 以 2 Hz 发 6 条，monitor 收满 5 条即满足退出条件(2)，
    主动调用 rclcpp::shutdown()，所以 make_demo 结束时 ~/monitor_log.txt 里一定有内容。
  - 这里把 run_seconds 置 0（关闭条件(1)），专测条件(2)，避免两个条件互相干扰。

事件链：
  talker 发 6 条后自行退出；monitor 收到第 5 条时退出
    -> OnProcessExit(monitor) -> EmitEvent(Shutdown()) 结束 launch

参数：
  topic           话题名，默认 chatter
  log_file        monitor 的落盘文件，默认 ~/monitor_log.txt
  count           talker 发送条数，默认 6
  period_ms       talker 发送周期，默认 500 ms
  exit_after_msgs monitor 收满多少条退出，默认 5
"""

import os

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    EmitEvent,
    LogInfo,
    RegisterEventHandler,
)
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    topic = LaunchConfiguration('topic')
    log_file = LaunchConfiguration('log_file')
    count = LaunchConfiguration('count')
    period_ms = LaunchConfiguration('period_ms')
    exit_after_msgs = LaunchConfiguration('exit_after_msgs')

    declared_arguments = [
        DeclareLaunchArgument(
            'topic', default_value='chatter',
            description='talker 与 monitor 通信使用的话题名'),
        DeclareLaunchArgument(
            'log_file', default_value=os.path.expanduser('~/monitor_log.txt'),
            description='monitor 的落盘文件路径'),
        DeclareLaunchArgument(
            'count', default_value='6',
            description='talker 发送的消息条数'),
        DeclareLaunchArgument(
            'period_ms', default_value='500',
            description='talker 的发送周期（毫秒）'),
        DeclareLaunchArgument(
            'exit_after_msgs', default_value='5',
            description='monitor 收满多少条消息后自动退出'),
    ]

    talker = Node(
        package='demo_nodes_cpp',
        executable='talker',
        name='talker',
        output='screen',
        parameters=[{
            'topic': topic,
            'count': count,
            'period_ms': period_ms,
        }],
        remappings=[('chatter', topic)],
    )

    monitor = Node(
        package='demo_monitor',
        executable='monitor',
        name='monitor',
        output='screen',
        parameters=[{
            'topic': topic,
            'log_file': log_file,
            # 关掉条件(1)，只测条件(2)：收满 exit_after_msgs 条即退出
            'run_seconds': 0.0,
            'exit_after_msgs': exit_after_msgs,
        }],
        remappings=[('chatter', topic)],
    )

    on_monitor_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=monitor,
            on_exit=[
                LogInfo(msg='[monitor_demo] monitor 已退出，emit Shutdown() 结束本次验证'),
                EmitEvent(event=Shutdown(reason='monitor 写文件能力已验证')),
            ],
        )
    )

    return LaunchDescription(declared_arguments + [monitor, talker, on_monitor_exit])
