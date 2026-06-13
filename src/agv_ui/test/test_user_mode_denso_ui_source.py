from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_main_window_uses_operator_mode_stack_instead_of_engineering_sidenav():
    header = read("src/agv_ui/include/agv_ui/MainWindow.h")
    source = read("src/agv_ui/src/MainWindow.cpp")

    for page in (
        "DeliveryPage",
        "CruisePage",
        "StartCheckPage",
        "RunPage",
        "HistoryPage",
    ):
        assert page in header
        assert f'pages/{page}.h' in source

    assert "SideNav" not in source
    assert "DebugPage" not in source
    assert "HomePage::deliveryRequested" in source
    assert "HomePage::cruiseRequested" in source
    assert "stack_->setCurrentIndex(PageDelivery)" in source
    assert "stack_->setCurrentIndex(PageCruise)" in source


def test_home_page_exposes_delivery_and_cruise_entry_points_only_through_signals():
    header = read("src/agv_ui/include/agv_ui/pages/HomePage.h")
    source = read("src/agv_ui/src/pages/HomePage.cpp")

    for signal in (
        "deliveryRequested",
        "cruiseRequested",
        "manualRequested",
        "historyRequested",
        "settingsRequested",
    ):
        assert signal in header

    assert "emit deliveryRequested()" in source
    assert "emit cruiseRequested()" in source
    assert "startTask(" not in source
    assert "startTaskById(" not in source
    assert "makeModeButton" in source
    assert ":/assets/agv-t300-logistics.png" in source


def test_denso_manual_and_settings_survive_operator_ui_merge():
    bridge_header = read("src/agv_ui/include/agv_ui/RosBridge.h")
    bridge_source = read("src/agv_ui/src/RosBridge.cpp")
    manual_header = read("src/agv_ui/include/agv_ui/pages/ManualPage.h")
    manual_source = read("src/agv_ui/src/pages/ManualPage.cpp")
    settings_header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    settings_source = read("src/agv_ui/src/pages/SettingsPage.cpp")
    hardware_header = read("src/agv_ui/include/agv_ui/pages/HardwareConfigPage.h")
    hardware_source = read("src/agv_ui/src/pages/HardwareConfigPage.cpp")

    assert "sendDensoRpc" in bridge_header
    assert "void RosBridge::sendDensoRpc" in bridge_source

    assert "backRequested" in manual_header
    assert "emit backRequested()" in manual_source
    assert "buildDensoPanel" in manual_source
    for call in (
        'sendDensoDoorJog(1, "jog_forward")',
        'sendDensoDoorJog(1, "jog_reverse")',
        'sendDensoDoorJog(1, "jog_stop")',
        'sendDensoRpcAfterHardwareEnabled("xyz", "home"',
        'sendDensoRpcAfterHardwareEnabled("xyz", "move_slot"',
        'sendDensoRpc("slot", "roll"',
        'sendDensoRpc("slot", "stop"',
    ):
        assert call in manual_source
    assert 'sendDensoRpc("door", op' in manual_source

    assert "backRequested" in settings_header
    assert "emit backRequested()" in settings_source
    assert "HardwareConfigPage" in settings_source
    assert "DensoCabinEditors" in hardware_header
    assert "rs485_drive_uart" in hardware_source
    assert "tof_snapshot" in hardware_source
