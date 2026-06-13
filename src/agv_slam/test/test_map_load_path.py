from pathlib import Path
import sys
import types


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src/agv_slam"))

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

from agv_slam.slam_orchestrator_node import _map_base_path  # noqa: E402


def test_map_load_accepts_all_files_a_user_can_select():
    base = Path("/home/ok/agv_ws/maps/floor1")

    for suffix in ("", ".posegraph", ".data", ".yaml", ".pgm"):
        assert _map_base_path(base.with_suffix(suffix)) == base
