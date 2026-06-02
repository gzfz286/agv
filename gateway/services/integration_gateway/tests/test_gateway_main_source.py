from pathlib import Path


SERVICE_ROOT = Path(__file__).resolve().parents[1]


def test_gateway_main_wires_http_server_to_mqtt_agv_client():
    source = (SERVICE_ROOT / "app/main.py").read_text(encoding="utf-8")

    assert "GatewayHttpServer" in source
    assert "MqttAgvClient" in source
    assert "PahoMqttTransport" in source
    assert "INTEGRATION_GATEWAY_HOST" in source
    assert "AGV_DEFAULT_VEHICLE_ID" in source
