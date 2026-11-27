# FOUex 代码说明书（ROS 2 launch 事件链）

路径都相对 `repo/`。行号对不上就说明代码被改过而本文档没跟上，先修文档再继续。

## 模块 src/demo_nodes_cpp/src/talker.cpp — 定时发布者，发满 N 条自行退出

| 函数 | 位置 | 做什么 | 执行步骤 | 副作用 / 坑 |
| --- | --- | --- | --- | --- |
| `Talker::Talker()` | src/demo_nodes_cpp/src/talker.cpp:14 | 建发布者与定时器 | 读参数 `topic`/`count`/`period_ms` → `create_publisher`(队列 10) → `create_wall_timer` 绑 lambda → 打一行 started | 参数在构造期才 declare，launch 传 `parameters=[{'topic': ...}]` 必须与声明名完全一致 |
| `Talker::on_timer()` | src/demo_nodes_cpp/src/talker.cpp:32 | 发一条并判断收尾 | 组 `"hello " + count_` → publish → `RCLCPP_INFO` → `++count_` → `count_ >= max_count_` 时 `timer_->cancel()` + `rclcpp::shutdown()` | `shutdown()` 在回调里调，`spin()` 随即返回；`main` 里的二次 `shutdown()` 已被 `rclcpp::ok()` 挡住，不会重复触发回调 |
| `main()` | src/demo_nodes_cpp/src/talker.cpp:56 | 进程入口 | `rclcpp::init` → 作用域内 `make_shared<Talker>()` + `spin` → 作用域结束 node 析构 → `rclcpp::ok()` 为假则跳过 shutdown → `return 0` | node 必须在作用域内持有；若直接 `spin(make_shared<...>())`，临时对象在 spin 返回后立刻析构，后续 shutdown 回调会拿到悬垂 `this` |

## 模块 src/demo_nodes_cpp/src/listener.cpp — 纯订阅者

| 函数 | 位置 | 做什么 | 执行步骤 | 副作用 / 坑 |
| --- | --- | --- | --- | --- |
| `Listener::Listener()` | src/demo_nodes_cpp/src/listener.cpp:11 | 建订阅 | 读参数 `topic` → `create_subscription` 绑 lambda（lambda 内 `RCLCPP_INFO` 打印收到的内容）→ 打 started 日志 | 自身永不退出，只能被外部信号（launch 的 `pkill -INT`）结束 |
| `main()` | src/demo_nodes_cpp/src/listener.cpp:30 | 进程入口 | 同 talker：`init` → 作用域内持有 node + `spin` → `ok()` 后 shutdown → `return 0` | 被 SIGINT 结束时退出码是信号值，launch 日志里可能显示非 0，但 `process has finished cleanly` 说明是信号正常收尾 |

## 模块 src/demo_monitor/src/monitor.cpp — 启动/关闭留痕 + 消息落盘

| 函数 | 位置 | 做什么 | 执行步骤 | 副作用 / 坑 |
| --- | --- | --- | --- | --- |
| `Monitor::Monitor()` | src/demo_monitor/src/monitor.cpp:21 | 装配日志、订阅、退出定时器 | 读 `topic`/`log_file`/`run_seconds`/`exit_after_msgs` → `ofstream` 追加打开文件（失败打 ERROR） → 打 `[monitor] STARTED, pid=` 横幅 → `create_subscription` → 注册 `rclcpp::on_shutdown` 回调 → `run_seconds>0` 时建一次性 wall timer | 文件以 `std::ios::app` 打开，多次运行会累加；`run_seconds` 默认 15.0（退出条件 1），`exit_after_msgs` 默认 0（关闭条件 2） |
| on_shutdown 回调 | src/demo_monitor/src/monitor.cpp:54 | 优雅关闭日志 | `std::printf("[monitor] ==== shutting down gracefully (pid=%d) ====")` → `fflush(stdout)` → 文件 `flush` + `close` | 用 printf 而不是 RCLCPP_WARN，因为 shutdown 阶段 rclcpp 的日志链路可能已弱化；捕获的是 `this`，靠 main 里的作用域顺序保证回调先于析构 |
| `Monitor::request_shutdown()` | src/demo_monitor/src/monitor.cpp:63 | 两个退出条件的公共出口 | `shutting_down_` 已为真则直接 return → 置真 → `rclcpp::shutdown()` | 只关一次：条件(1)(2) 与 SIGINT 可能同时到，重复调 `shutdown()` 会让 `on_shutdown` 回调跑两遍 |
| 退出定时器 lambda（条件 1） | src/demo_monitor/src/monitor.cpp:72 | 运行满 N 秒自行结束 | 打 WARN `退出条件(1)满足：已运行满 %.1f 秒` → `exit_timer_->cancel()` → `request_shutdown()` | 由 `create_wall_timer` 一次性触发；chain.launch.py 用 `run_seconds=15.0` 走这条路 |
| `Monitor::on_msg()` | src/demo_monitor/src/monitor.cpp:86 | 收消息并落盘，够数即退出 | 打 INFO 收到内容 → 文件未关时 `log_ << data << '\n'` + `flush()` → `++msg_count_` → `exit_after_msgs_>0 && msg_count_>=exit_after_msgs_` 时打 WARN `退出条件(2)满足` 并 `request_shutdown()` | 每条都 flush，进程被强杀也不丢已写内容；monitor_demo.launch.py 用 `exit_after_msgs=5` 走这条路 |
| `main()` | src/demo_monitor/src/monitor.cpp:103 | 进程入口 | 同 talker 的作用域写法 | 同悬垂 `this` 的注意点 |

