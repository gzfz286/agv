import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_home_page_routes_modes_without_starting_tasks_directly():
    header = read("src/agv_ui/include/agv_ui/pages/HomePage.h")
    source = read("src/agv_ui/src/pages/HomePage.cpp")
    resources = read("src/agv_ui/src/resources.qrc")

    for signal in (
        "deliveryRequested",
        "cruiseRequested",
        "manualRequested",
        "historyRequested",
        "settingsRequested",
    ):
        assert signal in header

    assert "startTask(" not in source
    assert "startTaskById(" not in source
    assert "emit deliveryRequested()" in source
    assert "emit cruiseRequested()" in source
    assert "emit manualRequested()" in source
    assert "makeModeButton" in source
    assert "setIconText" in source
    assert "巡航" in source
    assert "配送" in source
    assert "setColumnStretch(1, 1)" in source
    assert "grid->addWidget(btnManual, 0, 2, Qt::AlignRight)" in source
    assert "grid->addWidget(btnHistory, 1, 2, Qt::AlignRight)" in source
    assert "grid->addWidget(btnSettings, 2, 2, Qt::AlignRight)" in source
    assert "QPixmap" in source
    assert ":/assets/agv-t300-logistics.png" in source
    assert "setPixmap" in source
    assert "AGV\\nT300" not in source
    assert "assets/agv-t300-logistics.png" in resources


def test_main_window_has_kiosk_stack_manual_entry_and_password_settings_gate():
    header = read("src/agv_ui/include/agv_ui/MainWindow.h")
    source = read("src/agv_ui/src/MainWindow.cpp")
    main_source = read("src/agv_ui/src/main.cpp")
    settings_header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    settings_source = read("src/agv_ui/src/pages/SettingsPage.cpp")
    manual_header = read("src/agv_ui/include/agv_ui/pages/ManualPage.h")
    manual_source = read("src/agv_ui/src/pages/ManualPage.cpp")

    for page in (
        "DeliveryPage",
        "CruisePage",
        "StartCheckPage",
        "RunPage",
        "HistoryPage",
    ):
        assert page in header
        assert f'pages/{page}.h' in source

    assert "ManualPage" in source
    assert "PasswordDialog::verify" in source
    assert '"88888888"' in read("src/agv_ui/src/widgets/PasswordDialog.cpp")
    assert "requestLoadMap" in source
    assert "newestMap" in source
    assert "backRequested" in settings_header
    assert "emit backRequested()" in settings_source
    assert "SettingsPage::backRequested, this, &MainWindow::showHome" in source
    assert "backRequested" in manual_header
    assert "emit backRequested()" in manual_source
    assert "ManualPage::backRequested, this, &MainWindow::showHome" in source
    assert 'optWindowed({"w","windowed"}' in main_source
    assert "showDefaultFullscreen(w)" in main_source
    assert "Qt::FramelessWindowHint" in main_source
    assert "w.showFullScreen()" in main_source
    assert "QTabBar::tab" in settings_source
    assert "font-size:17px" in settings_source
    assert "font-weight:600" in settings_source
    assert "min-height:48px" in settings_source


def test_main_window_latest_map_load_updates_active_navigation_markers():
    source = read("src/agv_ui/src/MainWindow.cpp")

    load_latest_body = re.search(
        r"bool MainWindow::loadLatestNavigationMap\(\) \{(.*?)\n\}",
        source,
        re.S,
    ).group(1)

    assert "writeActiveStaticMapMarker(mapsDir(), current_map_.yaml_path)" in load_latest_body
    assert "ensureSemanticMapForLatestMap(current_map_, current_data_)" in load_latest_body
    assert "writeActiveSemanticMapMarker(mapsDir(), semantic_path)" in load_latest_body
    assert "saveSemanticMapData" in source
    assert "for (const auto& point : data.nav_points)" in source
    assert '".active_static_map"' in source
    assert '".active_semantic_map"' in source


