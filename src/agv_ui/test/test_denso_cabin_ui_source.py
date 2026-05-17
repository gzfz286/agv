from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SETTINGS = ROOT / "src/agv_ui/src/pages/SettingsPage.cpp"
MANUAL = ROOT / "src/agv_ui/src/pages/ManualPage.cpp"
BRIDGE_H = ROOT / "src/agv_ui/include/agv_ui/RosBridge.h"
BRIDGE_CPP = ROOT / "src/agv_ui/src/RosBridge.cpp"


def test_settings_page_uses_denso_cabin_labels_and_rpc_fields():
    text = SETTINGS.read_text(encoding="utf-8", errors="ignore")
    for token in [
        "电装箱体配置",
        "RS485_1",
        "RS485_2",
        "上门地址",
        "下门地址",
        "公共无刷速度",
        "TOF完全到位",
        "X原点",
        "Z2原点",
        "bldc_speed_mv",
        "tof_full_mm",
    ]:
        assert token in text


def test_ros_bridge_has_denso_rpc_helpers():
    header = BRIDGE_H.read_text(encoding="utf-8", errors="ignore")
    source = BRIDGE_CPP.read_text(encoding="utf-8", errors="ignore")
    assert "sendDensoRpc" in header
    assert "sendDensoRpc" in source
    assert "requestMcuRpc" in source
    assert "sequence" in source
    assert "slot" in source


def test_denso_rpc_helper_preserves_reserved_fields_after_params_merge():
    source = BRIDGE_CPP.read_text(encoding="utf-8", errors="ignore")
    helper = source[source.index("void RosBridge::sendDensoRpc"):]
    params_merge = helper.index("for (auto it = params.begin()")
    cmd_write = helper.index('body["cmd"] = "rpc";')
    device_write = helper.index('body["device"] = device;')
    op_write = helper.index('body["op"] = op;')
    assert params_merge < cmd_write < device_write < op_write
    assert 'body["id"] = id;' in helper


def test_settings_page_guards_pending_mcu_rpc_action_and_clears_on_response():
    header_text = BRIDGE_H.parent.joinpath("pages/SettingsPage.h").read_text(
        encoding="utf-8", errors="ignore")
    source = SETTINGS.read_text(encoding="utf-8", errors="ignore")
    assert "bool beginMcuRpcAction(const QString& action);" in header_text
    assert "bool SettingsPage::beginMcuRpcAction" in source
    assert "pending_rpc_action_.isEmpty()" in source
    assert "pending_rpc_action_.clear();" in source
    assert "const QString action = pending_rpc_action_;" in source
    for action in [
        'beginMcuRpcAction("get")',
        'beginMcuRpcAction("save_denso_config")',
        'beginMcuRpcAction("defaults")',
        'beginMcuRpcAction("reset")',
        'beginMcuRpcAction("tof_snapshot")',
    ]:
        assert action in source