## 模块 src/demo_bringup/launch/basic.launch.py — 基础任务一

| 函数 | 位置 | 做什么 | 执行步骤 | 副作用 / 坑 |
| --- | --- | --- | --- | --- |
| `generate_launch_description()` | src/demo_bringup/launch/basic.launch.py:15 | 组装 talker + listener | 取 `LaunchConfiguration('topic')`/`('talker_name')` → 两个 `DeclareLaunchArgument`（默认 `chatter`/`talker`） → `Node(talker, name=talker_name, parameters=[{'topic': topic}], remappings=[('chatter', topic)])` → 同构的 listener → `LaunchDescription([...])` | 话题同时靠参数和 remapping 设置，二者一致才对；`name` 传 LaunchConfiguration 时默认值即 `talker` |

## 模块 src/demo_bringup/launch/chain.launch.py — 基础任务二（事件链）

| 函数 | 位置 | 做什么 | 执行步骤 | 副作用 / 坑 |
| --- | --- | --- | --- | --- |
| `generate_launch_description()` | src/demo_bringup/launch/chain.launch.py:51 | 组装整条事件链 | 取三个 `LaunchConfiguration` → 声明 `topic`/`talker_name`/`log_file` → 建 `talker`、`listener`、`monitor`（`run_seconds=15.0`，退出条件 1） → 建 `on_talker_exit`(LogInfo + `ExecuteProcess pkill -INT`) → `on_listener_exit`(LogInfo + monitor) → `on_monitor_exit`(LogInfo + `EmitEvent(Shutdown())`) → `LaunchDescription` | 顺序上 Node 必须先赋值再注册 handler（`target_action` 比的是对象）；`pkill` 模式用 `[d]emo_nodes_cpp` 防自杀；`Shutdown()` 是全局的，所以关单个 listener 只能用 pkill（方案 B workaround） |

## 模块 src/demo_bringup/launch/monitor_demo.launch.py — 验收第 4 条：monitor 写文件

| 函数 | 位置 | 做什么 | 执行步骤 | 副作用 / 坑 |
| --- | --- | --- | --- | --- |
| `generate_launch_description()` | src/demo_bringup/launch/monitor_demo.launch.py:40 | 用 talker 喂 monitor，验订阅+落盘 | 声明 `topic`/`log_file`/`count=6`/`period_ms=500`/`exit_after_msgs=5` → 建 `talker`(6 条 @500ms) → 建 `monitor`(`run_seconds=0.0` 关条件 1、`exit_after_msgs=5` 走条件 2) → `on_monitor_exit`(LogInfo + `EmitEvent(Shutdown())`) → `LaunchDescription` | monitor 必须排在 talker 之前启动，否则前几条消息会漏收；`run_seconds=0.0` 是关键，否则 15 秒条件会抢先掐断验证 |

## 主流程

1. `ros2 launch demo_bringup chain.launch.py` → launch 解析动作树，按 `LaunchDescription` 里的实体顺序启动 `talker`(pid A)、`listener`(pid B)，并登记四个事件处理器。
2. talker 每 1 s 发一条，第 10 条后 `rclcpp::shutdown()`，进程以 0 退出。
3. launch 收到进程退出 → 触发 `OnProcessExit(talker)` → 打印 `[chain] talker 已退出…` → 起 `bash -lc pkill -INT -f "[d]emo_nodes_cpp/…/listener"`。
4. listener 收到 SIGINT → `rclcpp::spin` 返回 → 进程退出（日志 `signal_handler(SIGINT/SIGTERM)` + `finished cleanly`）。
5. 触发 `OnProcessExit(listener)` → 打印文案 → 启动 `monitor`(pid C)。
6. monitor 打开 `~/monitor_log.txt`（app）→ 打 STARTED 横幅 → 此时 `/chatter` 已无发布者，本轮不产生数据（chain 不验写文件）。
7. `run_seconds=15.0` 到点 → monitor 打「退出条件(1)满足」→ `request_shutdown()` → `on_shutdown` 回调打 graceful 横幅 → 进程退出码 0。
8. 触发 `OnProcessExit(monitor)` → 打印文案 → `EmitEvent(Shutdown(reason='事件链已跑完…'))` → launch 依次收尾，**退出码 0**。

## 主流程（monitor_demo.launch.py，验收第 4 条）

1. `ros2 launch demo_bringup monitor_demo.launch.py` → 先起 `monitor`(pid A)，再起 `talker`(pid B)。
2. talker 以 500 ms 周期发 6 条；monitor 每条打印并 flush 落盘到 `~/monitor_log.txt`。
3. 收到第 5 条时 `msg_count_` 达标 → monitor 打「退出条件(2)满足：已收到 5 条消息」→ `request_shutdown()` → graceful 横幅 → 退出码 0。
4. 触发 `OnProcessExit(monitor)` → 打印「[monitor_demo] monitor 已退出，emit Shutdown()」→ `Shutdown()` 给还在跑的 talker 发 SIGINT → talker `signal_handler(SIGINT/SIGTERM)` + cleanly 退出。
5. launch 退出码 **0**，`cat ~/monitor_log.txt` 得到 `hello 0..4`（40 字节）。
