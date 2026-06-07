#include "agv_task/action_dispatcher.h"
#include <algorithm>
#include <cmath>
#include <regex>
#include <sstream>
#include <utility>
#include <vector>

namespace agv::task {

ActionDispatcher::ActionDispatcher(rclcpp::Node* node) : node_(node) {
    pub_mcu_ = node_->create_publisher<agv_msgs::msg::McuCommand>("mcu_command", 10);
    pub_cmdvel_ = node_->create_publisher<geometry_msgs::msg::Twist>("cmd_vel_nav", 10);
    cli_visual_docking_align_ =
        node_->create_client<std_srvs::srv::Trigger>("run_visual_docking_alignment");
    sub_resp_ = node_->create_subscription<agv_msgs::msg::McuResponse>(
        "mcu_response", 10,
        [this](agv_msgs::msg::McuResponse::SharedPtr m) { onMcuResponse(*m); });
}

void ActionDispatcher::cancel() {
    pending_seq_ = 0;
    pending_cb_  = nullptr;
    waiting_confirm_ = false;
    wait_confirm_cb_ = nullptr;
    visual_docking_cb_ = nullptr;
    visual_docking_request_inflight_ = false;
    if (timeout_timer_) timeout_timer_->cancel();
    if (action_timer_)  action_timer_->cancel();
    if (visual_docking_timer_) visual_docking_timer_->cancel();
}

bool ActionDispatcher::confirmWait() {
    if (!waiting_confirm_ || !wait_confirm_cb_) return false;
    waiting_confirm_ = false;
    auto cb = std::move(wait_confirm_cb_);
    if (cb) cb(true, "confirmed");
    return true;
}

void ActionDispatcher::sendMcu(uint8_t cmd, int param_int, DoneCb cb, int timeout_ms) {
    pending_seq_ = next_seq_++;
    pending_cb_  = std::move(cb);

    agv_msgs::msg::McuCommand m;
    m.sequence  = pending_seq_;
    m.command   = cmd;
    m.param_int = param_int;
    pub_mcu_->publish(m);

    if (timeout_timer_) timeout_timer_->cancel();
    timeout_timer_ = node_->create_wall_timer(
        std::chrono::milliseconds(timeout_ms),
        [this]() {
            if (pending_cb_) {
                auto cb = std::move(pending_cb_);
                pending_seq_ = 0;
                cb(false, "MCU response timeout");
            }
            timeout_timer_->cancel();
        });
}

void ActionDispatcher::onMcuResponse(const agv_msgs::msg::McuResponse& r) {
    if (r.sequence == 0 || r.sequence != pending_seq_) return;
    if (timeout_timer_) timeout_timer_->cancel();
    auto cb = std::move(pending_cb_);
    pending_seq_ = 0;
    if (cb) cb(r.success, r.detail);
}

void ActionDispatcher::startVisualDockingAlign(DoneCb cb, int timeout_ms) {
    if (!cli_visual_docking_align_ || !cli_visual_docking_align_->service_is_ready()) {
        if (cb) cb(false, "visual docking alignment service unavailable");
        return;
    }
    visual_docking_cb_ = std::move(cb);
    visual_docking_request_inflight_ = false;
    const int safe_timeout_ms = std::max(timeout_ms, 500);
    visual_docking_deadline_ =
        node_->now() + rclcpp::Duration::from_seconds(safe_timeout_ms / 1000.0);
    if (visual_docking_timer_) visual_docking_timer_->cancel();
    visual_docking_timer_ = node_->create_wall_timer(
        std::chrono::milliseconds(100),
        [this]() { pollVisualDockingAlign(); });
    pollVisualDockingAlign();
}

void ActionDispatcher::pollVisualDockingAlign() {
    if (!visual_docking_cb_ || visual_docking_request_inflight_) return;
    if (node_->now() > visual_docking_deadline_) {
        finishVisualDockingAlign(false, "visual docking alignment timeout");
        return;
    }
    if (!cli_visual_docking_align_ || !cli_visual_docking_align_->service_is_ready()) {
        finishVisualDockingAlign(false, "visual docking alignment service unavailable");
        return;
    }

    visual_docking_request_inflight_ = true;
    cli_visual_docking_align_->async_send_request(
        std::make_shared<std_srvs::srv::Trigger::Request>(),
        [this](rclcpp::Client<std_srvs::srv::Trigger>::SharedFuture f) {
            visual_docking_request_inflight_ = false;
            if (!visual_docking_cb_) return;
            auto r = f.get();
            if (r->success) {
                finishVisualDockingAlign(true, r->message);
            }
        });
}

void ActionDispatcher::finishVisualDockingAlign(bool success, const std::string& detail) {
    if (visual_docking_timer_) visual_docking_timer_->cancel();
    auto cb = std::move(visual_docking_cb_);
    visual_docking_cb_ = nullptr;
    visual_docking_request_inflight_ = false;
    if (cb) cb(success, detail);
}

namespace {
// Parse very simple JSON like {"ms":1500} or {"angle_deg":90,"speed_dps":30}
double extractNumber(const std::string& json, const std::string& key, double def) {
    std::regex re("\"" + key + "\"\\s*:\\s*(-?[0-9]+(\\.[0-9]+)?)");
    std::smatch m;
    if (std::regex_search(json, m, re)) {
        try { return std::stod(m[1].str()); } catch (...) {}
    }
    return def;
}

std::string extractString(const std::string& json, const std::string& key, const std::string& def) {
    std::regex re("\"" + key + "\"\\s*:\\s*\"([^\"]*)\"");
    std::smatch m;
    if (std::regex_search(json, m, re)) return m[1].str();
    return def;
}

int extractDensoSlot(const std::string& json) {
    double slot = extractNumber(json, "slot", -1);
    if (slot < 0) slot = extractNumber(json, "targetCabin", -1);
    if (slot < 0) slot = extractNumber(json, "sourceCabin", 1);
    return static_cast<int>(slot);
}

std::string compactDensoRpcJson(
    const std::string& device,
    const std::string& op,
    int id,
    const std::string& id_key,
    const std::string& direction = "") {
    std::ostringstream out;
    // Denso sequence custom actions emit {"cmd":"rpc","device":"sequence",...}
    out << R"({"cmd":"rpc","device":")" << device << R"(","op":")" << op << "\"";
    if (!id_key.empty()) out << ",\"" << id_key << "\":" << id;
    if (!direction.empty()) out << ",\"direction\":\"" << direction << "\"";
    out << "}\n";
    return out.str();
}
} // namespace

