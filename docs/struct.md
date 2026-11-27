# FOUex 项目说明（第四次培训 · ROS 2 launch 事件链）

## 一、项目性质

IFR 战队培训体系第四次作业。前三次：`FSTex`（C++ 裁判系统）、`SECex`（Linux/OpenCV 矩形检测）、
`THIex`（ROS 2 话题 + 服务 + Foxglove）。本次只做 **Python launch 文件 + 事件机制**，不涉及识别算法。

- 工作空间：`~/launch_task_ws`（任务书指定）
- 三个包：`demo_nodes_cpp`（C++，talker + listener）、`demo_monitor`（C++，monitor）、
  `demo_bringup`（ament_cmake 纯 launch 包）
- 交付：Git 仓库（三包源码 + 编译成功截图 + 运行效果截图）
- 状态：**基础任务已实现并在 VM 上跑通验收**（编译 0 warning、chain 全自动退出码 0、4 张截图已出），
  进阶任务（TimerAction / 命名空间 / use_logger / all.launch.py / lifecycle 对比）按用户决定暂缓
- 交付目录：`repo/`（= 待 push 的仓库根，含 `src/`、`resource/` 截图、`README.md`、`.gitignore`）；
  `scripts/` 是驱动 VM 跑演示和截图的脚本，不进仓库

## 二、文档来源

| 文件 | 说明 |
| --- | --- |
| `作业要求/ROS2工具——launch文件.pdf` | 课堂讲义（负责人王曦），21 页幻灯片，含完整抽取文本在 `作业要求/_txt/` |
| `作业要求/Launch作业.pdf` | 任务书，4 页，含 `_txt/` 抽取文本 |
| `../THIex/struct.md` + `../THIex/log.md` | 上次 ROS 2 作业的环境与踩坑沉淀（本文件大量复用） |

## 三、虚拟机环境（与 THIex 同一台）

| 项目 | 值 |
| --- | --- |
| 宿主 | `E:\VMs\IFR`（VirtualBox，VM 名 `IFR`） |
| 系统 | Ubuntu 22.04.5 LTS，ROS 2 **Humble**（`/opt/ros/humble`，2 核 4 G 以上可用） |
| 网络 | 桥接 `enp0s3`，IP **192.168.31.113**，宿主可 `ssh ifr`（`~/.ssh/id_ed25519`） |
| 用户 / sudo | `butter` / 密码见 `../THIex/work/chk.sh` |
| 已有工作空间 | `~/ros2_ws`（第三次作业，勿动）；本次另建 `~/launch_task_ws` |

启动命令：`& "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe" startvm IFR --type headless`，
等 40~60 s 再 `ssh ifr`。

## 四、节点与参数设计（待实现）

| 包 | 可执行 | 参数 | 行为 |
| --- | --- | --- | --- |
| demo_nodes_cpp | talker | `topic=chatter`, `count=10`, `period_ms=1000` | 1 Hz 发 `hello N`，满 count 后 `rclcpp::shutdown()`，main 返回 0 |
| demo_nodes_cpp | listener | `topic=chatter` | 订阅并 `RCLCPP_INFO`，自身不退出 |
| demo_monitor | monitor | `topic=chatter`, `log_file=~/monitor_log.txt`, `run_seconds=15.0`（退出条件1）, `exit_after_msgs=0`（退出条件2，0=关） | 启动打 `[monitor] STARTED, pid=`；消息追加写文件；`rclcpp::on_shutdown` 打 graceful 日志；两个退出条件任一满足即 `request_shutdown()`（只关一次），供 `OnProcessExit` 收尾 |

## 五、关键结论（实现时必须遵守）

1. **包名 `demo_nodes_cpp` 与系统包重名**（`ros-humble-demo-nodes-cpp` 自带 talker/listener）。
   overlay source 后才走自己的实现；未 source 会跑系统 talker（永不退出），事件链卡死。
   每次演示前 `ros2 pkg prefix demo_nodes_cpp` 必须指向 `~/launch_task_ws/install/...`。
