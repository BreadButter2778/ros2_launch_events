# ros2_launch_events

IFR 战队第四次培训作业：ROS 2（Humble）**launch 文件 + 事件机制**。
三个包通过 `RegisterEventHandler` / `OnProcessExit` 串成一条自动收尾的事件链，全程不需要按 Ctrl+C。

> 本版已按组长 2026-11-27 的补充说明调整：
> monitor 改成**能自行退出**（两个条件二选一，见第五节）、关闭 listener 明确标为**方案 B workaround**、
> monitor 写文件能力改到**单独的 `monitor_demo.launch.py`** 里验证（chain 只验启动/关闭日志与事件链）。

## 一、目录结构

```
src/
├── demo_nodes_cpp/            # C++ 节点：talker / listener
│   ├── src/talker.cpp         # 1 Hz 发 "hello N"，发满 count 条后 rclcpp::shutdown()，main 返回 0
│   └── src/listener.cpp       # 只订阅、打印，自身不退出
├── demo_monitor/              # C++ 节点：monitor
│   └── src/monitor.cpp        # 启动/关闭打醒目日志（含 pid）；消息追加写入文件；两个主动退出条件
└── demo_bringup/              # 纯 launch 包
    └── launch/
        ├── basic.launch.py      # 同时启动 talker + listener，带 launch 参数与 remappings
        ├── chain.launch.py      # 事件链：talker 退出 → 关 listener → 起 monitor → monitor 退出 → Shutdown
        └── monitor_demo.launch.py # 单独验证 monitor 订阅 + 落盘（验收第 4 条）
resource/                      # 验收截图
docs/
├── struct.md                  # 项目结构、关键设计结论、已知坑、验收证据
├── code.md                    # 每个函数的「做什么 / 执行步骤 / 坑」黑盒说明书
└── log.md                     # 改动流水账
```

## 二、编译与运行

```bash
# 依赖：ROS 2 Humble，工作空间 ~/launch_task_ws
cd ~/launch_task_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install --allow-overriding demo_nodes_cpp
source install/setup.bash

# 基础任务一：basic
ros2 launch demo_bringup basic.launch.py
ros2 launch demo_bringup basic.launch.py topic:=/ifr_test talker_name:=my_talker

# 基础任务二：事件链，会自动跑完并退出（退出码 0），中途不需要 Ctrl+C
ros2 launch demo_bringup chain.launch.py

# 验收第 4 条：单独验证 monitor 的订阅 + 写文件（收满 5 条即退出）
ros2 launch demo_bringup monitor_demo.launch.py
cat ~/monitor_log.txt
```

> `--allow-overriding demo_nodes_cpp`：本包与 ROS 官方自带的 `demo_nodes_cpp` 同名，
> 这个参数只是关掉 colcon 的"同名覆盖"提示，与编译告警无关。
> **每次跑之前确认 `ros2 pkg prefix demo_nodes_cpp` 指向本工作空间**，否则会跑到系统里那个永不退出的 talker，
> 事件链会卡在第一环。

## 三、节点与参数

| 可执行 | 参数 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `demo_nodes_cpp talker` | `topic` | `chatter` | 发布话题 |
| | `count` | `10` | 发满多少条后退出（main 返回 0） |
| | `period_ms` | `1000` | 发布周期 |
| `demo_nodes_cpp listener` | `topic` | `chatter` | 订阅话题 |
| `demo_monitor monitor` | `topic` | `chatter` | 订阅话题 |
| | `log_file` | `monitor_log.txt` | 追加写入的文件 |
| | `run_seconds` | `15.0` | **退出条件(1)**：运行满这么多秒自动退出；`<=0` 关闭该条件 |
| | `exit_after_msgs` | `0` | **退出条件(2)**：收满这么多条消息自动退出；`0` 关闭该条件 |

launch 参数：`basic.launch.py` 用 `topic` / `talker_name`；`chain.launch.py` 用 `topic` / `talker_name` / `log_file`；
`monitor_demo.launch.py` 用 `topic` / `log_file` / `count` / `period_ms` / `exit_after_msgs`。

## 四、事件链设计

