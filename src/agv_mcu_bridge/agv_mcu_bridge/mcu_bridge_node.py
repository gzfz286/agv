"""ROS 2 node bridging /mcu_command (agv_msgs/McuCommand) to the AMKN8638
STM32 lower computer over serial.

Inbound:
    /mcu_command  agv_msgs/McuCommand
    /emergency_stop, /clear_emergency_stop  std_srvs/Trigger

Outbound:
    /mcu_response   agv_msgs/McuResponse  (ack per inbound command)
    /battery_state  agv_msgs/BatteryState (1 Hz, soc from STM32 status)
    /safety_state   agv_msgs/SafetyState  (1 Hz, mirrors local e-stop flag)

Mirrors the topic surface of stub_drivers/stub_mcu so the UI doesn't need
to change when switching from stub to real driver.
"""
from __future__ import annotations

import os
import threading
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.exceptions import ParameterUninitializedException
from rclpy.node import Node
from std_srvs.srv import Trigger

from agv_msgs.msg import BatteryState, McuCommand, McuResponse, SafetyState

from .stm32_protocol import (
    ActionCode,
    build_action_frame,
    build_frame,
    try_parse_status_frames,
)


_COMMAND_TO_ACTION = {
    McuCommand.CMD_OPEN_DOOR: ActionCode.OPEN_DOOR,
    McuCommand.CMD_CLOSE_DOOR: ActionCode.CLOSE_DOOR,
    McuCommand.CMD_PUSH: ActionCode.PUSH,
    McuCommand.CMD_RETRACT: ActionCode.RETRACT,
    McuCommand.CMD_RESET: ActionCode.STOP,
}


class McuBridgeNode(Node):
    def __init__(self) -> None:
        super().__init__("mcu_bridge")
        self.declare_parameter("port", "/dev/agv_mcu")
        self.declare_parameter(
            "fallback_ports", ["/dev/ttySTM32", "/dev/ttyUSB2", "/dev/ttyACM0"],
        )
        self.declare_parameter("baudrate", 115200)
        self.declare_parameter("status_publish_rate_hz", 1.0)

        self.port = str(self.get_parameter("port").value)
        try:
            self.fallback_ports = list(self.get_parameter("fallback_ports").value)
        except ParameterUninitializedException:
            self.fallback_ports = []
        self.baudrate = int(self.get_parameter("baudrate").value)
        status_rate = max(0.1, float(self.get_parameter("status_publish_rate_hz").value))

        self._serial = None
        self._serial_lock = threading.Lock()
        self._running = True
        self._online = False
        self._battery_percent = 100
        self._estop = False

        self._sub_cmd = self.create_subscription(
            McuCommand, "mcu_command", self._on_command, 10
        )
        self._pub_response = self.create_publisher(McuResponse, "mcu_response", 10)
        self._pub_battery = self.create_publisher(BatteryState, "battery_state", 10)
        self._pub_safety = self.create_publisher(SafetyState, "safety_state", 10)

        self._srv_estop = self.create_service(
            Trigger, "emergency_stop", self._on_estop)
        self._srv_clear = self.create_service(
            Trigger, "clear_emergency_stop", self._on_clear_estop)

        self._timer = self.create_timer(1.0 / status_rate, self._publish_status)
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()
        self.get_logger().info(
            f"MCU bridge starting (port={self.port}, baud={self.baudrate})"
        )

    def destroy_node(self) -> bool:
        self._running = False
        if self._thread.is_alive():
            self._thread.join(timeout=1.5)
        with self._serial_lock:
            serial_port = self._serial
            self._serial = None
        if serial_port is not None:
            try:
                serial_port.close()
            except Exception:
                pass
        return super().destroy_node()

    def _candidate_ports(self) -> list[str]:
        return [
            port
            for port in [self.port, *self.fallback_ports]
            if port and os.path.exists(port)
        ]

    def _read_loop(self) -> None:
        buffer = bytearray()
        while self._running:
            ports = self._candidate_ports()
            if not ports:
                self._online = False
                time.sleep(2.0)
                continue
            try:
                import serial

                serial_port = serial.Serial(ports[0], self.baudrate, timeout=0.2)
                with self._serial_lock:
                    self._serial = serial_port
                self.port = ports[0]
                self._online = True
                self.get_logger().info(f"MCU bridge connected on {self.port}")
                buffer.clear()
                while self._running:
                    data = serial_port.read(64)
                    if data:
                        buffer.extend(data)
                        for status in try_parse_status_frames(buffer):
                            self._online = status.online
                            self._battery_percent = max(0, min(100, status.battery_percent))
            except Exception as exc:
                if self._running:
                    self.get_logger().warning(f"MCU bridge serial error: {exc}")
                    self._online = False
                    time.sleep(1.0)
            finally:
                with self._serial_lock:
                    serial_port = self._serial
                    self._serial = None
                if serial_port is not None:
                    try:
                        serial_port.close()
                    except Exception:
                        pass

    def _send_bytes(self, frame: bytes) -> bool:
        with self._serial_lock:
            serial_port = self._serial
            if serial_port is None:
                return False
            try:
                serial_port.write(frame)
                return True
            except Exception as exc:
                self.get_logger().warning(f"MCU bridge write failed: {exc}")
                try:
                    serial_port.close()
                except Exception:
                    pass
                self._serial = None
                self._online = False
                return False

    def _on_command(self, msg: McuCommand) -> None:
        ok = False
        detail = ""
        if msg.command == McuCommand.CMD_QUERY_BAT:
            ok = True
            detail = f"battery={self._battery_percent}%"
            self._publish_battery_now()
        elif msg.command == McuCommand.CMD_RAW:
            payload = bytes(msg.payload)
            if not payload:
                detail = "raw command with empty payload"
            else:
                ok = self._send_bytes(build_frame(payload[0], payload[1:]))
                detail = "raw frame queued" if ok else "serial offline"
        else:
            action = _COMMAND_TO_ACTION.get(msg.command)
            if action is None:
                detail = f"unknown command 0x{msg.command:02X}"
            else:
                ok = self._send_bytes(build_action_frame(action))
                detail = action.name if ok else "serial offline"

        response = McuResponse()
        response.sequence = msg.sequence
        response.command = msg.command
        response.success = ok
        response.detail = detail
        self._pub_response.publish(response)
        self.get_logger().info(
            f"cmd seq={msg.sequence} cmd=0x{msg.command:02X} -> {detail}"
        )

    def _on_estop(self, _request, response):
        self._estop = True
        self._send_bytes(build_action_frame(ActionCode.STOP))
        response.success = True
        response.message = "emergency stop latched"
        self.get_logger().warning("EMERGENCY STOP latched")
        return response

    def _on_clear_estop(self, _request, response):
        self._estop = False
        response.success = True
        response.message = "emergency stop cleared"
        return response

    def _publish_battery_now(self) -> None:
        battery = BatteryState()
        battery.stamp = self.get_clock().now().to_msg()
        battery.voltage = 24.0 + 0.04 * (self._battery_percent - 50)
        battery.current = 0.0
        battery.soc = float(self._battery_percent)
        battery.temperature = 25.0
        battery.charging = False
        self._pub_battery.publish(battery)

    def _publish_status(self) -> None:
        self._publish_battery_now()
        safety = SafetyState()
        safety.stamp = self.get_clock().now().to_msg()
        safety.emergency_stop = self._estop
        safety.bumper = False
        safety.charge_dock_detected = False
        safety.io_bitmap = 0
        if self._online:
            safety.io_bitmap |= 0x01
        self._pub_safety.publish(safety)


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = McuBridgeNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
