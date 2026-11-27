// listener：订阅 topic，收到消息打印。自身不主动退出，由 launch 事件关闭。
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

class Listener : public rclcpp::Node
{
public:
  Listener()
  : Node("listener")
  {
    topic_ = this->declare_parameter<std::string>("topic", "chatter");

    sub_ = this->create_subscription<std_msgs::msg::String>(
      topic_, 10,
      [this](std_msgs::msg::String::ConstSharedPtr msg) {
        RCLCPP_INFO(this->get_logger(), "[listener] I heard: '%s'", msg->data.c_str());
      });

    RCLCPP_INFO(this->get_logger(), "[listener] started: topic=%s", topic_.c_str());
  }

private:
  std::string topic_;
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr sub_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  {
    auto node = std::make_shared<Listener>();
    rclcpp::spin(node);
  }
  if (rclcpp::ok()) {
    rclcpp::shutdown();
  }
  return 0;
}
