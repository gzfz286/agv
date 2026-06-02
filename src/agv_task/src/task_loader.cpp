#include "agv_task/task_loader.h"

#include <yaml-cpp/yaml.h>
#include <iostream>

namespace agv::task {

namespace {
uint8_t actionTypeFromString(const std::string& s) {
    using A = agv_msgs::msg::Action;
    if (s == "delay")       return A::TYPE_DELAY;
    if (s == "open_door")   return A::TYPE_OPEN_DOOR;
    if (s == "close_door")  return A::TYPE_CLOSE_DOOR;
    if (s == "push_out" || s == "push") return A::TYPE_PUSH_OUT;
    if (s == "retract")     return A::TYPE_RETRACT;
    if (s == "aux_push")   return A::TYPE_AUX_PUSH;
    if (s == "aux_in")     return A::TYPE_AUX_IN;
    if (s == "rotate")      return A::TYPE_ROTATE;
    if (s == "wait_signal") return A::TYPE_WAIT_SIGNAL;
    if (s == "sound_cue")   return A::TYPE_SOUND_CUE;
    if (s == "move_relative") return A::TYPE_MOVE_RELATIVE;
    if (s == "wait_confirm") return A::TYPE_WAIT_CONFIRM;
    return A::TYPE_CUSTOM;
}

std::string yamlNodeToJson(const YAML::Node& n) {
    // Minimal serializer (enough for flat key-value action params)
    if (!n || n.IsNull()) return "{}";
    if (n.IsScalar())     return "\"" + n.as<std::string>() + "\"";
    if (n.IsMap()) {
        std::string out = "{";
        bool first = true;
        for (auto it = n.begin(); it != n.end(); ++it) {
            if (!first) out += ",";
            first = false;
            out += "\"" + it->first.as<std::string>() + "\":";
            const YAML::Node v = it->second;
            if (v.IsScalar()) {
                try { out += std::to_string(v.as<double>()); }
                catch (...) { out += "\"" + v.as<std::string>() + "\""; }
            } else {
                out += yamlNodeToJson(v);
            }
        }
        out += "}";
        return out;
    }
    return "{}";
}
} // namespace

std::vector<agv_msgs::msg::Task> TaskLoader::loadFromYaml(const std::string& path) {
    std::vector<agv_msgs::msg::Task> result;
    YAML::Node root;
    try { root = YAML::LoadFile(path); }
    catch (const std::exception& e) {
        std::cerr << "TaskLoader: failed to load " << path << ": " << e.what() << "\n";
        return result;
    }

    auto tasks = root["tasks"];
    if (!tasks || !tasks.IsSequence()) return result;

    for (const auto& tn : tasks) {
        agv_msgs::msg::Task t;
        t.id   = tn["id"]   ? tn["id"].as<std::string>() : "";
        t.name = tn["name"] ? tn["name"].as<std::string>() : t.id;

        std::string mode = tn["mode"] ? tn["mode"].as<std::string>() : "delivery";
        t.mode = (mode == "cruise") ? agv_msgs::msg::Task::MODE_CRUISE
                                    : agv_msgs::msg::Task::MODE_DELIVERY;
        t.cruise_loops = tn["cruise_loops"] ? tn["cruise_loops"].as<int>() : 1;
        t.max_retries  = tn["max_retries"]  ? tn["max_retries"].as<int>() : 2;
        std::string fp = tn["on_fail"] ? tn["on_fail"].as<std::string>() : "retry";
        t.on_fail = (fp == "skip") ? agv_msgs::msg::Task::FAIL_SKIP
                  : (fp == "abort") ? agv_msgs::msg::Task::FAIL_ABORT
                  : agv_msgs::msg::Task::FAIL_RETRY;
        t.map_id = tn["map"] ? tn["map"].as<std::string>() : "";

        for (const auto& wn : tn["waypoints"]) {
            agv_msgs::msg::Waypoint wp;
            wp.name = wn["name"] ? wn["name"].as<std::string>() : "";
            const std::string semantic_node_id =
                wn["semantic_node_id"] ? wn["semantic_node_id"].as<std::string>()
                : wn["route_node_id"] ? wn["route_node_id"].as<std::string>()
                : "";
            if (!semantic_node_id.empty()) wp.name = semantic_node_id;
            if (wn["x"]) wp.pose.x = wn["x"].as<double>();
            if (wn["y"]) wp.pose.y = wn["y"].as<double>();
            if (wn["theta"]) wp.pose.theta = wn["theta"].as<double>();
            if (wn["pos_tol"]) wp.position_tolerance_m = wn["pos_tol"].as<double>();
            if (wn["yaw_tol"]) wp.heading_tolerance_rad = wn["yaw_tol"].as<double>();
            for (const auto& an : wn["actions"]) {
                agv_msgs::msg::Action a;
                a.type = actionTypeFromString(
                    an["type"] ? an["type"].as<std::string>() : "delay");
                a.name = an["name"] ? an["name"].as<std::string>() : "";
                a.timeout_ms = an["timeout_ms"] ? an["timeout_ms"].as<int>() : 30000;
                a.critical   = an["critical"]   ? an["critical"].as<bool>() : false;
                a.params_json = yamlNodeToJson(an["params"]);
                wp.actions_on_arrival.push_back(a);
            }
            t.waypoints.push_back(wp);
        }
        result.push_back(t);
    }
    return result;
}

} // namespace agv::task