def test_start_check_relocalization_is_operator_confirmed_not_automatic():
    header = read("src/agv_ui/include/agv_ui/RosBridge.h")
    bridge = read("src/agv_ui/src/RosBridge.cpp")
    start_header = read("src/agv_ui/include/agv_ui/pages/StartCheckPage.h")
    start_source = read("src/agv_ui/src/pages/StartCheckPage.cpp")
    source = read("src/agv_ui/src/MainWindow.cpp")

    assert "void requestLoadMap(const QString& path, bool force_reload = false);" in header
    assert "req->force_reload = force_reload;" in bridge
    assert "void MainWindow::reloadLocalizationForStartCheck()" in source
    assert "bridge_->requestLoadMap(map_path, true);" in source
    assert "void relocalizeAtStartRequested();" in start_header
    assert "emit relocalizeAtStartRequested();" in start_source
    assert (
        "connect(pStartCheck_, &StartCheckPage::relocalizeAtStartRequested, "
        "this, &MainWindow::reloadLocalizationForStartCheck);"
    ) in source

    delivery_body = re.search(
        r"void MainWindow::prepareDelivery\(.*?\) \{(.*?)\n\}",
        source,
        re.S,
    ).group(1)
    cruise_body = re.search(
        r"void MainWindow::prepareCruise\(.*?\) \{(.*?)\n\}",
        source,
        re.S,
    ).group(1)
    assert "reloadLocalizationForStartCheck();" not in delivery_body
    assert "reloadLocalizationForStartCheck();" not in cruise_body


def test_main_window_clears_active_markers_in_maps_dir_when_latest_map_is_incomplete():
    source = read("src/agv_ui/src/MainWindow.cpp")

    static_marker_body = re.search(
        r"bool writeActiveStaticMapMarker\(const QString& maps_dir, const QString& yaml_path\) \{(.*?)\n\}",
        source,
        re.S,
    ).group(1)
    semantic_marker_body = re.search(
        r"bool writeActiveSemanticMapMarker\(const QString& maps_dir, const QString& semantic_path\) \{(.*?)\n\}",
        source,
        re.S,
    ).group(1)

    assert "activeStaticMapMarkerPath(maps_dir)" in static_marker_body
    assert "activeSemanticMapMarkerPath(maps_dir)" in semantic_marker_body
    assert "if (yaml_path.isEmpty()) return false" not in static_marker_body
    assert "if (semantic_path.isEmpty()) return false" not in semantic_marker_body


def test_ros_bridge_does_not_reload_maps_while_navigation_is_active():
    source = read("src/agv_ui/src/RosBridge.cpp")

    body = re.search(
        r"void RosBridge::requestLoadMap\(const QString& path, bool force_reload\) \{(.*?)\n\}",
        source,
        re.S,
    ).group(1)

    assert "AppState::instance().lightRunMode()" in body
    assert "agv_msgs::msg::TaskStatus::STATE_RUNNING" in body
    assert "agv_msgs::msg::TaskStatus::STATE_PAUSED" in body
    assert body.index("AppState::instance().lightRunMode()") < body.index(
        "cli_load_map_"
    )


def test_run_page_start_lets_task_manager_own_navigation_startup():
    source = read("src/agv_ui/src/MainWindow.cpp")

    body = re.search(
        r"void MainWindow::startCheckedTask\(.*?\) \{(.*?)\n\}",
        source,
        re.S,
    ).group(1)

    assert "bridge_->startTask(task)" in body
    assert "bridge_->requestStartNavigation()" not in body


def test_settings_system_tab_uses_compact_two_column_layout_for_ten_inch_screen():
    source = read("src/agv_ui/src/pages/SettingsPage.cpp")

    assert "#include <QGridLayout>" in source
    assert "#include <QScrollArea>" in source
    assert 'scroll->setObjectName("systemSettingsScroll")' in source
    assert "scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff)" in source
    assert "auto* grid = new QGridLayout(content)" in source
    assert "auto* leftColumn = new QVBoxLayout" in source
    assert "auto* rightColumn = new QVBoxLayout" in source
    assert "grid->addLayout(leftColumn, 0, 0)" in source
    assert "grid->addLayout(rightColumn, 0, 1)" in source
    assert "grid->setColumnStretch(0, 1)" in source
    assert "grid->setColumnStretch(1, 1)" in source
    assert "leftColumn->addWidget(infoCard)" in source
    assert "leftColumn->addWidget(speedCard)" in source
    assert "leftColumn->addWidget(sysCard)" in source
    assert "rightColumn->addWidget(buildDockAlignmentModeCard())" in source
    assert "rightColumn->addWidget(buildPhoneRemoteCard())" in source
    assert "rightColumn->addWidget(buildTofCollisionCard())" in source
    assert "rightColumn->addWidget(buildDiagnosticsModeCard())" in source
    assert "phone_remote_toggle_btn_->setMinimumWidth(168)" in source
    assert "tof_collision_toggle_btn_->setMinimumWidth(168)" in source
    assert "diagnostics_toggle_btn_->setMinimumWidth(168)" in source