```
talker 发满 10 条 → rclcpp::shutdown() → main 返回 0
        │
        └─ OnProcessExit(talker)
             ├─ LogInfo("[chain] talker 已退出（发满 10 条），现在关闭 listener")
             └─ ExecuteProcess: pkill -INT -f "[d]emo_nodes_cpp/lib/demo_nodes_cpp/listener"   ← 方案 B workaround
                     │
                     └─ OnProcessExit(listener)
                          ├─ LogInfo("[chain] listener 已被关闭，现在启动 monitor")
                          └─ monitor 节点（run_seconds=15.0）
                                  │
                                  └─ OnProcessExit(monitor)
                                       ├─ LogInfo("[chain] monitor 已退出，emit Shutdown()")
                                       └─ EmitEvent(Shutdown())
```

几个实现上的关键点：

1. **关闭 listener 用的是方案 B（workaround）**：ROS 2 launch 没有"只关掉某一个 Node action"的原子 API
   ——`Shutdown()` 是全局的，Humble 的 `launch.events` 里也没有 `SignalProcess`——所以由
   `OnProcessExit(talker)` 触发一条 `ExecuteProcess` 执行 `pkill -INT -f <listener 可执行文件全路径>`，
   只给 listener 发 SIGINT。命令里的 `[d]emo_nodes_cpp` 方括号写法是为了让 pkill **不要匹配到自己这条命令**。
   这是已知的 workaround，不是官方推荐做法。
2. **优雅关闭日志写在 `rclcpp::on_shutdown` 回调里**，而不是 `std::signal(SIGINT, ...)`：
   覆盖信号处理会让 `rclcpp::spin()` 不返回，节点变成杀不掉的僵尸，`OnProcessExit` 永远不会触发。
3. `OnProcessExit.target_action` 匹配的是 **Node 对象本身**，所以必须先创建 Node、再注册 handler。
4. **monitor 必须能自行退出**（组长要求）：本实现两个条件都做了，`chain` 里用条件(1) 15 秒，
   `monitor_demo` 里用条件(2) 收满 5 条；两条路径的退出码都是 0，所以 `OnProcessExit(monitor)` 能真实触发。

## 五、monitor 的两个退出条件与"写文件"验收

组长补充说明要求 monitor 在**任一条件**满足时调用 `rclcpp::shutdown()` 并正常返回（退出码 0），
二选一即可，README 里说明选了哪种。本实现两个都实现成了参数，按场景各用其中一条：

| 场景 | 用哪个条件 | 参数 | 结果 |
| --- | --- | --- | --- |
| `chain.launch.py`（事件链） | **(1) 运行满 15 秒自动退出** | `run_seconds:=15.0`（`exit_after_msgs` 保持 0） | 日志「退出条件(1)满足：已运行满 15.0 秒」→ 退出码 0 → 触发 `Shutdown()` |
| `monitor_demo.launch.py`（写文件验收） | **(2) 收满 5 条消息退出** | `exit_after_msgs:=5`（`run_seconds:=0.0` 关掉条件 1） | 日志「退出条件(2)满足：已收到 5 条消息」→ 退出码 0 → 文件里 5 行 |

关于 `monitor_log.txt`：`chain` 里 monitor 是在 talker/listener 都退出**之后**才启动的，此时 `/chatter`
上已无发布者，所以这一轮文件是空的——按组长口径，chain 只验"monitor 的启动/关闭日志 + 事件链本身"，
**写文件能力在 `monitor_demo.launch.py` 里单独验证**（截图 4：5 行 `hello 0..4`，40 字节）。

## 六、验收截图

| 文件 | 内容 |
| --- | --- |
| `resource/zsq_1_build.png` | 三包从零编译，0 warning / 0 error |
| `resource/zsq_2_basic.png` | `basic.launch.py`：talker 发完 10 条 cleanly 退出，listener 持续接收 |
| `resource/zsq_3_chain.png` | `chain.launch.py` 全自动跑完：monitor「退出条件(1)满足」→ `Shutdown()`，退出码 0（中途未按 Ctrl+C） |
| `resource/zsq_4_monitor_demo.png` | `monitor_demo.launch.py`：monitor 收满 5 条触发条件(2)，`monitor_log.txt` 写入 `hello 0..4`（40 字节） |
| `resource/zsq_5_sigint.png` | 单独给 monitor 发 SIGINT：打印 `shutting down gracefully` 后主动退出，退出码 0 |

## 七、环境

- Ubuntu 22.04.5 + ROS 2 Humble
- `colcon build --symlink-install`，编译器 g++（`-Wall -Wextra -Wpedantic`）
