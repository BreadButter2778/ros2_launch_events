// talker：按 period_ms 周期向 topic 发布 "hello <计数>"，发满 count 条后主动退出（退出码 0）。
#include <chrono>
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

using namespace std::chrono_literals;

class Talker : public rclcpp::Node
{
public:
  Talker()
  : Node("talker")
  {
    topic_ = this->declare_parameter<std::string>("topic", "chatter");
    max_count_ = this->declare_parameter<int>("count", 10);
    period_ms_ = this->declare_parameter<int>("period_ms", 1000);

    pub_ = this->create_publisher<std_msgs::msg::String>(topic_, 10);
    timer_ = this->create_wall_timer(
      std::chrono::milliseconds(period_ms_),
      [this]() { this->on_timer(); });

    RCLCPP_INFO(
      this->get_logger(), "[talker] started: topic=%s count=%d period=%dms",
      topic_.c_str(), max_count_, period_ms_);
  }

private:
  void on_timer()
  {
    std_msgs::msg::String msg;
    msg.data = "hello " + std::to_string(count_);
    pub_->publish(msg);
    RCLCPP_INFO(this->get_logger(), "[talker] publishing: '%s'", msg.data.c_str());

    ++count_;
    if (count_ >= max_count_) {
      RCLCPP_INFO(
        this->get_logger(), "[talker] 已发满 %d 条，主动退出", max_count_);
      timer_->cancel();
      rclcpp::shutdown();
    }
  }

  std::string topic_;
  int max_count_{10};
  int period_ms_{1000};
  int count_{0};
  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr pub_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  {
    auto node = std::make_shared<Talker>();
    rclcpp::spin(node);
  }
  if (rclcpp::ok()) {
    rclcpp::shutdown();
  }
  return 0;
}