def test_settings_header_has_always_visible_exit_button():
    source = read("src/agv_ui/src/pages/SettingsPage.cpp")

    assert 'btnExitApp->setObjectName("settingsExitButton")' in source
    assert "header->addWidget(btnExitApp)" in source
    assert "connect(btnExitApp, &TouchButton::clicked" in source
    assert "qApp->quit();" in source


def test_settings_has_api_debug_tab():
    cmake = read("src/agv_ui/CMakeLists.txt")
    header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    source = read("src/agv_ui/src/pages/SettingsPage.cpp")

    assert "ApiDebugPage" in header
    assert "api_debug_page_" in header
    assert '#include "agv_ui/pages/ApiDebugPage.h"' in source
    assert "api_debug_page_ = new ApiDebugPage" in source
    assert 'tabs->addTab(api_debug_page_, QString::fromUtf8("API调试"))' in source
    assert "src/pages/ApiDebugPage.cpp" in cmake
    assert "include/agv_ui/pages/ApiDebugPage.h" in cmake


def test_manual_cargo_controls_use_two_column_touch_layout():
    source = read("src/agv_ui/src/pages/ManualPage.cpp")

    assert "buildDensoPanel" in source
    assert "buildDensoSlotPanel" in source
    assert "QScrollArea" in source
    assert "for (int slot = 1; slot <= 6; ++slot)" in source
    assert "grid->addWidget(buildDensoSlotPanel(slot), row, col)" in source
    assert "上门打开" in source
    assert "下门关闭" in source
    assert "XYZ回原点" in source
    assert "XYZ到仓" in source
    assert "入仓" in source
    assert "出仓" in source
    assert 'sendDensoDoorCommand(1, "open")' in source
    assert 'sendDensoDoorCommand(1, "close")' in source
    assert 'sendDensoDoorCommand(1, "stop")' in source
    assert 'sendDensoRpcAfterHardwareEnabled("door", op, motor_id)' in source
    assert 'sendDensoRpcAfterHardwareEnabled("xyz", "move_slot"' in source
    assert 'sendDensoRpc("slot", "roll"' in source


def test_manual_high_speed_linear_is_raised_by_fifty_percent_only():
    source = read("src/agv_ui/src/pages/ManualPage.cpp")
    body = re.search(
        r"QWidget\* ManualPage::buildSpeedSelector\(\) \{(.*?)\n\}",
        source,
        re.S,
    ).group(1)

    assert "0.10, 0.30" in body
    assert "0.20, 0.60" in body
    assert "0.72, 1.00" in body
    assert "0.52, 1.00" not in body
    assert "0.40, 1.00" not in body
    assert "case 2: v_step_ = 0.72; w_step_ = 1.00; break;" in source


def test_top_bar_hides_ros_connection_text():
    header = read("src/agv_ui/include/agv_ui/widgets/TopBar.h")
    source = read("src/agv_ui/src/widgets/TopBar.cpp")

    assert "lbl_ros_" not in header
    assert "ROS 已连接" not in source
    assert "ROS 未连接" not in source
    assert "rosLinkChanged" not in source


def test_main_window_routes_ros_notifications_to_visible_top_bar_notice():
    source = read("src/agv_ui/src/MainWindow.cpp")

    assert "RosBridge::notification" in source
    assert "TopBar::showNotification" in source


