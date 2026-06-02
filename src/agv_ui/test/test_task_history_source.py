from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_task_history_jsonl_contract_is_present():
    header = read("src/agv_ui/include/agv_ui/TaskHistory.h")
    source = read("src/agv_ui/src/TaskHistory.cpp")
    cmake = read("src/agv_ui/CMakeLists.txt")

    for token in (
        "struct TaskHistoryRecord",
        "appendTaskHistory",
        "readTaskHistory",
        "defaultTaskHistoryDir",
        "emergency_stop",
    ):
        assert token in header

    for token in (
        "QJsonDocument",
        "task_history_",
        ".jsonl",
        "started_at",
        "cancelled",
    ):
        assert token in source

    assert "src/TaskHistory.cpp" in cmake
    assert "test_task_history" in cmake


def test_task_history_gtest_documents_newest_first_behavior():
    test_source = read("src/agv_ui/test/test_task_history.cpp")

    assert "AppendsAndReadsNewestFirst" in test_source
    assert "delivery_1" in test_source
    assert "cruise_1" in test_source
    assert "rows[0].task_id" in test_source
