// monitor：
//   1) 启动时打印醒目日志（含 pid）；
//   2) 订阅 topic，把收到的每条消息追加写入 log_file；
//   3) 收到 SIGINT 时打印优雅关闭日志并正常退出（退出码 0）—— 走 rclcpp::on_shutdown 回调，
//      不覆盖 std::signal，否则 spin() 不返回、进程变僵尸，OnProcessExit 永远不会触发。
//   4) 两个主动退出条件（任一满足即 rclcpp::shutdown()）：
//        (1) 运行满 run_seconds 秒（默认 15.0，<=0 关闭）；
//        (2) 收到满 exit_after_msgs 条消息（默认 0 关闭）。
//      退出后 main 返回 0，launch 的 OnProcessExit(monitor) 才能真实发生。
#include <unistd.h>

#include <chrono>
#include <cstdio>
#include <fstream>
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

class Monitor : public rclcpp::Node
{
public:
  Monitor()
  : Node("monitor")
  {
    topic_ = this->declare_parameter<std::string>("topic", "chatter");
    log_file_ = this->declare_parameter<std::string>("log_file", "monitor_log.txt");
    // 退出条件 (1)：启动后运行满 run_seconds 秒自动退出（<=0 表示关闭该条件）
    run_seconds_ = this->declare_parameter<double>("run_seconds", 15.0);
    // 退出条件 (2)：收到满 exit_after_msgs 条消息后退出（0 表示关闭该条件）
    exit_after_msgs_ = this->declare_parameter<int>("exit_after_msgs", 0);

    log_.open(log_file_, std::ios::app);
    if (!log_.is_open()) {
      RCLCPP_ERROR(
        this->get_logger(), "[monitor] 无法打开日志文件: %s", log_file_.c_str());
    }

    RCLCPP_WARN(
      this->get_logger(),
      "================ [monitor] STARTED, pid=%d ================",
      static_cast<int>(::getpid()));
    RCLCPP_INFO(
      this->get_logger(),
      "[monitor] topic=%s log_file=%s run_seconds=%.1f exit_after_msgs=%d",
      topic_.c_str(), log_file_.c_str(), run_seconds_, exit_after_msgs_);

    sub_ = this->create_subscription<std_msgs::msg::String>(
      topic_, 10,
      [this](std_msgs::msg::String::ConstSharedPtr msg) { this->on_msg(*msg); });

    rclcpp::on_shutdown(
      [this]() {
        std::printf(
          "[monitor] ============ shutting down gracefully (pid=%d) ============\n",
          static_cast<int>(::getpid()));
        std::fflush(stdout);
        if (log_.is_open()) {
          log_.flush();
          log_.close();
        }
      });

    if (run_seconds_ > 0.0) {
      exit_timer_ = this->create_wall_timer(
        std::chrono::duration<double>(run_seconds_),
        [this]() {
          RCLCPP_WARN(
            this->get_logger(),
            "[monitor] 退出条件(1)满足：已运行满 %.1f 秒，主动调用 rclcpp::shutdown()",
            run_seconds_);
          exit_timer_->cancel();
          this->request_shutdown();
        });
    }
  }

private:
  // 两个退出条件共用：只关一次，其余路径忽略
  void request_shutdown()
  {
    if (shutting_down_) {
      return;
    }
    shutting_down_ = true;
    rclcpp::shutdown();
  }

  void on_msg(const std_msgs::msg::String & msg)
  {
    RCLCPP_INFO(this->get_logger(), "[monitor] 收到: '%s'", msg.data.c_str());
    if (log_.is_open()) {
      log_ << msg.data << '\n';
      log_.flush();
    }

    ++msg_count_;
    if (exit_after_msgs_ > 0 && msg_count_ >= exit_after_msgs_) {
      RCLCPP_WARN(
        this->get_logger(),
        "[monitor] 退出条件(2)满足：已收到 %d 条消息，主动调用 rclcpp::shutdown()",
        msg_count_);
      this->request_shutdown();
    }
  }

  std::string topic_;
  std::string log_file_;
  double run_seconds_{15.0};
  int exit_after_msgs_{0};
  int msg_count_{0};
  bool shutting_down_{false};
  std::ofstream log_;
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr sub_;
  rclcpp::TimerBase::SharedPtr exit_timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  {
    auto node = std::make_shared<Monitor>();
    rclcpp::spin(node);
  }
  if (rclcpp::ok()) {
    rclcpp::shutdown();
  }
  return 0;
}
