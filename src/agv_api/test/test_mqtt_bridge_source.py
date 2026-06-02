from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def test_api_node_can_start_mqtt_bridge_with_shared_context():
    setup_py = (ROOT / "src/agv_api/setup.py").read_text(encoding="utf-8")
    api_node = (ROOT / "src/agv_api/agv_api/api_node.py").read_text(encoding="utf-8")
    node_py = (ROOT / "src/agv_api/agv_api/mqtt_bridge_node.py").read_text(encoding="utf-8")

    assert "mqtt_bridge_node = agv_api.mqtt_bridge_node:main" in setup_py
    assert "MqttBridgeRuntime" in api_node
    assert 'declare_parameter("mqtt_enabled", False)' in api_node
    assert 'declare_parameter("mqtt_broker_host"' in api_node
    assert "handle_standard_command" in node_py
    assert "topic_for" in node_py


def test_api_launch_exposes_optional_mqtt_bridge_parameters():
    launch_py = (ROOT / "src/agv_api/launch/api.launch.py").read_text(encoding="utf-8")

    assert 'DeclareLaunchArgument("mqtt_enabled", default_value="false")' in launch_py
    assert 'DeclareLaunchArgument("mqtt_broker_host", default_value="127.0.0.1")' in launch_py
    assert '"mqtt_enabled": LaunchConfiguration("mqtt_enabled")' in launch_py
    assert '"mqtt_broker_host": LaunchConfiguration("mqtt_broker_host")' in launch_py