def test_top_bar_exposes_temporary_notification_notice():
    header = read("src/agv_ui/include/agv_ui/widgets/TopBar.h")
    source = read("src/agv_ui/src/widgets/TopBar.cpp")

    assert "void showNotification(const QString& level, const QString& message);" in header
    assert "lbl_notice_" in header
    assert "notice_timer_" in header
    assert "void clearNotification();" in header
    assert "notice_timer_->setSingleShot(true)" in source
    assert "lbl_notice_->setText(message)" in source
    assert "notice_timer_->start(4500)" in source


def test_run_page_is_lightweight_and_does_not_render_map_or_scan():
    source = read("src/agv_ui/src/pages/RunPage.cpp")

    assert "MapCanvas" not in source
    assert "ScanCanvas" not in source
    assert "lastMap()" not in source
    assert "lastScan()" not in source
    assert "cancelTask" in source
    assert "requestEStop" in source
    assert "taskStatus()" in source


def test_run_page_ignores_stale_terminal_status_from_previous_task():
    header = read("src/agv_ui/include/agv_ui/pages/RunPage.h")
    source = read("src/agv_ui/src/pages/RunPage.cpp")

    assert "void maybeRecordFinished(const agv_msgs::msg::TaskStatus& status" in header
    assert "bool statusMatchesActiveTask" in source
    assert "status.task_id == task.id" in source
    assert "if (!statusMatchesActiveTask(ts, task_))" in source
    assert "if (!statusMatchesActiveTask(status, task_)) return;" in source


def test_run_page_stays_after_terminal_state_until_user_exits():
    header = read("src/agv_ui/include/agv_ui/pages/RunPage.h")
    source = read("src/agv_ui/src/pages/RunPage.cpp")
    terminal_body = re.search(
        r"void RunPage::maybeRecordFinished\(.*?\n\}",
        source,
        re.S,
    ).group(0)

    assert "void exitCurrent();" in header
    assert "TouchButton* exit_" in header
    assert "void updateControlsForState(int state)" in header
    assert "connect(exit_, &TouchButton::clicked, this, &RunPage::exitCurrent)" in source
    assert "void RunPage::exitCurrent()" in source
    exit_body = re.search(r"void RunPage::exitCurrent\(\) \{(.*?)\n\}", source, re.S).group(1)
    assert "emit finished();" in exit_body
    assert "emit finished();" not in terminal_body
    assert "updateControlsForState(state);" in terminal_body
    assert "exit_->setVisible(terminal)" in source


def test_emergency_stop_cancels_active_task_and_releases_wheels():
    source = read("src/agv_ui/src/RosBridge.cpp")

    assert "void RosBridge::requestEStop()" in source
    assert "AppState::instance().taskStatus()" in source
    assert "cancelTask(QString::fromStdString(ts.task_id));" in source
    assert "setWheelEnable(false);" in source


def test_map_editor_uses_thumbnail_library_and_no_file_open_dialog():
    source = read("src/agv_ui/src/pages/MapEditorPage.cpp")
    legacy_maps_source = read("src/agv_ui/src/pages/MapsPage.cpp")

    assert "地图管理" in source
    assert "路线 / 区域" in source
    assert "loadStaticMapPreview(entry)" in source
    assert "画禁行区" in source
    assert "画限速区" in source
    assert "连接选中点" in source
    assert "删除" in source
    assert "mapLibraryPanel" in source
    assert 'setObjectName("mapLibraryScroll")' in source
    assert "地图列表" in source
    assert "QScrollArea#mapLibraryScroll" in source
    assert "border:1px solid" in source
    assert "暂无地图" in source
    assert "scanMapLibrary" in source
    assert "loadMapThumbnail" in source
    assert "requestLoadMap" in source
    assert "deleteMap" in source
    assert "requestStartMapping" not in source
    assert "requestStopMapping" not in source
    assert "requestSaveMap" not in source
    assert "开始建图" not in source
    assert "设置导航点" not in source
    assert "保存地图" not in source
    assert "停止建图" not in source
    assert "QFileDialog::getOpenFileName" not in source
    assert "QFileDialog::getOpenFileName" not in legacy_maps_source


