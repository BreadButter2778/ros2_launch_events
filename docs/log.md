# FOUex 改动流水账

- 2026-11-27 [lead] repo/src/ — 写出三包源码：talker（满 10 条 shutdown 且 main 返回 0）/ listener（只订阅）/ monitor（on_shutdown 打 graceful、run_seconds 自退），以及 basic.launch.py、chain.launch.py。为什么：基础任务要求，坑点集中在"只关 listener"和 SIGINT 优雅日志两处。
- 2026-11-27 [lead] VM ~/launch_task_ws — 三包 `colcon build --symlink-install --allow-overriding demo_nodes_cpp` 通过，0 warning；basic 与 chain 实跑：chain 全自动退出码 0。为什么：`demo_nodes_cpp` 与官方同名，不加 `--allow-overriding` 会多一条覆盖 WARNING。
- 2026-11-27 [lead] repo/src/demo_bringup/launch/chain.launch.py — probe 分支从 `ros2 topic pub` 改成 `ros2 run demo_nodes_cpp talker -p count:=3 -p period_ms:=300`，monitor 的 run_seconds 从 3.0 提到 5.0。为什么：Python CLI 启动 2 s 以上，还没发出去就被 Shutdown 打断，进程 exit code 2 且 log 仍为空。
- 2026-11-27 [lead] FOUex/struct.md — 补"验收证据"与"截图流程"两节，并记录 headless 下 screenshotpng 取到旧帧、锁屏会截到锁屏界面两个新坑。
- 2026-11-27 [lead] repo/resource/ — 出 4 张验收截图（build / basic / chain / chain+probe），VM 以 GUI 模式 + 1920x1200 抓取。
- 2026-11-27 [lead] repo/src/demo_monitor/src/monitor.cpp — 按组长 21:40 补充说明新增退出条件(2)：参数 `exit_after_msgs`（默认 0=关）、`run_seconds` 默认 3.0→15.0，抽出 `request_shutdown()` 用 `shutting_down_` 只关一次。为什么：monitor 必须能自行退出（退出码 0），否则 `OnProcessExit` 永不触发。
- 2026-11-27 [lead] repo/src/demo_bringup/launch/chain.launch.py — 删除 probe 参数与 OnProcessStart 处理器，monitor 改 `run_seconds=15.0`（条件 1），文件头明写「关 listener 属方案 B workaround」。为什么：探针逻辑迁到独立 launch，chain 只负责事件链。
- 2026-11-27 [lead] repo/src/demo_bringup/launch/monitor_demo.launch.py — 新增。talker 6 条@500ms 喂 monitor，`exit_after_msgs=5`、`run_seconds=0.0`，OnProcessExit(monitor)→Shutdown()。为什么：验收第 4 条要求单独验证 monitor 写文件。实测 log 40 字节 hello 0..4、退出码 0。
- 2026-11-27 [lead] repo/resource/ — 重拍 zsq_3_chain（退出条件 1 + 退出码 0）、新增 zsq_4_monitor_demo、zsq_5_sigint，删除过时的 zsq_4_chain_probe。为什么：旧图还是 run_seconds=5.0 + probe 口径。
- 2026-11-27 [lead] repo/README.md — 重写：补 monitor_demo、两个退出条件的对照表、方案 B 明确标 workaround、验收第 4 条改口径、截图表 5 张。为什么：组长要求 README 说明选了哪个退出条件与关 listener 方案。
- 2026-11-27 [lead] repo/docs/ + 远端仓库 — 把 struct/code/log 三份文档收进仓库 docs/，在 VM 里 git init→commit（7392eac、ac2f334）并 push 到 git@github.com:BreadButter2778/ros2_launch_events.git；远端 main = ac2f334。为什么：作业要求提交文档，宿主 FOUex/ 根保留源文件，repo/docs/ 是随仓库发布的副本。
