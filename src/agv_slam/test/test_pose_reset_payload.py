import re
import sys
import types


rclpy = types.ModuleType("rclpy")
rclpy.executors = types.ModuleType("rclpy.executors")
rclpy.executors.ExternalShutdownException = RuntimeError
rclpy.node = types.ModuleType("rclpy.node")
rclpy.node.Node = object
std_srvs = types.ModuleType("std_srvs")
std_srvs.srv = types.ModuleType("std_srvs.srv")
std_srvs.srv.Trigger = object
agv_msgs = types.ModuleType("agv_msgs")
agv_msgs.msg = types.ModuleType("agv_msgs.msg")
agv_msgs.srv = types.ModuleType("agv_msgs.srv")
agv_msgs.msg.TaskStatus = types.SimpleNamespace(
    STATE_IDLE=0,
    STATE_RUNNING=1,
    STATE_PAUSED=2,
)
agv_msgs.srv.LoadMap = object
agv_msgs.srv.SaveMap = object

sys.modules.setdefault("rclpy", rclpy)
sys.modules.setdefault("rclpy.executors", rclpy.executors)
sys.modules.setdefault("rclpy.node", rclpy.node)
sys.modules.setdefault("std_srvs", std_srvs)
sys.modules.setdefault("std_srvs.srv", std_srvs.srv)
sys.modules.setdefault("agv_msgs", agv_msgs)
sys.modules.setdefault("agv_msgs.msg", agv_msgs.msg)
sys.modules.setdefault("agv_msgs.srv", agv_msgs.srv)

from agv_slam.slam_orchestrator_node import _zero_pose_payload
from agv_slam.slam_orchestrator_node import _slam_toolbox_argv


def test_zero_pose_payload_sets_ekf_to_odom_origin():
    payload = _zero_pose_payload()

    assert "frame_id: 'odom'" in payload
    assert "position: {x: 0.0, y: 0.0, z: 0.0}" in payload
    assert "orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0}" in payload

    match = re.search(r"covariance: \[(.*?)\]", payload)
    assert match is not None
    covariance = [float(item.strip()) for item in match.group(1).split(",")]
    assert len(covariance) == 36
    assert covariance[0] > 0.0
    assert covariance[7] > 0.0
    assert covariance[35] > 0.0


def test_slam_toolbox_argv_prefers_direct_executable(tmp_path):
    prefix = tmp_path / "ros"
    exe = prefix / "lib" / "slam_toolbox" / "async_slam_toolbox_node"
    exe.parent.mkdir(parents=True)
    exe.write_text("#!/bin/sh\n", encoding="utf-8")

    argv = _slam_toolbox_argv(
        "async_slam_toolbox_node",
        "/tmp/slam.yaml",
        ros_prefix=prefix,
    )

    assert argv[:4] == [
        str(exe),
        "--ros-args",
        "--params-file",
        "/tmp/slam.yaml",
    ]


def test_slam_toolbox_argv_falls_back_to_ros2_run(tmp_path):
    argv = _slam_toolbox_argv(
        "async_slam_toolbox_node",
        "/tmp/slam.yaml",
        ros_prefix=tmp_path / "missing",
    )

    assert argv[:7] == [
        "ros2",
        "run",
        "slam_toolbox",
        "async_slam_toolbox_node",
        "--ros-args",
        "--params-file",
        "/tmp/slam.yaml",
    ]
