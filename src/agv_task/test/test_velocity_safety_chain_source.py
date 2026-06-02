from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
TASK_MANAGER = ROOT / "src" / "agv_task" / "src" / "task_manager.cpp"
DISPATCHER = ROOT / "src" / "agv_task" / "src" / "action_dispatcher.cpp"


def test_task_manager_final_yaw_uses_navigation_safety_chain_entrypoint():
    source = TASK_MANAGER.read_text(encoding="utf-8")

    assert 'create_publisher<geometry_msgs::msg::Twist>("cmd_vel_nav", 10)' in source
    assert 'create_publisher<geometry_msgs::msg::Twist>("cmd_vel", 10)' not in source


def test_no_task_motion_producer_writes_final_cmd_vel_directly():
    task_manager = TASK_MANAGER.read_text(encoding="utf-8")
    dispatcher = DISPATCHER.read_text(encoding="utf-8")

    assert 'create_publisher<geometry_msgs::msg::Twist>("cmd_vel", 10)' not in task_manager
    assert 'create_publisher<geometry_msgs::msg::Twist>("cmd_vel", 10)' not in dispatcher
