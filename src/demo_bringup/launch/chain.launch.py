"""事件链 launch 文件：全程无人值守，自动跑完并退出。

事件链：
  talker 发满 10 条自行退出（rclcpp::shutdown()，main 返回 0）
    -> OnProcessExit(talker)  : LogInfo + 关闭 listener
    -> OnProcessExit(listener): 启动 monitor
    -> OnProcessExit(monitor) : EmitEvent(Shutdown()) 结束整个 launch

两处需要说明的实现选择（详见 README）：
1) 关闭 listener 用的是 workaround：
   ROS 2 launch 没有"只关掉某一个 Node action"的 API（Shutdown() 是全局的，Humble 的
   launch.events 里也没有 SignalProcess），所以由 OnProcessExit(talker) 触发一条
   ExecuteProcess 执行 `pkill -INT -f <listener 可执行文件全路径>`，只给 listener 发
   SIGINT。命令里的 [d] 方括号写法是为了让 pkill 不要匹配到自己这条命令。
2) monitor 的退出条件是"(1) 运行满 15 秒自动退出"：monitor 参数 run_seconds 默认 15.0，
   到点自己调用 rclcpp::shutdown()，于是 OnProcessExit(monitor) 能真实触发。
   另一个条件（收满 5 条消息退出）在 monitor_demo.launch.py 里演示。

参数：
  topic       话题名，默认 chatter
  talker_name talker 节点名，默认 talker
  log_file    monitor 的落盘文件，默认 ~/monitor_log.txt
"""

import os

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    EmitEvent,
    ExecuteProcess,
    LogInfo,
    RegisterEventHandler,
)
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

# 只关 listener：按可执行文件全路径匹配，[d] 的写法避免 pkill 匹配到它自己这条命令。
KILL_LISTENER_CMD = 'pkill -INT -f "[d]emo_nodes_cpp/lib/demo_nodes_cpp/listener" || true'


def generate_launch_description():
    topic = LaunchConfiguration('topic')
    talker_name = LaunchConfiguration('talker_name')
    log_file = LaunchConfiguration('log_file')

    declared_arguments = [
        DeclareLaunchArgument(
            'topic', default_value='chatter',
            description='talker 与 listener 通信使用的话题名'),
        DeclareLaunchArgument(
            'talker_name', default_value='talker',
            description='talker 的节点名'),
        DeclareLaunchArgument(
            'log_file', default_value=os.path.expanduser('~/monitor_log.txt'),
            description='monitor 的落盘文件路径'),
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

    monitor = Node(
        package='demo_monitor',
        executable='monitor',
        name='monitor',
        output='screen',
        parameters=[{
            'topic': topic,
            'log_file': log_file,
            # 退出条件(1)：启动后运行满 15 秒自动退出
            'run_seconds': 15.0,
        }],
        remappings=[('chatter', topic)],
    )

    # talker 退出 -> 打日志 + 关闭 listener（workaround，见文件头说明）
    on_talker_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=talker,
            on_exit=[
                LogInfo(msg='[chain] talker 已退出（发满 10 条），现在关闭 listener'),
                ExecuteProcess(cmd=['bash', '-lc', KILL_LISTENER_CMD], output='screen'),
            ],
        )
    )

    # listener 退出 -> 启动 monitor
    on_listener_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=listener,
            on_exit=[
                LogInfo(msg='[chain] listener 已被关闭，现在启动 monitor'),
                monitor,
            ],
        )
    )

    # monitor 退出 -> 关闭整个 launch
    on_monitor_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=monitor,
            on_exit=[
                LogInfo(msg='[chain] monitor 已退出，emit Shutdown() 结束整个 launch'),
                EmitEvent(event=Shutdown(reason='事件链已跑完：talker -> listener -> monitor')),
            ],
        )
    )

    return LaunchDescription(
        declared_arguments + [
            talker,
            listener,
            on_talker_exit,
            on_listener_exit,
            on_monitor_exit,
        ]
    )
