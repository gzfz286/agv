"""ROS 2 node bridging /mcu_command (agv_msgs/McuCommand) to the AMKN8638
STM32 lower computer over serial.

Inbound:
    /mcu_command  agv_msgs/McuCommand
    /emergency_stop, /clear_emergency_stop  std_srvs/Trigger

Outbound:
    /mcu_response   agv_msgs/McuResponse  (ack per inbound command)
    /battery_state  agv_msgs/BatteryState (1 Hz, soc from STM32 status)
    /safety_state   agv_msgs/SafetyState  (1 Hz, mirrors local e-stop flag)
    /tof_safety_state agv_msgs/TofSafetyState (async TOFSense-M guard state)

Mirrors the topic surface of stub_drivers/stub_mcu so the UI doesn't need
to change when switching from stub to real driver.
"""
from __future__ import annotations

import json
import os
import threading
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.exceptions import ParameterUninitializedException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import Bool
from std_srvs.srv import SetBool, Trigger

from agv_msgs.msg import (
    BatteryState,
    DensoCabinState,
    McuCommand,
    McuResponse,
    SafetyState,
    TofSafetyState,
)
from agv_msgs.srv import McuRpc

from .denso_cabin_protocol import try_parse_denso_status_event
from .stm32_protocol import (
    CMD_RESET,
    build_rpc_line,
    build_command_steps,
    hardware_config_from_parameter_values,
    try_parse_estop_event,
    try_parse_tof_event,
    try_parse_status_frames,
)