def test_settings_has_dedicated_new_map_page_for_mapping_workflow():
    cmake = read("src/agv_ui/CMakeLists.txt")
    settings_header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    settings_source = read("src/agv_ui/src/pages/SettingsPage.cpp")
    new_map_header = read("src/agv_ui/include/agv_ui/pages/NewMapPage.h")
    new_map_source = read("src/agv_ui/src/pages/NewMapPage.cpp")

    assert "NewMapPage" in settings_header
    assert "new_map_page_" in settings_header
    assert '#include "agv_ui/pages/NewMapPage.h"' in settings_source
    assert "new_map_page_ = new NewMapPage(bridge_)" in settings_source
    assert 'tabs->addTab(new_map_page_, QString::fromUtf8("＋ 新建地图"))' in settings_source
    assert "src/pages/NewMapPage.cpp" in cmake
    assert "include/agv_ui/pages/NewMapPage.h" in cmake

    for token in (
        "开始建图",
        "设置导航点",
        "保存地图",
        "停止建图",
        "建图中",
        "requestStartMapping",
        "requestStopMapping",
        "requestSaveMap",
        "ensureEditingStartPoint",
        "addNavigationPoint",
        "saveNavigationData",
    ):
        assert token in new_map_source or token in new_map_header


def test_new_map_page_reuses_live_map_canvas_mapping_workflow():
    header = read("src/agv_ui/include/agv_ui/pages/NewMapPage.h")
    source = read("src/agv_ui/src/pages/NewMapPage.cpp")

    assert '#include "agv_ui/widgets/MapCanvas.h"' in source
    assert "class MappingPreview" not in source
    assert "QPixmap" not in source
    assert "MapCanvas* canvas_" in header
    assert "canvas_ = new MapCanvas" in source
    assert "previewLay->addWidget(canvas_, 1)" in source

    start_body = re.search(r"void NewMapPage::startMapping\(\) \{(.*?)\n\}", source, re.S).group(1)
    assert "AppState::instance().clearMap();" in start_body
    assert start_body.index("clearMap()") < start_body.index("requestStartMapping()")


def test_new_map_page_debounces_mapping_start_stop_until_service_result():
    header = read("src/agv_ui/include/agv_ui/pages/NewMapPage.h")
    source = read("src/agv_ui/src/pages/NewMapPage.cpp")
    bridge_header = read("src/agv_ui/include/agv_ui/RosBridge.h")
    bridge_source = read("src/agv_ui/src/RosBridge.cpp")
    start_body = re.search(r"void NewMapPage::startMapping\(\) \{(.*?)\n\}", source, re.S).group(1)

    for token in (
        "TouchButton* start_btn_",
        "TouchButton* stop_btn_",
        "bool mapping_request_pending_",
        "void onMappingStartResult",
        "void onMappingStopResult",
        "void updateControlState",
    ):
        assert token in header

    assert "connect(bridge_, &RosBridge::mappingStartResult" in source
    assert "connect(bridge_, &RosBridge::mappingStopResult" in source
    assert "mapping_request_pending_ = true;" in start_body
    assert "updateControlState();" in start_body
    assert "void NewMapPage::onMappingStartResult" in source
    assert "void NewMapPage::onMappingStopResult" in source
    assert "const bool idle = !mapping_request_pending_ && !map_save_pending_;" in source
    assert "start_btn_->setEnabled(idle" in source
    assert "stop_btn_->setEnabled(idle" in source

    assert "void mappingStartResult(bool success, const QString& message);" in bridge_header
    assert "void mappingStopResult(bool success, const QString& message);" in bridge_header
    assert "emit mappingStartResult(false" in bridge_source
    assert "emit mappingStartResult(r->success" in bridge_source
    assert "emit mappingStopResult(false" in bridge_source
    assert "emit mappingStopResult(r->success" in bridge_source


def test_new_map_page_releases_mapping_buttons_when_service_call_hangs():
    header = read("src/agv_ui/include/agv_ui/pages/NewMapPage.h")
    source = read("src/agv_ui/src/pages/NewMapPage.cpp")

    assert "class QTimer;" in header
    assert "QTimer* mapping_request_timeout_" in header
    assert "void onMappingRequestTimeout" in header
    assert '#include <QTimer>' in source
    assert "mapping_request_timeout_ = new QTimer(this)" in source
    assert "mapping_request_timeout_->setSingleShot(true)" in source
    assert "connect(mapping_request_timeout_, &QTimer::timeout" in source
    assert "mapping_request_timeout_->start(25000)" in source
    assert "mapping_request_timeout_->stop()" in source
    assert "void NewMapPage::onMappingRequestTimeout" in source
    assert "mapping_request_pending_ = false;" in source
    assert "updateControlState();" in source


