#pragma once

#include <functional>
#include <string>
#include "rclcpp/rclcpp.hpp"
#include "geometry_msgs/msg/twist.hpp"
#include "agv_msgs/msg/action.hpp"
#include "agv_msgs/msg/mcu_command.hpp"
#include "agv_msgs/msg/mcu_response.hpp"
#include "std_srvs/srv/trigger.hpp"

namespace agv::task {

// Dispatches a single Action and reports completion via callback.
// Owns no state beyond the in-flight tracker for MCU sequence numbers.
class ActionDispatcher {
public:
    using DoneCb = std::function<void(bool success, const std::string& detail)>;

    ActionDispatcher(rclcpp::Node* node);

    // Begin executing the action. cb is called exactly once when finished
    // (success or timeout). Subsequent calls before completion are ignored.
    void execute(const agv_msgs::msg::Action& a, DoneCb cb);

    // Cancel any in-flight action (timer cancelled, callback NOT invoked).
    void cancel();

    bool waitingForConfirm() const { return waiting_confirm_; }
    bool confirmWait();

private:
    void sendMcu(uint8_t cmd, int param_int, DoneCb cb, int timeout_ms);
    void onMcuResponse(const agv_msgs::msg::McuResponse& r);
    void startVisualDockingAlign(DoneCb cb, int timeout_ms);
    void pollVisualDockingAlign();
    void finishVisualDockingAlign(bool success, const std::string& detail);

    rclcpp::Node* node_;
    rclcpp::Publisher<agv_msgs::msg::McuCommand>::SharedPtr pub_mcu_;
    rclcpp::Subscription<agv_msgs::msg::McuResponse>::SharedPtr sub_resp_;
    rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr pub_cmdvel_;
    rclcpp::Client<std_srvs::srv::Trigger>::SharedPtr cli_visual_docking_align_;

    uint32_t next_seq_{1};
    uint32_t pending_seq_{0};
    DoneCb   pending_cb_;
    bool     waiting_confirm_{false};
    DoneCb   wait_confirm_cb_;
    DoneCb   visual_docking_cb_;
    rclcpp::Time visual_docking_deadline_;
    bool     visual_docking_request_inflight_{false};
    rclcpp::TimerBase::SharedPtr timeout_timer_;
    rclcpp::TimerBase::SharedPtr action_timer_;  // for delay / rotate / relative move
    rclcpp::TimerBase::SharedPtr visual_docking_timer_;
};

} // namespace agv::task
