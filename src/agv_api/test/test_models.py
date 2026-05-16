from agv_api.models import ok_response, error_response


def test_ok_response_shape_has_v1_4_fields():
    payload = ok_response({"taskId": "TASK_1"}, "任务创建成功", now="2026-04-11T10:30:00Z")
    assert payload == {
        "ok": True,
        "data": {"taskId": "TASK_1"},
        "message": "任务创建成功",
        "timestamp": "2026-04-11T10:30:00Z",
    }


def test_error_response_shape_has_v1_4_fields():
    payload = error_response("AGV_BUSY", "AGV 正在执行其他任务", now="2026-04-11T10:30:00Z")
    assert payload == {
        "ok": False,
        "errorCode": "AGV_BUSY",
        "errorMsg": "AGV 正在执行其他任务",
        "timestamp": "2026-04-11T10:30:00Z",
    }
