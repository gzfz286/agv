// Stub of the AMKN8638 lower computer. Publishes /battery_state and
// /safety_state, and serves /mcu_command requests (open door etc.).
#include "rclcpp/rclcpp.hpp"
#include "agv_msgs/msg/battery_state.hpp"
#include "agv_msgs/msg/safety_state.hpp"
#include "agv_msgs/msg/mcu_command.hpp"
#include "agv_msgs/msg/mcu_response.hpp"
#include "std_srvs/srv/trigger.hpp"
#include <vector>
#include <functional>

class StubMcu : public rclcpp::Node {
public:
    StubMcu() : Node("stub_mcu") {
        publish_battery_state_ =
            declare_parameter<bool>("publish_battery_state", true);
        if (publish_battery_state_) {
            pub_bat_ = create_publisher<agv_msgs::msg::BatteryState>("battery_state", 10);
        }
        pub_safe_ = create_publisher<agv_msgs::msg::SafetyState>("safety_state", 10);
        pub_resp_ = create_publisher<agv_msgs::msg::McuResponse>("mcu_response", 10);

        sub_cmd_ = create_subscription<agv_msgs::msg::McuCommand>(
            "mcu_command", 10,
            [this](agv_msgs::msg::McuCommand::SharedPtr m) { handleCmd(*m); });

        srv_estop_ = create_service<std_srvs::srv::Trigger>("emergency_stop",
            [this](const std_srvs::srv::Trigger::Request::SharedPtr,
                   std_srvs::srv::Trigger::Response::SharedPtr resp) {
                estop_ = true;
                resp->success = true;
                resp->message = "stub: e-stop latched";
                RCLCPP_WARN(get_logger(), "EMERGENCY STOP latched");
            });
        srv_estop_clear_ = create_service<std_srvs::srv::Trigger>("clear_emergency_stop",
            [this](const std_srvs::srv::Trigger::Request::SharedPtr,
                   std_srvs::srv::Trigger::Response::SharedPtr resp) {
                estop_ = false;
                resp->success = true;
                resp->message = "stub: e-stop cleared";
            });

        timer_ = create_wall_timer(std::chrono::milliseconds(200),
            std::bind(&StubMcu::tick, this));
        RCLCPP_INFO(get_logger(),
            "stub_mcu: publishing safety%s, accepting /mcu_command",
            publish_battery_state_ ? " + battery" : "");
    }

private:
    void tick() {
        if (publish_battery_state_) {
            agv_msgs::msg::BatteryState b;
            b.stamp = now();
            b.voltage = 24.5f;
            b.current = 1.2f;
            b.soc = soc_;
            b.temperature = 32.0f;
            b.charging = false;
            pub_bat_->publish(b);
            if (soc_ > 20.0f) soc_ -= 0.05f;
        }

        agv_msgs::msg::SafetyState s;
        s.stamp = now();
        s.emergency_stop = estop_;
        pub_safe_->publish(s);
    }

    void handleCmd(const agv_msgs::msg::McuCommand& m) {
        using C = agv_msgs::msg::McuCommand;
        const char* tag = "?";
        int delay_ms = 800;
        switch (m.command) {
            case C::CMD_OPEN_DOOR:  tag = "OpenDoor";  break;
            case C::CMD_CLOSE_DOOR: tag = "CloseDoor"; break;
            case C::CMD_PUSH:       tag = "Push";  delay_ms = 1500; break;
            case C::CMD_RETRACT:    tag = "Retract"; delay_ms = 1500; break;
            case C::CMD_AUX_IN:     tag = "AuxIn"; delay_ms = 800; break;
            case C::CMD_AUX_PUSH:   tag = "AuxPush"; delay_ms = 800; break;
            case C::CMD_QUERY_BAT:  tag = "QueryBat"; delay_ms = 50;  break;
            case C::CMD_RESET:      tag = "Reset"; break;
            default: tag = "Custom"; break;
        }
        RCLCPP_INFO(get_logger(), "MCU cmd: %s (seq=%u)", tag, m.sequence);

        auto seq = m.sequence;
        auto cmd = m.command;
        // Simulate latency
        std::function<void()> cb = [this, seq, cmd]() {
            agv_msgs::msg::McuResponse r;
            r.sequence = seq;
            r.command  = cmd;
            r.success  = true;
            r.detail   = "stub ok";
            pub_resp_->publish(r);
        };
        auto t = create_wall_timer(std::chrono::milliseconds(delay_ms), cb);
        // store + auto-clear (non-recurring)
        // (Simpler: rclcpp::Timer is one-shot if cancelled; for stub we leak — fine)
        oneshots_.push_back(t);
        // Clean old timers
        if (oneshots_.size() > 32) oneshots_.erase(oneshots_.begin());
    }

    rclcpp::Publisher<agv_msgs::msg::BatteryState>::SharedPtr pub_bat_;
    rclcpp::Publisher<agv_msgs::msg::SafetyState>::SharedPtr  pub_safe_;
    rclcpp::Publisher<agv_msgs::msg::McuResponse>::SharedPtr  pub_resp_;
    rclcpp::Subscription<agv_msgs::msg::McuCommand>::SharedPtr sub_cmd_;
    rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr srv_estop_, srv_estop_clear_;
    rclcpp::TimerBase::SharedPtr timer_;
    std::vector<rclcpp::TimerBase::SharedPtr> oneshots_;

    float soc_{85.0f};
    bool  estop_{false};
    bool  publish_battery_state_{true};
};

int main(int argc, char** argv) {
    rclcpp::init(argc, argv);
    rclcpp::spin(std::make_shared<StubMcu>());
    rclcpp::shutdown();
    return 0;
}
