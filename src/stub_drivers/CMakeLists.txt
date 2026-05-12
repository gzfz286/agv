cmake_minimum_required(VERSION 3.16)
project(stub_drivers)

if(NOT CMAKE_CXX_STANDARD)
    set(CMAKE_CXX_STANDARD 17)
endif()
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID STREQUAL "Clang")
    add_compile_options(-Wall -Wextra -Wno-unused-parameter)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(std_srvs REQUIRED)
find_package(agv_msgs REQUIRED)

set(DEPS rclcpp sensor_msgs geometry_msgs nav_msgs tf2 tf2_ros std_srvs agv_msgs)

add_executable(stub_lidar src/stub_lidar.cpp)
ament_target_dependencies(stub_lidar ${DEPS})

add_executable(stub_imu src/stub_imu.cpp)
ament_target_dependencies(stub_imu ${DEPS})

add_executable(stub_wheel src/stub_wheel.cpp)
ament_target_dependencies(stub_wheel ${DEPS})

add_executable(stub_mcu src/stub_mcu.cpp)
ament_target_dependencies(stub_mcu ${DEPS})

install(TARGETS stub_lidar stub_imu stub_wheel stub_mcu
    DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch config DESTINATION share/${PROJECT_NAME})

ament_package()