void ActionDispatcher::execute(const agv_msgs::msg::Action& a, DoneCb cb) {
    using A = agv_msgs::msg::Action;
    using C = agv_msgs::msg::McuCommand;

    auto sendRawMcuJson = [this](const std::string& json_line, DoneCb done, int timeout_ms) {
        pending_seq_ = next_seq_++;
        pending_cb_ = std::move(done);

        agv_msgs::msg::McuCommand m;
        m.sequence = pending_seq_;
        m.command = agv_msgs::msg::McuCommand::CMD_RAW;
        m.param_str = json_line;
        m.payload.assign(json_line.begin(), json_line.end());
        pub_mcu_->publish(m);

        if (timeout_timer_) timeout_timer_->cancel();
        timeout_timer_ = node_->create_wall_timer(
            std::chrono::milliseconds(timeout_ms),
            [this]() {
                if (pending_cb_) {
                    auto done = std::move(pending_cb_);
                    pending_seq_ = 0;
                    done(false, "MCU response timeout");
                }
                timeout_timer_->cancel();
            });
    };

    switch (a.type) {
        case A::TYPE_DELAY: {
            int ms = (int)extractNumber(a.params_json, "ms", 1000);
            if (action_timer_) action_timer_->cancel();
            action_timer_ = node_->create_wall_timer(
                std::chrono::milliseconds(ms),
                [cb]() { if (cb) cb(true, "delay done"); });
            break;
        }
        case A::TYPE_OPEN_DOOR:
            sendMcu(C::CMD_OPEN_DOOR,
                    (int)extractNumber(a.params_json, "door_id", 1),
                    std::move(cb), a.timeout_ms);
            break;
        case A::TYPE_CLOSE_DOOR:
            sendMcu(C::CMD_CLOSE_DOOR,
                    (int)extractNumber(a.params_json, "door_id", 1),
                    std::move(cb), a.timeout_ms);
            break;
        case A::TYPE_PUSH_OUT:
            sendMcu(C::CMD_PUSH,
                    (int)extractNumber(a.params_json, "pusher_id", 1),
                    std::move(cb), a.timeout_ms);
            break;
        case A::TYPE_RETRACT:
            sendMcu(C::CMD_RETRACT,
                    (int)extractNumber(a.params_json, "pusher_id", 1),
                    std::move(cb), a.timeout_ms);
            break;
        case A::TYPE_AUX_PUSH:
            sendMcu(C::CMD_AUX_PUSH,
                    (int)extractNumber(a.params_json, "pusher_id", 1),
                    std::move(cb), a.timeout_ms);
            break;
        case A::TYPE_AUX_IN:
            sendMcu(C::CMD_AUX_IN,
                    (int)extractNumber(a.params_json, "pusher_id", 1),
                    std::move(cb), a.timeout_ms);
            break;
        case A::TYPE_ROTATE: {
            // rotate in place: send omega for the right duration (open-loop)
            double angle_deg = extractNumber(a.params_json, "angle_deg", 90.0);
            double speed_dps = extractNumber(a.params_json, "speed_dps", 30.0);
            if (speed_dps <= 0) speed_dps = 30.0;
            int ms = (int)(std::abs(angle_deg) / speed_dps * 1000.0);
            geometry_msgs::msg::Twist t;
            t.angular.z = (angle_deg >= 0 ? 1 : -1) * speed_dps * M_PI / 180.0;
            pub_cmdvel_->publish(t);

            if (action_timer_) action_timer_->cancel();
            action_timer_ = node_->create_wall_timer(
                std::chrono::milliseconds(std::max(ms, 50)),
                [this, cb]() {
                    geometry_msgs::msg::Twist stop;
                    pub_cmdvel_->publish(stop);
                    if (cb) cb(true, "rotate done");
                });
            break;
        }
        case A::TYPE_MOVE_RELATIVE: {
            double distance_m = extractNumber(a.params_json, "distance_m", 0.10);
            double speed_mps = std::abs(extractNumber(a.params_json, "speed_mps", 0.05));
            if (speed_mps < 0.01) speed_mps = 0.05;
            const int ms = (int)(std::abs(distance_m) / speed_mps * 1000.0);
            geometry_msgs::msg::Twist t;
            t.linear.x = distance_m >= 0.0 ? speed_mps : -speed_mps;
            pub_cmdvel_->publish(t);

            if (action_timer_) action_timer_->cancel();
            action_timer_ = node_->create_wall_timer(
                std::chrono::milliseconds(std::max(ms, 50)),
                [this, cb]() {
                    geometry_msgs::msg::Twist stop;
                    pub_cmdvel_->publish(stop);
                    if (cb) cb(true, "move_relative done");
                });
            break;
        }
        case A::TYPE_WAIT_CONFIRM:
            waiting_confirm_ = true;
            wait_confirm_cb_ = std::move(cb);
            break;
        case A::TYPE_WAIT_SIGNAL:
            // Stub: succeed after timeout/2 - real impl would subscribe a topic
            if (action_timer_) action_timer_->cancel();
            action_timer_ = node_->create_wall_timer(
                std::chrono::milliseconds(std::max(500, a.timeout_ms / 2)),
                [cb]() { if (cb) cb(true, "signal received (stub)"); });
            break;
        case A::TYPE_SOUND_CUE:
            if (cb) cb(true, "no-op");
            break;
        case A::TYPE_CUSTOM: {
            std::string custom_action = extractString(a.params_json, "action", "");
            if (custom_action.empty()) custom_action = extractString(a.params_json, "name", "");
            if (custom_action.empty()) custom_action = a.name;

            std::string json_line;
            if (custom_action == "denso.sequence.pickup") {
                json_line = compactDensoRpcJson(
                    "sequence", "pickup", extractDensoSlot(a.params_json), "slot");
            } else if (custom_action == "denso.sequence.unload") {
                json_line = compactDensoRpcJson(
                    "sequence", "unload", extractDensoSlot(a.params_json), "slot");
            } else if (custom_action == "denso.slot.roll") {
                json_line = compactDensoRpcJson(
                    "slot", "roll", extractDensoSlot(a.params_json), "id",
                    extractString(a.params_json, "direction", "in"));
            } else if (custom_action == "denso.slot.stop") {
                json_line = compactDensoRpcJson(
                    "slot", "stop", extractDensoSlot(a.params_json), "id");
            } else if (custom_action == "denso.xyz.home") {
                json_line = compactDensoRpcJson("xyz", "home", 0, "");
            } else if (custom_action == "denso.xyz.move_slot") {
                json_line = compactDensoRpcJson(
                    "xyz", "move_slot", extractDensoSlot(a.params_json), "slot");
            } else if (custom_action == "visual_docking.align") {
                startVisualDockingAlign(std::move(cb), a.timeout_ms);
                break;
            }

            if (!json_line.empty()) {
                sendRawMcuJson(json_line, std::move(cb), a.timeout_ms);
            } else if (cb) {
                cb(true, "no-op");
            }
            break;
        }
        default:
            // Just succeed instantly - extend in P3+
            if (cb) cb(true, "no-op");
            break;
    }
}

} // namespace agv::task