def test_saved_new_maps_refresh_map_editor_library():
    settings_source = read("src/agv_ui/src/pages/SettingsPage.cpp")
    new_map_header = read("src/agv_ui/include/agv_ui/pages/NewMapPage.h")
    new_map_source = read("src/agv_ui/src/pages/NewMapPage.cpp")
    save_body = re.search(r"void NewMapPage::saveMap\(\) \{(.*?)\n\}", new_map_source, re.S).group(1)

    assert "void mapSaved();" in new_map_header
    assert "void onMapSaveResult(bool success, const QString& saved_path)" in new_map_header
    assert "bool map_save_pending_" in new_map_header
    assert "emit mapSaved();" not in save_body
    assert "map_save_pending_ = true;" in save_body
    assert "requestSaveMap(name)" in save_body
    assert "connect(bridge_, &RosBridge::mapSaveResult" in new_map_source
    assert "void NewMapPage::onMapSaveResult" in new_map_source
    map_save_body = re.search(
        r"void NewMapPage::onMapSaveResult\(.*?\) \{(.*?)\n\}",
        new_map_source,
        re.S,
    ).group(1)
    assert "if (!map_save_pending_) return;" in map_save_body
    assert "if (success)" in map_save_body
    assert "emit mapSaved();" in map_save_body

    assert '#include <QTimer>' in settings_source
    assert "connect(new_map_page_, &NewMapPage::mapSaved" in settings_source
    assert "&MapEditorPage::reloadMaps" in settings_source
    assert "QTimer::singleShot" in settings_source
    assert "connect(tabs, &QTabWidget::currentChanged" in settings_source
    assert "tabs->indexOf(map_editor_)" in settings_source
    assert "map_editor_->reloadMaps();" in settings_source


def test_map_canvas_draws_blue_robot_triangle_while_waiting_for_first_map():
    source = read("src/agv_ui/src/widgets/MapCanvas.cpp")
    waiting_body = re.search(
        r"if \(rendered_\.isNull\(\)\) \{(.*?)return;",
        source,
        re.S,
    ).group(1)

    assert "void drawRobotPoseArrow" in source
    assert 'QColor("#2563eb")' in source
    assert "AppState::instance().pose()" in waiting_body
    assert "drawRobotPoseArrow(p" in waiting_body


def test_map_canvas_ignores_hidden_updates_and_throttles_repaints():
    header = read("src/agv_ui/include/agv_ui/widgets/MapCanvas.h")
    source = read("src/agv_ui/src/widgets/MapCanvas.cpp")

    for token in (
        "#include <QElapsedTimer>",
        "void showEvent(QShowEvent* event) override;",
        "bool updatesEnabled() const;",
        "QElapsedTimer map_render_timer_",
        "QElapsedTimer scan_render_timer_",
        "QElapsedTimer pose_render_timer_",
    ):
        assert token in header

    assert "constexpr qint64 kMapRenderIntervalMs = 300" in source
    assert "constexpr qint64 kScanRenderIntervalMs = 200" in source
    assert "constexpr qint64 kPoseRenderIntervalMs = 100" in source
    assert "bool MapCanvas::updatesEnabled() const" in source
    assert "return isVisible()" in source
    assert "void MapCanvas::showEvent(QShowEvent* event)" in source
    assert "onMapUpdated();" in source
    assert "onScanUpdated();" in source
    assert "onPoseUpdated();" in source

    for function_name, timer_name, interval_name in (
        ("onMapUpdated", "map_render_timer_", "kMapRenderIntervalMs"),
        ("onScanUpdated", "scan_render_timer_", "kScanRenderIntervalMs"),
        ("onPoseUpdated", "pose_render_timer_", "kPoseRenderIntervalMs"),
    ):
        body = re.search(
            rf"void MapCanvas::{function_name}\(\) \{{(.*?)\n\}}",
            source,
            re.S,
        ).group(1)
        assert "if (!updatesEnabled()) return;" in body
        assert f"{timer_name}.isValid()" in body
        assert f"{timer_name}.elapsed() < {interval_name}" in body
        assert f"{timer_name}.restart();" in body


