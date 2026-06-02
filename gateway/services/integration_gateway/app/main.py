from __future__ import annotations

import os
import signal
import time

from app.clients.mqtt_agv_client import MqttAgvClient, PahoMqttTransport
from app.server.gateway_http import GatewayContext, GatewayHttpServer


def main() -> None:
    host = os.getenv("INTEGRATION_GATEWAY_HOST", "0.0.0.0")
    port = int(os.getenv("INTEGRATION_GATEWAY_PORT", "8090"))
    vehicle_id = os.getenv("AGV_DEFAULT_VEHICLE_ID", "AGV-01")
    mqtt_host = os.getenv("MQTT_BROKER_HOST", "127.0.0.1")
    mqtt_port = int(os.getenv("MQTT_BROKER_PORT", "1883"))
    mqtt_username = os.getenv("MQTT_USERNAME", "")
    mqtt_password = os.getenv("MQTT_PASSWORD", "")

    transport = PahoMqttTransport(
        host=mqtt_host,
        port=mqtt_port,
        username=mqtt_username,
        password=mqtt_password,
    )
    agv_client = MqttAgvClient(transport=transport)
    transport.subscribe_acks(agv_client.handle_ack)

    server = GatewayHttpServer(
        host,
        port,
        GatewayContext(default_vehicle_id=vehicle_id, agv_client=agv_client),
    )
    stop = {"requested": False}

    def _request_stop(signum, frame):
        stop["requested"] = True

    signal.signal(signal.SIGINT, _request_stop)
    signal.signal(signal.SIGTERM, _request_stop)

    server.start()
    try:
        while not stop["requested"]:
            time.sleep(0.2)
    finally:
        server.stop()
        transport.stop()


if __name__ == "__main__":
    main()
