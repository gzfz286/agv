cmake_minimum_required(VERSION 3.16)
project(agv_wheel_zlac8015)

if(NOT CMAKE_CXX_STANDARD)
    set(CMAKE_CXX_STANDARD 17)
endif()
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID STREQUAL "Clang")
    add_compile_options(-Wall -Wextra -Wno-unused-parameter)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(std_srvs REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(agv_msgs REQUIRED)

set(DEPS rclcpp geometry_msgs nav_msgs std_msgs sensor_msgs
         tf2 tf2_ros std_srvs diagnostic_msgs agv_msgs)

# Library: serial port + modbus
add_library(zlac_core STATIC
    src/serial_port.cpp
    src/modbus_rtu.cpp
    src/zlac_driver.cpp
)
target_include_directories(zlac_core PUBLIC include)
ament_target_dependencies(zlac_core ${DEPS})

# Node executable
add_executable(zlac_wheel_node src/zlac_wheel_node.cpp)
target_include_directories(zlac_wheel_node PRIVATE include)
target_link_libraries(zlac_wheel_node zlac_core)
ament_target_dependencies(zlac_wheel_node ${DEPS})

# Optional standalone test tool (probe drive at given /dev/ttyXXX)
add_executable(zlac_probe src/zlac_probe.cpp)
target_include_directories(zlac_probe PRIVATE include)
target_link_libraries(zlac_probe zlac_core)
ament_target_dependencies(zlac_probe ${DEPS})

install(TARGETS zlac_wheel_node zlac_probe
    DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch config DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
    find_package(ament_cmake_gtest REQUIRED)
    ament_add_gtest(test_zlac_odometry test/test_zlac_odometry.cpp)
    target_include_directories(test_zlac_odometry PRIVATE include)
    target_link_libraries(test_zlac_odometry zlac_core)
    ament_target_dependencies(test_zlac_odometry ${DEPS})
endif()

ament_package()
