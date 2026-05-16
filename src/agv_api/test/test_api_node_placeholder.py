import pytest

import agv_api.api_node as api_node


def test_api_node_placeholder_exposes_main_and_points_to_task_6():
    assert hasattr(api_node, "main")

    with pytest.raises(SystemExit) as err:
        api_node.main()

    message = str(err.value)
    assert "not implemented yet" in message
    assert "Task 6" in message