def test_map_canvas_keeps_scan_overlay_long_enough_to_avoid_blinking():
    header = read("src/agv_ui/include/agv_ui/widgets/MapCanvas.h")
    source = read("src/agv_ui/src/widgets/MapCanvas.cpp")

    assert "static constexpr std::int64_t kScanOverlayKeepMs = 1200;" in header
    assert "ScanOverlayTrail scan_trail_{kScanOverlayKeepMs};" in header
    assert "anything older than 200 ms" not in header

    paint_body = re.search(r"void MapCanvas::paintEvent\(QPaintEvent\*\) \{(.*?)\n\}", source, re.S).group(1)
    assert "scan_trail_.prune(now_ms);" in paint_body
    assert "scan_trail_.samples().back()" in paint_body
    assert "for (const auto& pt : sample.points)" in paint_body


def test_ros_bridge_throttles_large_map_messages_before_gui_queue():
    source = read("src/agv_ui/src/RosBridge.cpp")

    assert "#include <QElapsedTimer>" in source
    assert "constexpr qint64 kMapGuiPublishIntervalMs = 300" in source
    assert "auto map_gui_timer = std::make_shared<QElapsedTimer>()" in source
    assert "map_gui_timer->isValid()" in source
    assert "map_gui_timer->elapsed() < kMapGuiPublishIntervalMs" in source
    assert "map_gui_timer->restart()" in source
    map_subscription = re.search(
        r"sub_map_ = node_->create_subscription<nav_msgs::msg::OccupancyGrid>\((.*?)\n    sub_bat_",
        source,
        re.S,
    ).group(1)
    assert "map_gui_timer" in map_subscription
    assert map_subscription.index("map_gui_timer->restart()") < map_subscription.index("auto msg = *m")


def test_ros_bridge_mapping_requests_wait_for_service_off_gui_thread():
    source = read("src/agv_ui/src/RosBridge.cpp")
    start_body = re.search(r"void RosBridge::requestStartMapping\(\) \{(.*?)\n\}", source, re.S).group(1)
    stop_body = re.search(r"void RosBridge::requestStopMapping\(\) \{(.*?)\n\}", source, re.S).group(1)

    assert "#include <thread>" in source
    assert "std::thread([this, client]" in start_body
    assert "std::thread([this, client]" in stop_body
    assert "client->wait_for_service(std::chrono::seconds(3))" in start_body
    assert "client->wait_for_service(std::chrono::seconds(3))" in stop_body
    assert "service_is_ready()" not in start_body
    assert "service_is_ready()" not in stop_body
    assert ".detach();" in start_body
    assert ".detach();" in stop_body
    assert "emit mappingStartResult(false" in start_body
    assert "emit mappingStopResult(false" in stop_body


def test_task_editor_exposes_arrival_action_types_and_saves_nav_yaml():
    source = read("src/agv_ui/src/pages/TaskEditorPage.cpp")
    header = read("src/agv_ui/include/agv_ui/pages/TaskEditorPage.h")

    for token in (
        "rotate",
        "move_relative",
        "open_door",
        "push_out",
        "aux_push",
        "aux_in",
        "wait_confirm",
        "door_id",
        "pusher_id",
        "QSpinBox",
        "setRange(1, 4)",
        "action_bay_id_",
    ):
        assert token in source

    assert "saveNavigationData" in source
    assert "arrival_actions" in source
    assert "cruise_routes" in source
    assert "addPointToRoute" in source
    assert "removePointFromRoute" in source
    assert "makeEditorCard" in source
    assert "导航点列表" in source
    assert "巡航路线" in source
    assert "到位动作" in source
    assert "请选择左侧导航点" in source
    assert "action_title_" in header
    assert "point_empty_" in header
    assert "route_empty_" in header
    assert "action_empty_" in header


