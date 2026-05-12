#pragma once

#include <vector>
#include <string>
#include "agv_msgs/msg/task.hpp"

namespace agv::task {

class TaskLoader {
public:
    // Load all tasks from a YAML file. Returns empty vector on failure.
    static std::vector<agv_msgs::msg::Task> loadFromYaml(const std::string& path);
};

} // namespace agv::task