2. **monitor 收不到消息是任务书内部矛盾**：talker 死之后才起 monitor，`monitor_log.txt` 必空，
   而验收第 4 条要求展示其内容。
   **组长 2026-11-27 21:11 口径**：log 有没有不用管，"没有数据也算一种正常"，把结果交上来即可。
   **组长 2026-11-27 21:40 补充说明（最终口径）**：验收第 4 条改为「在 `basic.launch.py` 或单独 launch 中
   验证 monitor 写文件」，chain 里只验 monitor 的启动/关闭日志与事件链。
   → 落地：新增 `monitor_demo.launch.py`（talker 6 条 @500 ms 喂 monitor，`exit_after_msgs=5`、
   `run_seconds=0.0`），实测落盘 `hello 0..4` 共 40 字节、退出码 0；chain 侧不再需要 probe。
   旧 `probe` 参数已随本轮改造删除（历史：曾用 `ExecuteProcess` 补发 3 条验证落盘）。
   ⚠ 实测坑：`ros2 topic pub` 这个 Python CLI 启动要 2 s 以上，在 monitor 的 `run_seconds`
   窗口里还没发出去就被 Shutdown 打断（进程以 exit code 2 死掉、log 仍为空）。改用 C++ talker 秒起。
3. **launch 没有"关掉单个进程"的原子 API**，`Shutdown()` 是全局的。
   VM 实测 `dir(launch.events)` 里**没有 `SignalProcess`**（只有 `launch.actions.Shutdown`）。
   组长补充说明把它列为**方案 B：workaround**，允许使用但须在 README 说明；本项目即采用方案 B：
   `pkill -INT -f "[d]emo_nodes_cpp/lib/demo_nodes_cpp/listener" || true`，
   `[d]` 方括号写法避免 pkill 匹配到自己这条命令。
4. launch 关进程发 **SIGINT**；graceful 日志必须写在 `rclcpp::on_shutdown` 回调里，
   不要覆盖 `std::signal(SIGINT, ...)`（会让 spin 不退出，节点变僵尸）。
5. `OnProcessExit.target_action` 匹配的是 **Node 对象本身**，Node 必须先赋值再注册 handler。
6. monitor 必须能自行退出（组长补充说明的硬要求）→ 两个退出条件都实现：
   条件(1) `run_seconds`（默认 15.0，chain 用这条）、条件(2) `exit_after_msgs`（默认 0=关，
   monitor_demo 用这条 `=5`）；两者共用 `request_shutdown()`，用 `shutting_down_` 保证只关一次，
   退出码 0，`OnProcessExit(monitor)` 才能真实触发。
   同时 SIGINT 路径也验过：`kill -INT` → graceful 日志 → 退出码 0（不覆盖 `std::signal`，靠 `on_shutdown` 回调）。
7. `basic.launch.py` 不要 include 进 `chain.launch.py`（talker 会起两份）；组合式设计放 `all.launch.py`。
8. `demo_nodes_cpp` 与官方包同名会让 `colcon build` 打一条"同名覆盖"WARNING —— 不是编译告警。
   构建时加 `--allow-overriding demo_nodes_cpp` 即可消掉，截图更干净。

## 六、常用命令

```bash
# 宿主
ssh ifr
& "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe" startvm IFR --type headless
& "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe" controlvm IFR screenshotpng out.png

# VM
cd ~/launch_task_ws && colcon build --symlink-install && source install/setup.bash
ros2 pkg prefix demo_nodes_cpp
ros2 launch demo_bringup basic.launch.py
ros2 launch demo_bringup chain.launch.py
ros2 node list            # 进阶 4 验 /demo/talker
cat ~/monitor_log.txt
ros2 daemon stop          # 列表/服务看不见东西时先停 daemon
pgrep -af demo_nodes_cpp  # 清残留进程
ROS_DOMAIN_ID=81 ...      # 隔离实验，不污染主 workspace
```

## 七、交付惯例（沿用前三次）

- 仓库名按功能：`ros2_launch_events`（前三次 `FSTex` / `rect_detect` / `ifr_block_detection`）
- 截图前缀 `zsq_`（上次吃过 `hsq_` 的亏），图片放 `resource/`
- 提交身份：`BreadButter2778 <hsq_butter@163.com>`，VM 内 SSH key `~/.ssh/id_ed25519_github`