def test_task_editor_action_type_combo_displays_chinese_but_saves_stable_values():
    source = read("src/agv_ui/src/pages/TaskEditorPage.cpp")

    for label, value in (
        ("旋转", "rotate"),
        ("平移", "move_relative"),
        ("开门", "open_door"),
        ("关门", "close_door"),
        ("主推杆推进", "push_out"),
        ("主推杆回退", "retract"),
        ("副推杆推进", "aux_push"),
        ("副推杆回退", "aux_in"),
        ("延时", "delay"),
        ("等待确认", "wait_confirm"),
    ):
        assert f'addActionType(QString::fromUtf8("{label}"), "{value}")' in source

    assert "QString actionDisplayName(const QString& type)" in source
    assert "action_type_->currentData().toString()" in source
    assert "makeAction(action_type_->currentData().toString())" in source
    assert "action.name = actionDisplayName(type);" in source
    assert "actionDisplayName(action.type)" in source


def test_app_state_tracks_latest_navigation_map_and_light_run_mode():
    header = read("src/agv_ui/include/agv_ui/AppState.h")
    source = read("src/agv_ui/src/AppState.cpp")
    home_source = read("src/agv_ui/src/pages/HomePage.cpp")

    for token in (
        "currentMapEntry",
        "currentNavigationData",
        "setCurrentMap",
        "lightRunMode",
        "setLightRunMode",
    ):
        assert token in header
        assert token in source

    assert "auto* map = AppState::instance().currentMapEntry()" not in home_source
    assert "const auto map = AppState::instance().currentMapEntry()" in home_source


def test_ros_bridge_supports_wait_confirm_and_light_run_suppression():
    header = read("src/agv_ui/include/agv_ui/RosBridge.h")
    source = read("src/agv_ui/src/RosBridge.cpp")

    assert "agv_msgs/srv/continue_task.hpp" in header
    assert "continueTask" in header
    assert "cli_continue_task_" in header
    assert 'create_client<agv_msgs::srv::ContinueTask>("continue_task")' in source
    assert "AppState::instance().lightRunMode()" in source
    assert "setScan(msg)" in source
    assert "setMap(msg)" in source


def test_settings_page_can_toggle_production_and_debug_diagnostics_mode():
    settings_header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    settings_source = read("src/agv_ui/src/pages/SettingsPage.cpp")
    bridge_header = read("src/agv_ui/include/agv_ui/RosBridge.h")
    bridge_source = read("src/agv_ui/src/RosBridge.cpp")

    for token in (
        "diagnostics_mode_label_",
        "diagnostics_toggle_btn_",
        "diagnostics_debug_enabled_",
        "void updateDiagnosticsMode",
        "void toggleDiagnosticsMode",
        "void onDiagnosticsModeSetResult",
    ):
        assert token in settings_header

    assert "buildDiagnosticsModeCard" in settings_source
    assert "connect(bridge_, &RosBridge::diagnosticsModeChanged" in settings_source
    assert "connect(bridge_, &RosBridge::diagnosticsModeSetResult" in settings_source
    assert "bridge_->setDiagnosticsDebug(!diagnostics_debug_enabled_)" in settings_source

    for token in (
        "std_msgs/msg/string.hpp",
        "setDiagnosticsDebug",
        "diagnosticsModeChanged",
        "diagnosticsModeSetResult",
        "cli_set_diagnostics_debug_",
        "sub_diagnostics_mode_",
    ):
        assert token in bridge_header

    assert '"nav_diagnostics/mode"' in bridge_source
    assert '"set_diagnostics_debug"' in bridge_source
    assert "create_client<std_srvs::srv::SetBool>" in bridge_source
    assert "create_subscription<std_msgs::msg::String>" in bridge_source


def test_cmake_does_not_install_missing_config_directory_unconditionally():
    cmake = read("src/agv_ui/CMakeLists.txt")
    new_map = read("src/agv_ui/src/pages/NewMapPage.cpp")

    assert "install(DIRECTORY launch config" not in cmake
    assert 'if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/launch")' in cmake
    assert 'if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/config")' in cmake
    assert "editing_data_ = MapNavigationData{}" not in new_map
    assert "editing_data_ = MapNavigationData()" in new_map
