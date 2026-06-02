from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_wait_confirm_uses_paused_state_and_continue_service():
    action_msg = read("src/agv_msgs/msg/Action.msg")
    task_manager = read("src/agv_task/src/task_manager.cpp")
    dispatcher_h = read("src/agv_task/include/agv_task/action_dispatcher.h")
    dispatcher_cpp = read("src/agv_task/src/action_dispatcher.cpp")

    assert "TYPE_WAIT_CONFIRM" in action_msg
    assert "continue_task" in task_manager
    assert "STATE_PAUSED" in task_manager
    assert "confirmWait" in dispatcher_h
    assert "waitingForConfirm" in dispatcher_h
    assert "TYPE_WAIT_CONFIRM" in dispatcher_cpp
