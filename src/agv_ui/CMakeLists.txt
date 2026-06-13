cmake_minimum_required(VERSION 3.16)
project(agv_ui)

if(NOT CMAKE_CXX_STANDARD)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
endif()

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID STREQUAL "Clang")
    add_compile_options(-Wall -Wextra -Wno-unused-parameter)
endif()

set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)
set(CMAKE_AUTOUIC ON)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(std_srvs REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(tf2_geometry_msgs REQUIRED)
find_package(agv_msgs REQUIRED)
find_package(yaml-cpp REQUIRED)

if(BUILD_TESTING)
    find_package(ament_cmake_gtest REQUIRED)
endif()

find_package(Qt6 6.2 REQUIRED COMPONENTS
    Core Gui Widgets OpenGL OpenGLWidgets Network
)
if(COMMAND qt_standard_project_setup)
    qt_standard_project_setup()
endif()

set(SRC
    src/main.cpp
    src/MainWindow.cpp
    src/RosBridge.cpp
    src/AppState.cpp
    src/NavigationData.cpp
    src/MapLibrary.cpp
    src/TaskHistory.cpp
    src/widgets/StatusCard.cpp
    src/widgets/ActionCard.cpp
    src/widgets/SideNav.cpp
    src/widgets/TopBar.cpp
    src/widgets/EStopBar.cpp
    src/widgets/ScanCanvas.cpp
    src/widgets/MapCanvas.cpp
    src/widgets/LogPanel.cpp
    src/widgets/ConfirmDialog.cpp
    src/widgets/TouchButton.cpp
    src/widgets/HoldButton.cpp
    src/widgets/PasswordDialog.cpp
    src/pages/HomePage.cpp
    src/pages/DeliveryPage.cpp
    src/pages/CruisePage.cpp
    src/pages/StartCheckPage.cpp
    src/pages/RunPage.cpp
    src/pages/HistoryPage.cpp
    src/pages/HardwareConfigPage.cpp
    src/pages/MapEditorPage.cpp
    src/pages/NewMapPage.cpp
    src/pages/TaskEditorPage.cpp
    src/pages/TasksPage.cpp
    src/pages/MapsPage.cpp
    src/pages/ManualPage.cpp
    src/pages/DebugPage.cpp
    src/pages/ApiDebugPage.cpp
    src/pages/SettingsPage.cpp
    src/resources.qrc
)

set(HEADERS
    include/agv_ui/MainWindow.h
    include/agv_ui/RosBridge.h
    include/agv_ui/AppState.h
    include/agv_ui/NavigationData.h
    include/agv_ui/MapLibrary.h
    include/agv_ui/TaskHistory.h
    include/agv_ui/Theme.h
    include/agv_ui/widgets/StatusCard.h
    include/agv_ui/widgets/ActionCard.h
    include/agv_ui/widgets/SideNav.h
    include/agv_ui/widgets/TopBar.h
    include/agv_ui/widgets/EStopBar.h
    include/agv_ui/widgets/ScanCanvas.h
    include/agv_ui/widgets/MapCanvas.h
    include/agv_ui/widgets/LogPanel.h
    include/agv_ui/widgets/ConfirmDialog.h
    include/agv_ui/widgets/TouchButton.h
    include/agv_ui/widgets/HoldButton.h
    include/agv_ui/widgets/PasswordDialog.h
    include/agv_ui/pages/HomePage.h
    include/agv_ui/pages/DeliveryPage.h
    include/agv_ui/pages/CruisePage.h
    include/agv_ui/pages/StartCheckPage.h
    include/agv_ui/pages/RunPage.h
    include/agv_ui/pages/HistoryPage.h
    include/agv_ui/pages/HardwareConfigPage.h
    include/agv_ui/pages/MapEditorPage.h
    include/agv_ui/pages/NewMapPage.h
    include/agv_ui/pages/TaskEditorPage.h
    include/agv_ui/pages/TasksPage.h
    include/agv_ui/pages/MapsPage.h
    include/agv_ui/pages/ManualPage.h
    include/agv_ui/pages/DebugPage.h
    include/agv_ui/pages/ApiDebugPage.h
    include/agv_ui/pages/SettingsPage.h
)

add_executable(agv_ui_node ${SRC} ${HEADERS})

target_include_directories(agv_ui_node PRIVATE
    include
    src
)

ament_target_dependencies(agv_ui_node
    rclcpp
    sensor_msgs
    geometry_msgs
    nav_msgs
    std_msgs
    std_srvs
    tf2
    tf2_ros
    tf2_geometry_msgs
    agv_msgs
)

target_link_libraries(agv_ui_node
    Qt6::Core
    Qt6::Gui
    Qt6::Widgets
    Qt6::OpenGL
    Qt6::OpenGLWidgets
    Qt6::Network
    yaml-cpp
)

if(BUILD_TESTING)
    ament_add_gtest(test_navigation_data
        test/test_navigation_data.cpp
        src/NavigationData.cpp
    )
    target_include_directories(test_navigation_data PRIVATE include)
    ament_target_dependencies(test_navigation_data
        agv_msgs
        geometry_msgs
    )
    target_link_libraries(test_navigation_data Qt6::Core yaml-cpp)

    ament_add_gtest(test_map_library
        test/test_map_library.cpp
        src/MapLibrary.cpp
        src/NavigationData.cpp
    )
    target_include_directories(test_map_library PRIVATE include)
    ament_target_dependencies(test_map_library
        agv_msgs
        geometry_msgs
    )
    target_link_libraries(test_map_library Qt6::Core Qt6::Gui yaml-cpp)

    ament_add_gtest(test_task_history
        test/test_task_history.cpp
        src/TaskHistory.cpp
    )
    target_include_directories(test_task_history PRIVATE include)
    target_link_libraries(test_task_history Qt6::Core)

    ament_add_gtest(test_scan_overlay_projection
        test/test_scan_overlay_projection.cpp
    )
    target_include_directories(test_scan_overlay_projection PRIVATE include)
    ament_target_dependencies(test_scan_overlay_projection
        sensor_msgs
        geometry_msgs
    )
endif()

install(TARGETS agv_ui_node
    DESTINATION lib/${PROJECT_NAME}
)
if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/launch")
    install(DIRECTORY launch
        DESTINATION share/${PROJECT_NAME}
    )
endif()
if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/config")
    install(DIRECTORY config
        DESTINATION share/${PROJECT_NAME}
    )
endif()

ament_package()
