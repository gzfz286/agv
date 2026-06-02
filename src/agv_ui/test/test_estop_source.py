from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_ui_estop_calls_lower_computer_and_wheel_driver():
    header = read("src/agv_ui/include/agv_ui/RosBridge.h")
    source = read("src/agv_ui/src/RosBridge.cpp")
    main_window = read("src/agv_ui/src/MainWindow.cpp")

    assert "EStopBar" in main_window
    assert "cli_estop_" in header
    assert "cli_wheel_estop_" in header
    assert 'create_client<std_srvs::srv::Trigger>("emergency_stop")' in source
    assert 'create_client<std_srvs::srv::Trigger>("wheel_emergency_stop")' in source
    assert "cli_estop_->async_send_request" in source
    assert "cli_wheel_estop_->async_send_request" in source
    assert "pub_cmdvel_->publish(t);" in source
