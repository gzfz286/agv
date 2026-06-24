from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "agv_slam" / "slam_orchestrator_node.py"


def test_load_map_is_rejected_while_task_is_active():
    text = SOURCE.read_text(encoding="utf-8")

    assert "from agv_msgs.msg import TaskStatus" in text
    assert 'self.create_subscription(TaskStatus, "task_status"' in text
    assert "self._task_state = TaskStatus.STATE_IDLE" in text
    assert "def _task_is_active" in text

    load_map_body = text.split("def _on_load_map", 1)[1].split(
        "\n    # ---------- Process management", 1
    )[0]
    assert "if self._task_is_active()" in load_map_body
    assert "navigation task active; skip load_map" in load_map_body
    assert load_map_body.index("if self._task_is_active()") < load_map_body.index(
        "self._kill_running"
    )


def test_load_map_is_idempotent_for_current_localization_map():
    text = SOURCE.read_text(encoding="utf-8")

    assert "self._loaded_map_base" in text
    assert "from tf2_ros import Buffer, TransformException, TransformListener" in text
    assert "self._tf_buffer = Buffer()" in text
    assert "self._tf_listener = TransformListener(self._tf_buffer, self)" in text

    load_map_body = text.split("def _on_load_map", 1)[1].split(
        "\n    # ---------- Process management", 1
    )[0]
    assert "_is_current_localization_map(path)" in load_map_body
    assert "already loaded" in load_map_body
    assert load_map_body.index("_is_current_localization_map(path)") < load_map_body.index(
        "self._kill_running"
    )
    assert load_map_body.index("_is_current_localization_map(path)") < load_map_body.index(
        "navigation task active; skip load_map"
    )

    current_map_body = text.split("def _is_current_localization_map", 1)[1].split(
        "\n    def _static_map_files_exist", 1
    )[0]
    assert "self._localization_tf_available()" in current_map_body
    assert "def _localization_tf_available" in text
    assert "lookup_transform(\"map\", \"base_link\", rclpy.time.Time())" in text


def test_load_map_force_reload_skips_current_map_short_circuit():
    srv = (SOURCE.parents[2] / "agv_msgs" / "srv" / "LoadMap.srv").read_text(
        encoding="utf-8"
    )
    text = SOURCE.read_text(encoding="utf-8")

    assert "bool force_reload" in srv
    load_map_body = text.split("def _on_load_map", 1)[1].split(
        "\n    # ---------- Process management", 1
    )[0]
    assert "force_reload = bool(getattr(request, \"force_reload\", False))" in load_map_body
    assert "if not force_reload and self._is_current_localization_map(path):" in load_map_body
    assert load_map_body.index("if not force_reload") < load_map_body.index(
        "self._kill_running"
    )


def test_save_map_success_requires_static_and_posegraph_files():
    text = SOURCE.read_text(encoding="utf-8")

    assert "def _static_map_files_exist" in text
    assert "def _posegraph_files_exist" in text
    assert "def _save_static_map_via_cli" in text
    assert "map_saver_cli" in text
    assert "map_subscribe_transient_local:=true" in text

    save_body = text.split("def _on_save_map", 1)[1].split(
        "\n    def _on_load_map", 1
    )[0]

    assert "ok_pgm = self._call_service_subprocess" in save_body
    assert "ok_pgm = ok_pgm and self._static_map_files_exist(target_base)" in save_body
    assert "if not ok_pgm:" in save_body
    assert "self._save_static_map_via_cli(target_base)" in save_body
    assert "ok_pose = ok_pose and self._posegraph_files_exist(target_base)" in save_body
    assert "response.success = success" in save_body
