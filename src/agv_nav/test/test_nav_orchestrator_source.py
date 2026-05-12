from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "agv_nav" / "nav_orchestrator_node.py"


def test_nav2_launch_does_not_pass_malformed_empty_map_argument():
    text = SOURCE.read_text(encoding="utf-8")

    assert '"map:="' not in text


def test_nav2_launch_explicitly_autostarts_lifecycle_nodes():
    text = SOURCE.read_text(encoding="utf-8")

    assert '"autostart:=true"' in text


def test_start_navigation_waits_for_navigate_to_pose_action_server():
    text = SOURCE.read_text(encoding="utf-8")

    assert "def _wait_for_navigate_to_pose_action_server" in text
    assert "ActionClient(self, NavigateToPose, \"navigate_to_pose\")" in text
    assert "if not self._wait_for_navigate_to_pose_action_server" in text
    assert "count_subscribers(\"goal_pose\")" not in text
    assert "navigation stack ready" in text


def test_stop_navigation_cleans_up_orphaned_nav2_processes():
    text = SOURCE.read_text(encoding="utf-8")

    assert "def _kill_orphan_nav2_processes" in text
    assert "nav2_lifecycle_manager" in text
    assert "bt_navigator" in text
    assert "self._kill_orphan_nav2_processes()" in text
