from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[3]


def _function_body(source: str, name: str) -> str:
    match = re.search(
        rf"(?:void|bool) RosBridge::{name}\([^)]*\) \{{(.*?)\n\}}",
        source,
        re.S,
    )
    assert match, f"missing RosBridge::{name}"
    return match.group(1)


def test_load_map_request_reports_service_result_to_operator():
    source = (ROOT / "src/agv_ui/src/RosBridge.cpp").read_text(encoding="utf-8")
    body = _function_body(source, "requestLoadMap")

    assert "service_is_ready()" in body
    assert "async_send_request(req," in body
    assert "r->success" in body
    assert "notification" in body


def test_mapping_services_report_unavailable_before_sending_requests():
    source = (ROOT / "src/agv_ui/src/RosBridge.cpp").read_text(encoding="utf-8")

    for name in ("requestStartMapping", "requestStopMapping"):
        body = _function_body(source, name)
        assert "wait_for_service(std::chrono::seconds(3))" in body
        assert "notification" in body

    body = _function_body(source, "requestSaveMap")
    assert "service_is_ready()" in body
    assert "notification" in body
    assert "emit mapSaveResult(false" in body


def test_save_map_request_reports_result_to_mapping_page():
    header = (ROOT / "src/agv_ui/include/agv_ui/RosBridge.h").read_text(
        encoding="utf-8"
    )
    source = (ROOT / "src/agv_ui/src/RosBridge.cpp").read_text(encoding="utf-8")
    body = _function_body(source, "requestSaveMap")

    assert "void mapSaveResult(bool success, const QString& saved_path);" in header
    assert "emit mapSaveResult(false" in body
    assert "emit mapSaveResult(r->success" in body


def test_semantic_map_reload_service_reports_result_to_operator():
    header = (ROOT / "src/agv_ui/include/agv_ui/RosBridge.h").read_text(
        encoding="utf-8"
    )
    source = (ROOT / "src/agv_ui/src/RosBridge.cpp").read_text(encoding="utf-8")
    body = _function_body(source, "requestReloadSemanticMap")

    assert "void requestReloadSemanticMap();" in header
    assert "cli_reload_semantic_map_" in header
    assert 'create_client<std_srvs::srv::Trigger>("reload_semantic_map")' in source
    assert "service_is_ready()" in body
    assert "async_send_request" in body
    assert "r->success" in body
    assert "notification" in body


def test_map_click_persists_and_draws_navigation_goal_marker():
    header = (ROOT / "src/agv_ui/include/agv_ui/widgets/MapCanvas.h").read_text(
        encoding="utf-8"
    )
    source = (ROOT / "src/agv_ui/src/widgets/MapCanvas.cpp").read_text(
        encoding="utf-8"
    )

    assert "void setNavigationGoal(double world_x, double world_y);" in header
    assert "bool hasNavigationGoal() const" in header
    assert "setNavigationGoal(wx, wy);" in source
    assert "navigation_goal_active_" in source
    assert "navigation_goal_x_" in source
    assert "navigation_goal_y_" in source
    assert "drawEllipse(QPointF(goal_px, goal_py)" in source


def test_navigation_goals_are_enabled_only_after_start_service_succeeds():
    bridge_header = (ROOT / "src/agv_ui/include/agv_ui/RosBridge.h").read_text(
        encoding="utf-8"
    )
    bridge_source = (ROOT / "src/agv_ui/src/RosBridge.cpp").read_text(
        encoding="utf-8"
    )
    maps_header = (ROOT / "src/agv_ui/include/agv_ui/pages/MapsPage.h").read_text(
        encoding="utf-8"
    )
    maps_source = (ROOT / "src/agv_ui/src/pages/MapsPage.cpp").read_text(
        encoding="utf-8"
    )
    start_body = re.search(
        r"void MapsPage::onStartNav\(\) \{(.*?)\n\}",
        maps_source,
        re.S,
    ).group(1)

    assert "void navigationStartResult(bool success, const QString& message);" in bridge_header
    assert "emit navigationStartResult(r->success" in bridge_source
    assert "void onNavigationStartResult(bool success, const QString& message);" in maps_header
    assert "connect(bridge_, &RosBridge::navigationStartResult" in maps_source
    assert "nav_start_pending_ = true;" in start_body
    assert "setGoalSelectionEnabled(true)" not in start_body
    assert "nav_active_ = true;" not in start_body
    assert "void MapsPage::onNavigationStartResult(bool success, const QString& message)" in maps_source
    assert "setGoalSelectionEnabled(success)" in maps_source


def test_navigation_start_stop_clears_stale_goal_marker():
    maps_source = (ROOT / "src/agv_ui/src/pages/MapsPage.cpp").read_text(
        encoding="utf-8"
    )
    start_body = re.search(
        r"void MapsPage::onStartNav\(\) \{(.*?)\n\}",
        maps_source,
        re.S,
    ).group(1)
    stop_body = re.search(
        r"void MapsPage::onStopNav\(\) \{(.*?)\n\}",
        maps_source,
        re.S,
    ).group(1)

    assert "clearNavigationGoal()" in start_body
    assert "clearNavigationGoal()" in stop_body