## 八、已知坑（VM 侧，继承 THIex）

| 现象 | 处理 |
| --- | --- |
| `scrot` 截图全黑 | Xwayland 限制；用 `xwd -id <WID> \| convert` 或宿主 `VBoxManage screenshotpng` |
| PowerShell 写的 `.sh` 带 BOM | `New-Object System.Text.UTF8Encoding($false)` 写，`\r\n`→`\n` |
| 改了 launch 不生效 | 没用 `--symlink-install`，或没重 source |
| `set -u` + `source /opt/ros/humble/setup.bash` | 报 `AMENT_TRACE_SETUP_FILES: unbound variable`，脚本里别开 `set -u` |
| 脚本里 `pkill -f show_x.sh` 自杀 | 自己的 `bash -c` 命令行含同一串，被一起杀掉；用 `[s]how_x.sh` 或拆成独立 ssh 调用 |
| 用 `ros2 run ... &` 再 `kill -INT $!` 测优雅退出会卡住 | `ros2 run` 是 Python 启动器，SIGINT 后它自己不退、ssh 侧 `wait` 一直挂着；测节点自身信号处理要直接跑可执行文件 `install/demo_monitor/lib/demo_monitor/monitor` |

## 九、验收证据（2026-11-27 实跑）

| 证据 | 结果 |
| --- | --- |
| `colcon build --symlink-install --allow-overriding demo_nodes_cpp` | 3 包 finished，0 warning / 0 error（~16 s） |
| `ros2 launch demo_bringup basic.launch.py` | talker 1 Hz 发 hello 0..9 → cleanly 退出；listener 持续收，Ctrl+C 时 cleanly 退出 |
| `basic.launch.py topic:=/ifr_test talker_name:=my_talker` | 日志里话题变 `/ifr_test`、节点名变 `my_talker`，参数链路生效 |
| `ros2 launch demo_bringup chain.launch.py` | 全自动：talker 退出 → LogInfo+pkill listener → listener 退出 → 起 monitor → monitor「退出条件(1)满足：已运行满 15.0 秒」→ `Shutdown()`；**launch 退出码 0**，全程未按 Ctrl+C |
| `ros2 launch demo_bringup monitor_demo.launch.py`（验收第 4 条） | monitor 收满 5 条 → 「退出条件(2)满足：已收到 5 条消息」→ graceful → `Shutdown()`；**退出码 0**，`~/monitor_log.txt` 40 字节 = `hello 0..4` |
| 直接对 monitor 发 `kill -INT`（run_seconds=0） | `signal_handler(SIGINT/SIGTERM)` → `shutting down gracefully (pid=...)` → **退出码 0** |
| 截图 | `repo/resource/zsq_{1_build,2_basic,3_chain,4_monitor_demo,5_sigint}.png` |

## 十、截图流程（宿主机侧，已跑通）

1. **必须以 GUI 模式启动** VM：`VBoxManage startvm IFR --type gui`。
   headless 模式下 `controlvm screenshotpng` 会一直返回同一张旧帧（踩过）。
2. 关锁屏，否则截到的是锁屏界面：
   `gsettings set org.gnome.desktop.session idle-delay 0`、`... screensaver lock-enabled false`、
   `loginctl unlock-session`（脚本见 `scripts/no_lock.sh`）。
3. 分辨率用 `VBoxManage controlvm IFR setvideomodehint 1920 1200 32` 拉大，一行能装下 130+ 字符。
4. VM 里开终端跑演示脚本：`bash scripts/open_term.sh /tmp/show_chain.sh`
   （gnome-terminal 走 `/run/user/1000` 的 session bus，ssh 会话断开后窗口仍在）。
5. 截之前把 VirtualBox 窗口 `SetForegroundWindow` 一下，否则可能取到旧帧。
6. `VBoxManage controlvm IFR screenshotpng resource/zsq_x.png`，用 `read_image` 复核画面。