class McuBridgeNode(Node):
    def __init__(self) -> None:
        super().__init__("mcu_bridge")
        self.declare_parameter("port", "/dev/agv_mcu")
        self.declare_parameter(
            "fallback_ports", ["/dev/ttySTM32"],
        )
        self.declare_parameter("baudrate", 115200)
        self.declare_parameter("status_publish_rate_hz", 1.0)
        self.declare_parameter("door_sequence_delay_ms", 300)
        self.declare_parameter("motor_ids", [1, 2, 3, 4])
        self.declare_parameter("motor_addresses", [1, 2, 3, 4])
        self.declare_parameter(
            "motor_push_directions", ["forward", "forward", "forward", "forward"],
        )
        self.declare_parameter("motor_pulses", [10000, 10000, 10000, 10000])
        self.declare_parameter("motor_speeds", [1200, 1200, 1200, 1200])
        self.declare_parameter("servo_ids", [1, 2, 3, 4, 5, 6, 7, 8])
        self.declare_parameter("servo_bay_ids", [1, 1, 2, 2, 3, 3, 4, 4])
        self.declare_parameter(
            "servo_sides",
            ["left", "right", "left", "right", "left", "right", "left", "right"],
        )
        self.declare_parameter(
            "servo_open_directions",
            ["forward", "forward", "forward", "forward",
             "forward", "forward", "forward", "forward"],
        )
        self.declare_parameter("servo_travels", [300, 300, 300, 300, 300, 300, 300, 300])
        self.declare_parameter("servo_speeds", [800, 800, 800, 800, 800, 800, 800, 800])
        self.declare_parameter("bay_ids", [1, 2, 3, 4])
        self.declare_parameter("bay_motor_ids", [1, 2, 3, 4])
        self.declare_parameter("bay_left_servo_ids", [1, 3, 5, 7])
        self.declare_parameter("bay_right_servo_ids", [2, 4, 6, 8])

        self.port = str(self.get_parameter("port").value)
        try:
            self.fallback_ports = list(self.get_parameter("fallback_ports").value)
        except ParameterUninitializedException:
            self.fallback_ports = []
        self.baudrate = int(self.get_parameter("baudrate").value)
        status_rate = max(0.1, float(self.get_parameter("status_publish_rate_hz").value))
        self.hardware_config = self._read_hardware_config()

        self._serial = None
        self._serial_lock = threading.Lock()
        self._running = True
        self._online = False
        self._battery_percent = 100
        self._estop = False
        self._software_estop = False
        self._hardware_estop = False
        self._tof_front_stop = False
        self._tof_rear_stop = False
        self._tof_stale = True
        self._tof_stale_mask = 0
        self._tof_collision_enabled = bool(
            self.declare_parameter("tof_collision_enabled", True).value
        )
        self._denso_origin_switch_ok = False
        self._denso_homed = False
        self._denso_mode = 0
        self._denso_step = 0
        self._denso_fault_code = 0
        self._denso_tof_mm = 0
        self._denso_active_slot = 0
        self._denso_active_door = 0
        self._denso_position = 0
        self._denso_door_open = False
        self._denso_roller_mask = 0
        self._denso_roller_running = False
        self._denso_queue_depth = 0
        self._denso_active_task_id = 0
        self._denso_xyz_target = [0, 0, 0, 0]
        self._denso_xyz_actual = [0, 0, 0, 0]
        self._denso_xyz_speed = [0, 0, 0, 0]
        self._denso_laser_mm = [0, 0, 0, 0, 0, 0, 0]
        self._denso_laser_present = [False, False, False, False, False, False, False]
        self._denso_fault = False
        self._line_buffer = bytearray()
        self._rpc_condition = threading.Condition()
        self._rpc_responses: list[dict] = []
        self._serial_condition = threading.Condition(self._serial_lock)
        self._rpc_active = False
        self._serial_reader_busy = False

        self._sub_cmd = self.create_subscription(
            McuCommand, "mcu_command", self._on_command, 10
        )
        self._pub_response = self.create_publisher(McuResponse, "mcu_response", 10)
        self._pub_battery = self.create_publisher(BatteryState, "battery_state", 10)
        self._pub_safety = self.create_publisher(SafetyState, "safety_state", 10)
        self._pub_tof = self.create_publisher(TofSafetyState, "tof_safety_state", 10)
        self._pub_denso = self.create_publisher(DensoCabinState, "denso_cabin_state", 10)
        latched_qos = QoSProfile(depth=1)
        latched_qos.reliability = ReliabilityPolicy.RELIABLE
        latched_qos.durability = DurabilityPolicy.TRANSIENT_LOCAL
        self._pub_tof_collision_enabled = self.create_publisher(Bool, "tof_collision_enabled", latched_qos)

        self._srv_estop = self.create_service(
            Trigger, "emergency_stop", self._on_estop)
        self._srv_clear = self.create_service(
            Trigger, "clear_emergency_stop", self._on_clear_estop)
        self._srv_rpc = self.create_service(McuRpc, "mcu_rpc", self._on_mcu_rpc)
        self._srv_tof_collision = self.create_service(SetBool, "set_tof_collision_enabled", self._on_set_tof_collision_enabled)

        self._timer = self.create_timer(1.0 / status_rate, self._publish_status)
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()
        self._publish_tof_collision_enabled()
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
                    skip_read = False
                    with self._serial_lock:
                        if self._serial is not serial_port:
                            break
                        if self._rpc_active:
                            skip_read = True
                        else:
                            self._serial_reader_busy = True
                    if skip_read:
                        time.sleep(0.01)
                        continue
                    try:
                        data = serial_port.read(64)
                    finally:
                        with self._serial_lock:
                            self._serial_reader_busy = False
                            self._serial_condition.notify_all()
                    if data:
                        self._handle_serial_text(data)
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
                    self._rpc_active = False
                    self._serial_reader_busy = False
                    self._serial_condition.notify_all()
                if serial_port is not None:
                    try:
                        serial_port.close()
                    except Exception:
                        pass

    def _handle_serial_text(self, data: bytes) -> None:
        for byte in data:
            if byte in (10, 13):
                if self._line_buffer:
                    self._handle_serial_line(bytes(self._line_buffer))
                    self._line_buffer.clear()
            elif 32 <= byte <= 126:
                if len(self._line_buffer) < 4096:
                    self._line_buffer.append(byte)
                else:
                    self._line_buffer.clear()

    def _handle_serial_line(self, line: bytes) -> None:
        text = line.decode("ascii", errors="ignore").strip()
        if not text.startswith("{"):
            return
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            return
        if not isinstance(payload, dict):
            return
        tof_event = try_parse_tof_event(payload)
        if tof_event is not None:
            self._publish_tof_event(tof_event)
            return
        estop_event = try_parse_estop_event(payload)
        if estop_event is not None:
            self._publish_estop_event(estop_event)
            return
        denso_event = try_parse_denso_status_event(payload)
        if denso_event is not None:
            self._publish_denso_status_event(denso_event)
            return
        if payload.get("type") == "event":
            return
        with self._rpc_condition:
            self._rpc_responses.append(payload)
            self._rpc_condition.notify_all()

    def _publish_tof_event(self, event) -> None:
        self._tof_front_stop = bool(event.front_stop)
        self._tof_rear_stop = bool(event.rear_stop)
        self._tof_stale = bool(event.stale)
        self._tof_stale_mask = int(event.stale_mask)

        msg = TofSafetyState()
        msg.stamp = self.get_clock().now().to_msg()
        msg.enabled = self._tof_collision_enabled
        msg.front_stop = self._tof_front_stop
        msg.rear_stop = self._tof_rear_stop
        msg.stale = self._tof_stale
        msg.stale_mask = self._tof_stale_mask
        msg.front_min_m = self._msg_distance(event.front_min_m)
        msg.rear_min_m = self._msg_distance(event.rear_min_m)
        msg.front_left_m = self._msg_distance(event.front_left_m)
        msg.front_right_m = self._msg_distance(event.front_right_m)
        msg.rear_left_m = self._msg_distance(event.rear_left_m)
        msg.rear_right_m = self._msg_distance(event.rear_right_m)
        msg.level = event.level
        msg.blocked_direction = event.blocked_direction
        self._pub_tof.publish(msg)

    def _publish_estop_event(self, event) -> None:
        was_hardware_estop = self._hardware_estop
        self._hardware_estop = bool(event.active or event.latched)
        self._estop = self._software_estop or self._hardware_estop
        self._publish_status()
        if self._hardware_estop and not was_hardware_estop:
            self.get_logger().warning(
                f"hardware emergency stop latched from {event.source}{event.input_id}"
            )

    def _publish_denso_status_event(self, event) -> None:
        self._denso_origin_switch_ok = bool(event.origin_switch_ok)
        self._denso_homed = bool(getattr(event, "homed", False))
        self._denso_mode = max(0, min(255, int(getattr(event, "mode", 0))))
        self._denso_step = max(0, min(255, int(getattr(event, "step", 0))))
        self._denso_fault_code = max(0, min(255, int(getattr(event, "fault_code", 0))))
        self._denso_tof_mm = max(0, min(65535, int(event.tof_mm)))
        self._denso_active_slot = max(0, min(255, int(event.slot)))
        self._denso_active_door = max(0, min(255, int(getattr(event, "active_door", 0))))
        self._denso_position = max(0, min(255, int(getattr(event, "position", 0))))
        self._denso_door_open = bool(getattr(event, "door_open", False))
        self._denso_roller_mask = max(0, min(255, int(getattr(event, "roller_mask", 0))))
        self._denso_roller_running = bool(event.roller_running)
        self._denso_queue_depth = max(0, min(255, int(getattr(event, "queue_depth", 0))))
        self._denso_active_task_id = max(0, min(4294967295, int(getattr(event, "active_task_id", 0))))
        self._denso_xyz_target = [
            max(-2147483648, min(2147483647, int(v)))
            for v in getattr(event, "xyz_target", (0, 0, 0, 0))
        ][:4]
        self._denso_xyz_actual = [
            max(-2147483648, min(2147483647, int(v)))
            for v in getattr(event, "xyz_actual", (0, 0, 0, 0))
        ][:4]
        self._denso_xyz_speed = [
            max(-2147483648, min(2147483647, int(v)))
            for v in getattr(event, "xyz_speed", (0, 0, 0, 0))
        ][:4]
        self._denso_laser_mm = [
            max(0, min(65535, int(v)))
            for v in getattr(event, "laser_mm", (0, 0, 0, 0, 0, 0, 0))
        ][:7]
        self._denso_laser_present = [
            bool(v) for v in getattr(event, "laser_present", (False, False, False, False, False, False, False))
        ][:7]
        while len(self._denso_xyz_target) < 4:
            self._denso_xyz_target.append(0)
        while len(self._denso_xyz_actual) < 4:
            self._denso_xyz_actual.append(0)
        while len(self._denso_xyz_speed) < 4:
            self._denso_xyz_speed.append(0)
        while len(self._denso_laser_mm) < 7:
            self._denso_laser_mm.append(0)
        while len(self._denso_laser_present) < 7:
            self._denso_laser_present.append(False)
        self._denso_fault = bool(getattr(event, "fault", False))

        msg = DensoCabinState()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.x_home = bool(event.x_home)
        msg.y_home = bool(event.y_home)
        msg.z1_home = bool(event.z1_home)
        msg.z2_home = bool(event.z2_home)
        msg.origin_switch_ok = self._denso_origin_switch_ok
        msg.homed = self._denso_homed
        msg.mode = self._denso_mode
        msg.step = self._denso_step
        msg.fault_code = self._denso_fault_code
        msg.tof_mm = self._denso_tof_mm
        msg.active_slot = self._denso_active_slot
        msg.active_door = self._denso_active_door
        msg.position = self._denso_position
        msg.door_open = self._denso_door_open
        msg.roller_mask = self._denso_roller_mask
        msg.roller_running = self._denso_roller_running
        msg.queue_depth = self._denso_queue_depth
        msg.active_task_id = self._denso_active_task_id
        msg.xyz_target = self._denso_xyz_target
        msg.xyz_actual = self._denso_xyz_actual
        msg.xyz_speed = self._denso_xyz_speed
        msg.laser_mm = self._denso_laser_mm
        msg.laser_present = self._denso_laser_present
        msg.fault = self._denso_fault
        self._pub_denso.publish(msg)

    def _msg_distance(self, value) -> float:
        return 0.0 if value is None else float(value)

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

    def _send_rpc_request(self, frame: bytes, timeout_sec: float) -> dict | None:
        with self._serial_lock:
            serial_port = self._serial
            if serial_port is None:
                return None
            self._rpc_active = True
            original_timeout = getattr(serial_port, "timeout", None)
            try:
                wait_deadline = time.monotonic() + 0.5
                while self._serial_reader_busy:
                    remaining = wait_deadline - time.monotonic()
                    if remaining <= 0:
                        return None
                    self._serial_condition.wait(timeout=remaining)

                self._line_buffer.clear()
                serial_port.reset_input_buffer()
                time.sleep(0.05)
                serial_port.reset_input_buffer()
                serial_port.write(frame)
                serial_port.flush()
                serial_port.timeout = min(0.05, max(0.01, timeout_sec))
                deadline = time.monotonic() + timeout_sec
                while self._running:
                    with self._rpc_condition:
                        if self._rpc_responses:
                            return self._rpc_responses.pop(0)
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return None
                    data = serial_port.read(64)
                    if data:
                        self._handle_serial_text(data)
            except Exception as exc:
                self.get_logger().warning(f"MCU bridge RPC write failed: {exc}")
                try:
                    serial_port.close()
                except Exception:
                    pass
                self._serial = None
                self._online = False
                return None
            finally:
                try:
                    serial_port.timeout = original_timeout
                except Exception:
                    pass
                self._rpc_active = False
                self._serial_condition.notify_all()
        return None

    def _send_steps(self, steps) -> bool:
        for step in steps:
            if not self._send_bytes(step.command):
                return False
            if step.delay_after_ms > 0:
                time.sleep(step.delay_after_ms / 1000.0)
        return True

    def _send_rpc_json(self, payload: dict, timeout_sec: float = 1.0) -> tuple[bool, dict | None, str]:
        line = json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("ascii") + b"\n"
        for _attempt in range(3):
            with self._rpc_condition:
                self._rpc_responses.clear()
            with self._serial_lock:
                serial_available = self._serial is not None
            if not serial_available:
                return False, None, "serial offline"
            response = self._send_rpc_request(line, timeout_sec)
            if response is not None:
                ok = bool(response.get("ok", False))
                detail = str(response.get("detail", "ok" if ok else "failed"))
                return ok, response, detail
        return False, None, "timeout waiting for MCU response"

    def _send_hardware_config_bundle(self, request_payload: dict) -> tuple[bool, dict | None, str]:
        bays = request_payload.get("bays", [])
        if not isinstance(bays, list):
            return False, None, "bays must be an array"

        door_delay_ms = int(request_payload.get("door_delay_ms", 300))
        tof_stop_mm = int(request_payload.get("tof_stop_mm", 450))
        ok, response, detail = self._send_rpc_json({
            "cmd": "rpc",
            "device": "config",
            "op": "set_delay",
            "door_delay_ms": door_delay_ms,
        })
        if not ok:
            return ok, response, f"set_delay failed: {detail}"

        ok, response, detail = self._send_rpc_json({
            "cmd": "rpc",
            "device": "config",
            "op": "set_tof",
            "tof_stop_mm": tof_stop_mm,
        })
        if not ok:
            return ok, response, f"set_tof failed: {detail}"

        for bay in bays:
            if not isinstance(bay, dict):
                return False, None, "bay entry must be an object"
            bay_id = int(bay.get("id", 0))
            line = json.loads(build_rpc_line(
                "config",
                "set_bay",
                bay_id,
                motor_id=int(bay.get("motor_id", 1)),
                motor_dir=int(bay.get("motor_dir", 0)),
                motor_pulses=int(bay.get("motor_pulses", 10000)),
                motor_speed=int(bay.get("motor_speed", 1200)),
                left_servo_id=int(bay.get("left_servo_id", 1)),
                right_servo_id=int(bay.get("right_servo_id", 2)),
                left_open_angle=int(bay.get("left_open_angle", 210)),
                left_close_angle=int(bay.get("left_close_angle", 180)),
                right_open_angle=int(bay.get("right_open_angle", 210)),
                right_close_angle=int(bay.get("right_close_angle", 180)),
                servo_speed=int(bay.get("servo_speed", 800)),
            ).decode("ascii"))
            ok, response, detail = self._send_rpc_json(line)
            if not ok:
                return ok, response, f"set_bay {bay_id} failed: {detail}"

        ok, response, detail = self._send_rpc_json({
            "cmd": "rpc",
            "device": "config",
            "op": "save",
        }, timeout_sec=2.0)
        return ok, response, detail

    def _timeout_for_rpc_payload(self, request_payload: dict) -> float:
        if request_payload.get("device") == "config":
            op = request_payload.get("op")
            if op == "get":
                return 3.0
            if op in {"set", "save", "defaults", "calibrate_slot"}:
                return 5.0
        return 1.0

    def _on_mcu_rpc(self, request, response):
        try:
            request_payload = json.loads(request.request_json)
        except json.JSONDecodeError as exc:
            response.success = False
            response.response_json = ""
            response.detail = f"invalid JSON: {exc}"
            self.get_logger().warning(f"mcu_rpc request invalid JSON: {exc}")
            return response

        request_summary = json.dumps(
            request_payload, separators=(",", ":"), ensure_ascii=True)
        self.get_logger().info(f"mcu_rpc request {request_summary}")

        if (
            request_payload.get("cmd") == "ui_config"
            and request_payload.get("op") == "save_hardware"
        ):
            ok, payload, detail = self._send_hardware_config_bundle(request_payload)
        elif (
            request_payload.get("device") == "config"
            and request_payload.get("op") == "get"
        ):
            ok, payload, detail = self._send_rpc_json(request_payload, timeout_sec=3.0)
        else:
            ok, payload, detail = self._send_rpc_json(
                request_payload,
                timeout_sec=self._timeout_for_rpc_payload(request_payload),
            )

        response.success = ok
        response.response_json = (
            json.dumps(payload, separators=(",", ":"), ensure_ascii=True)
            if payload is not None else ""
        )
        response.detail = detail
        self.get_logger().info(
            f"mcu_rpc response success={ok} detail={detail}")
        return response

    def _on_set_tof_collision_enabled(self, request, response):
        self._tof_collision_enabled = bool(request.data)
        self._publish_tof_collision_enabled()
        self._publish_status()
        response.success = True
        response.message = (
            "tof collision enabled"
            if self._tof_collision_enabled
            else "tof collision disabled"
        )
        return response

    def _read_hardware_config(self):
        return hardware_config_from_parameter_values(
            door_sequence_delay_ms=int(
                self.get_parameter("door_sequence_delay_ms").value),
            motor_ids=list(self.get_parameter("motor_ids").value),
            motor_addresses=list(self.get_parameter("motor_addresses").value),
            motor_push_directions=list(
                self.get_parameter("motor_push_directions").value),
            motor_pulses=list(self.get_parameter("motor_pulses").value),
            motor_speeds=list(self.get_parameter("motor_speeds").value),
            servo_ids=list(self.get_parameter("servo_ids").value),
            servo_bay_ids=list(self.get_parameter("servo_bay_ids").value),
            servo_sides=list(self.get_parameter("servo_sides").value),
            servo_open_directions=list(
                self.get_parameter("servo_open_directions").value),
            servo_travels=list(self.get_parameter("servo_travels").value),
            servo_speeds=list(self.get_parameter("servo_speeds").value),
            bay_ids=list(self.get_parameter("bay_ids").value),
            bay_motor_ids=list(self.get_parameter("bay_motor_ids").value),
            bay_left_servo_ids=list(self.get_parameter("bay_left_servo_ids").value),
            bay_right_servo_ids=list(self.get_parameter("bay_right_servo_ids").value),
        )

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
                rpc_payload = None
                try:
                    parsed_payload = json.loads(payload.decode("utf-8").strip())
                    if isinstance(parsed_payload, dict) and parsed_payload.get("cmd") == "rpc":
                        rpc_payload = parsed_payload
                except (UnicodeDecodeError, json.JSONDecodeError):
                    pass

                if rpc_payload is not None:
                    ok, _payload, detail = self._send_rpc_json(rpc_payload)
                else:
                    ok = self._send_bytes(payload)
                    detail = "raw bytes queued" if ok else "serial offline"
        else:
            try:
                steps = build_command_steps(
                    int(msg.command), int(msg.param_int), self.hardware_config)
                ok = self._send_steps(steps)
                detail = (
                    f"queued {len(steps)} AMKN JSON command(s)"
                    if ok else "serial offline"
                )
            except ValueError as exc:
                detail = str(exc)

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
        self._software_estop = True
        self._estop = True
        self._send_steps(build_command_steps(CMD_RESET, 0, self.hardware_config))
        self._publish_status()
        response.success = True
        response.message = "emergency stop latched"
        self.get_logger().warning("EMERGENCY STOP latched")
        return response

    def _on_clear_estop(self, _request, response):
        if self._hardware_estop:
            ok, _payload, detail = self._send_rpc_json({
                "cmd": "rpc",
                "device": "estop",
                "op": "clear",
            })
            if not ok:
                response.success = False
                response.message = f"hardware emergency stop still active: {detail}"
                return response
            self._hardware_estop = False
        else:
            self._send_rpc_json({
                "cmd": "rpc",
                "device": "estop",
                "op": "clear",
            }, timeout_sec=0.3)

        self._software_estop = False
        self._estop = self._hardware_estop
        self._publish_status()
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

    def _publish_tof_collision_enabled(self) -> None:
        msg = Bool()
        msg.data = bool(self._tof_collision_enabled)
        self._pub_tof_collision_enabled.publish(msg)

    def _publish_status(self) -> None:
        self._publish_battery_now()
        tof_blocked = self._tof_collision_enabled and (
            self._tof_front_stop or self._tof_rear_stop
        )
        safety = SafetyState()
        safety.stamp = self.get_clock().now().to_msg()
        safety.emergency_stop = self._estop
        safety.bumper = tof_blocked
        safety.charge_dock_detected = False
        safety.io_bitmap = 0
        if self._online:
            safety.io_bitmap |= 0x01
        if self._tof_collision_enabled:
            if self._tof_front_stop:
                safety.io_bitmap |= 0x10
            if self._tof_rear_stop:
                safety.io_bitmap |= 0x20
            if self._tof_stale:
                safety.io_bitmap |= 0x40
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