def test_map_goal_click_is_ignored_when_navigation_is_not_active():
    maps_source = (ROOT / "src/agv_ui/src/pages/MapsPage.cpp").read_text(
        encoding="utf-8"
    )
    goal_body = re.search(
        r"void MapsPage::onMapGoalSelected\(double world_x, double world_y\) \{(.*?)\n\}",
        maps_source,
        re.S,
    ).group(1)

    assert "if (!nav_active_)" in goal_body
    assert "clearNavigationGoal()" in goal_body
    assert "return;" in goal_body


def test_nav_goal_publish_requires_live_nav2_subscriber():
    bridge_header = (ROOT / "src/agv_ui/include/agv_ui/RosBridge.h").read_text(
        encoding="utf-8"
    )
    bridge_source = (ROOT / "src/agv_ui/src/RosBridge.cpp").read_text(
        encoding="utf-8"
    )
    maps_source = (ROOT / "src/agv_ui/src/pages/MapsPage.cpp").read_text(
        encoding="utf-8"
    )
    publish_body = _function_body(bridge_source, "publishNavGoal")
    goal_body = re.search(
        r"void MapsPage::onMapGoalSelected\(double world_x, double world_y\) \{(.*?)\n\}",
        maps_source,
        re.S,
    ).group(1)

    assert "bool publishNavGoal(double world_x, double world_y" in bridge_header
    assert "get_subscription_count()" in publish_body
    assert "return false;" in publish_body
    assert "if (!bridge_->publishNavGoal(world_x, world_y))" in goal_body


def test_settings_page_exposes_navigation_speed_profiles():
    bridge_header = (ROOT / "src/agv_ui/include/agv_ui/RosBridge.h").read_text(
        encoding="utf-8"
    )
    bridge_source = (ROOT / "src/agv_ui/src/RosBridge.cpp").read_text(
        encoding="utf-8"
    )
    settings_source = (ROOT / "src/agv_ui/src/pages/SettingsPage.cpp").read_text(
        encoding="utf-8"
    )

    assert "agv_msgs/srv/set_nav_speed.hpp" in bridge_header
    assert "requestNavigationSpeedProfile" in bridge_header
    assert 'create_client<agv_msgs::srv::SetNavSpeed>("set_navigation_speed")' in bridge_source
    assert 'requestNavigationSpeedProfile("slow")' in settings_source
    assert 'requestNavigationSpeedProfile("standard")' in settings_source
    assert 'requestNavigationSpeedProfile("fast")' in settings_source


def test_maps_page_shows_current_navigation_speed_profile():
    bridge_header = (ROOT / "src/agv_ui/include/agv_ui/RosBridge.h").read_text(
        encoding="utf-8"
    )
    bridge_source = (ROOT / "src/agv_ui/src/RosBridge.cpp").read_text(
        encoding="utf-8"
    )
    maps_header = (ROOT / "src/agv_ui/include/agv_ui/pages/MapsPage.h").read_text(
        encoding="utf-8"
    )
    maps_source = (ROOT / "src/agv_ui/src/pages/MapsPage.cpp").read_text(
        encoding="utf-8"
    )

    assert "void navigationSpeedProfileChanged(const QString& profile);" in bridge_header
    assert "emit navigationSpeedProfileChanged(profile)" in bridge_source
    assert 'create_subscription<std_msgs::msg::String>("navigation_speed_profile"' not in bridge_source
    assert 'create_subscription<std_msgs::msg::String>(\n        "navigation_speed_profile",\n        rclcpp::QoS(1).reliable().transient_local()' in bridge_source
    assert "currentSpeedChanged" not in bridge_header
    assert "currentSpeedChanged" not in maps_source
    assert "QLabel*       profile_label_" in maps_header
    assert "void onNavigationSpeedProfileChanged(const QString& profile);" in maps_header
    assert "profile_label_ = new QLabel" in maps_source

    assert "connect(bridge_, &RosBridge::navigationSpeedProfileChanged" in maps_source
    assert "void MapsPage::onNavigationSpeedProfileChanged(const QString& profile)" in maps_source
    assert "profile_label_->setText" in maps_source
    assert "当前挡位: 高速" in maps_source
    assert "当前挡位" in maps_source
    assert "当前速度" not in maps_source


def test_navigation_speed_profile_request_keeps_ui_state_when_tuner_is_missing():
    bridge_source = (ROOT / "src/agv_ui/src/RosBridge.cpp").read_text(
        encoding="utf-8"
    )
    body = _function_body(bridge_source, "requestNavigationSpeedProfile")

    assert "emit navigationSpeedProfileChanged(profile);" in body
    assert body.index("emit navigationSpeedProfileChanged(profile);") < body.index(
        "service_is_ready()"
    )
    assert "profile stored locally" in body
