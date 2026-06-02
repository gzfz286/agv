import json
import sys
from pathlib import Path

import pytest


SERVICE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(SERVICE_ROOT))

from app.adapters.skygrid_cabinet import (  # noqa: E402
    COMMAND_TOPIC,
    EVENTS_TOPIC,
    SkyGridProtocolError,
    build_package_arrived_ack,
    build_package_load_robot_event,
    build_robot_arrived_ack,
    parse_skygrid_message,
    topic_for,
)


def _payload(method: str, data: dict, *, device_id: str = "08447089") -> str:
    return json.dumps(
        {
            "@context": {
                "description": "无人机控制命令",
                "standard": "MQTT协议预定义消息类型",
                "version": "1.0",
            },
            "content": {
                "bid": "bid-1",
                "tid": "tid-1",
                "device_id": device_id,
                "method": method,
                "data": data,
                "timestamp": "2024-05-22T12:00:00.0Z",
            },
        },
        ensure_ascii=False,
    )


def test_topic_for_builds_skygrid_topics():
    assert topic_for("08447089", COMMAND_TOPIC) == "connector/robot/skygrid2/08447089/command"
    assert topic_for("08447089", EVENTS_TOPIC) == "connector/robot/skygrid2/08447089/events"


def test_parse_robot_arrived_command_keeps_identifiers_and_data():
    msg = parse_skygrid_message(
        "connector/robot/skygrid2/08447089/command",
        _payload("robot_arrived", {"code": 2341, "grid": 102, "order_no": "ord-1"}),
        expected_device_id="08447089",
    )

    assert msg.channel == "command"
    assert msg.method == "robot_arrived"
    assert msg.device_id == "08447089"
    assert msg.bid == "bid-1"
    assert msg.tid == "tid-1"
    assert msg.data == {"code": 2341, "grid": 102, "order_no": "ord-1"}


def test_parse_package_arrived_event_accepts_documented_fields():
    msg = parse_skygrid_message(
        "connector/robot/skygrid2/08447089/events",
        _payload("package_arrived", {"code": 2341, "grid": 102, "address_code": "JIAXINLIANGYI"}),
        expected_device_id="08447089",
    )

    assert msg.channel == "events"
    assert msg.method == "package_arrived"
    assert msg.data["address_code"] == "JIAXINLIANGYI"


def test_parse_rejects_wrong_topic_device_or_invalid_method_payload():
    with pytest.raises(SkyGridProtocolError, match="device_id mismatch"):
        parse_skygrid_message(
            "connector/robot/skygrid2/08447089/command",
            _payload("robot_arrived", {"code": 1, "grid": 1, "order_no": "o"}, device_id="other"),
            expected_device_id="08447089",
        )

    with pytest.raises(SkyGridProtocolError, match="missing data.order_no"):
        parse_skygrid_message(
            "connector/robot/skygrid2/08447089/command",
            _payload("robot_arrived", {"code": 1, "grid": 1}),
        )


def test_build_robot_arrived_ack_matches_command_ack_shape():
    topic, payload = build_robot_arrived_ack(
        device_id="08447089",
        bid="bid-1",
        tid="tid-1",
        code=0,
        msg="successed",
        timestamp="2024-05-22T12:00:00.0Z",
    )
    body = json.loads(payload)

    assert topic == "connector/robot/skygrid2/08447089/command_ack"
    assert body["content"]["method"] == "robot_arrived"
    assert body["content"]["device_id"] == "08447089"
    assert body["content"]["data"] == {"code": 0, "msg": "successed"}


def test_build_package_arrived_ack_echoes_event_identity():
    topic, payload = build_package_arrived_ack(
        device_id="08447089",
        bid="bid-1",
        tid="tid-1",
        timestamp="2024-05-22T12:00:00.0Z",
    )
    body = json.loads(payload)

    assert topic == "connector/robot/skygrid2/08447089/events_ack"
    assert body["content"]["method"] == "package_arrived"
    assert body["content"]["bid"] == "bid-1"
    assert body["content"]["data"] == {}


def test_build_package_load_robot_event_reports_order_result():
    topic, payload = build_package_load_robot_event(
        device_id="08447089",
        order_no="ord-1",
        success=True,
        bid="bid-2",
        tid="tid-2",
        timestamp="2025-09-16T16:35:23Z",
    )
    body = json.loads(payload)

    assert topic == "connector/robot/skygrid2/08447089/events"
    assert body["content"]["method"] == "package_load_robot"
    assert body["content"]["data"] == {"order_no": "ord-1", "status": 1}


def test_skygrid_protocol_is_not_kept_in_agv_src_package():
    assert not (REPO_ROOT / "src" / "agv_integration" / "agv_integration" / "skygrid_mqtt_protocol.py").exists()
