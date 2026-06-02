from __future__ import annotations

import json
from typing import Any

import rclpy
from rclpy.node import Node

from .cabin_state import CabinStateStore
from .http_server import ApiContext
from .mqtt_bridge_core import handle_standard_command
from .standard_protocol import CHANNEL_ACKS, CHANNEL_COMMANDS, topic_for
from .task_store import TaskStore


class MqttBridgeRuntime:
    def __init__(
        self,
        *,
        ctx: ApiContext,
        vehicle_id: str,
        broker_host: str,
        broker_port: int,
        username: str = "",
        password: str = "",
        logger: Any | None = None,
    ):
        self.ctx = ctx
        self.vehicle_id = vehicle_id
        self.broker_host = broker_host
        self.broker_port = int(broker_port)
        self.username = username
        self.password = password
        self.logger = logger
        self._client = None

    def start(self) -> None:
        try:
            import paho.mqtt.client as mqtt
        except Exception as exc:
            self._log_error(f"paho-mqtt is not available: {exc}")
            raise

        client = mqtt.Client()
        if self.username:
            client.username_pw_set(self.username, self.password or None)
        client.on_connect = self._on_connect
        client.on_message = self._on_message
        client.connect_async(self.broker_host, self.broker_port, keepalive=30)
        client.loop_start()
        self._client = client
        self._log_info(
            f"AGV MQTT bridge connecting to {self.broker_host}:{self.broker_port} "
            f"as {self.vehicle_id}"
        )

    def stop(self) -> None:
        client = self._client
        self._client = None
        if client is not None:
            client.loop_stop()
            client.disconnect()

    def _on_connect(self, client, userdata, flags, rc):
        if rc != 0:
            self._log_error(f"MQTT connect failed: rc={rc}")
            return
        topic = topic_for(self.vehicle_id, CHANNEL_COMMANDS)
        client.subscribe(topic)
        self._log_info(f"AGV MQTT bridge subscribed {topic}")

    def _on_message(self, client, userdata, msg):
        ack = handle_standard_command(
            msg.payload,
            self.ctx,
            expected_vehicle_id=self.vehicle_id,
        )
        client.publish(
            topic_for(self.vehicle_id, CHANNEL_ACKS),
            json.dumps(ack, ensure_ascii=False, separators=(",", ":")),
            qos=1,
        )

    def _log_info(self, message: str) -> None:
        if self.logger is not None:
            self.logger.info(message)

    def _log_error(self, message: str) -> None:
        if self.logger is not None:
            self.logger.error(message)


class AgvMqttBridgeNode(Node):
    def __init__(self):
        super().__init__("agv_mqtt_bridge")
        self.declare_parameter("vehicle_id", "AGV-01")
        self.declare_parameter("map_id", "MAP_A")
        self.declare_parameter("broker_host", "127.0.0.1")
        self.declare_parameter("broker_port", 1883)
        self.declare_parameter("username", "")
        self.declare_parameter("password", "")

        vehicle_id = str(self.get_parameter("vehicle_id").value)
        cabins = CabinStateStore()
        ctx = ApiContext(
            vehicle_id=vehicle_id,
            map_id=str(self.get_parameter("map_id").value),
            cabins=cabins,
            tasks=TaskStore(vehicle_id, cabins),
        )
        self._runtime = MqttBridgeRuntime(
            ctx=ctx,
            vehicle_id=vehicle_id,
            broker_host=str(self.get_parameter("broker_host").value),
            broker_port=int(self.get_parameter("broker_port").value),
            username=str(self.get_parameter("username").value),
            password=str(self.get_parameter("password").value),
            logger=self.get_logger(),
        )
        self._runtime.start()

    def destroy_node(self):
        try:
            runtime = getattr(self, "_runtime", None)
            if runtime is not None:
                runtime.stop()
        finally:
            super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = AgvMqttBridgeNode()
        rclpy.spin(node)
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.shutdown()
