cmake_minimum_required(VERSION 3.16)
project(agv_task)

if(NOT CMAKE_CXX_STANDARD)
    set(CMAKE_CXX_STANDARD 17)
endif()
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID STREQUAL "Clang")
    add_compile_options(-Wall -Wextra -Wno-unused-parameter)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_action REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(nav2_msgs REQUIRED)
find_package(std_srvs REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(agv_msgs REQUIRED)
find_package(yaml-cpp REQUIRED)
find_package(ament_index_cpp REQUIRED)

add_executable(task_manager
    src/task_manager.cpp
    src/task_loader.cpp
    src/action_dispatcher.cpp
)
ament_target_dependencies(task_manager
    rclcpp rclcpp_action geometry_msgs nav_msgs nav2_msgs std_srvs
    tf2 tf2_ros agv_msgs ament_index_cpp)
target_include_directories(task_manager PRIVATE include)
target_link_libraries(task_manager yaml-cpp)

install(TARGETS task_manager DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch config DESTINATION share/${PROJECT_NAME})

ament_package()
