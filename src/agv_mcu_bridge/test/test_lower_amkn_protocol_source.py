from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
LOWER = (
    ROOT.parent
    / "下位机(FreeRTOS)"
    / "AMKNxxxx_FreeRTOS_V1.31.01_20251119"
    / "AMKNxxxx_FreeRTOS_V1.31.01_20251119"
)
PROTOCOL_C = LOWER / "source" / "protocol.c"
PROTOCOL_H = LOWER / "source" / "protocol.h"


def test_lower_protocol_declares_extensible_rpc_fields():
    text = PROTOCOL_H.read_text(encoding="utf-8", errors="ignore")

    assert "#define PROTOCOL_BUF_SIZE 512" in text
    assert "char device[16]" in text
    assert "char op[24]" in text
    assert "left_open_angle" in text
    assert "right_close_angle" in text
    assert "door_delay_ms" in text
    assert "tof_stop_mm" in text


def test_lower_protocol_persists_hardware_config_to_w25qxx_flash():
    text = PROTOCOL_C.read_text(encoding="utf-8", errors="ignore")

    assert "AGV_HW_CFG_MAGIC" in text
    assert "AgvHardwareConfig_t" in text
    assert "AgvCfg_Load" in text
    assert "AgvCfg_Save" in text
    assert "W25QXX_Read" in text
    assert "W25QXX_Write" in text
    assert "CMD_W25QXX_SECTOR_ERASE" in text
    assert "AgvHardwareConfigV1_t" in text
    assert "AgvCfg_IsValidV1" in text
    assert "AgvCfg_MigrateV1" in text


def test_lower_protocol_handles_bay_config_and_future_rpc_envelope():
    text = PROTOCOL_C.read_text(encoding="utf-8", errors="ignore")

    assert "Protocol_HandleRpc" in text
    assert "Protocol_HandleBayRpc" in text
    assert "Protocol_HandleConfigRpc" in text
    assert '"device"' in text
    assert '"op"' in text
    assert '"set_bay"' in text
    assert '"set_tof"' in text
    assert '"tof_stop_mm"' in text
    assert '"defaults"' in text
    assert '"system"' in text


def test_lower_protocol_handles_tof_snapshot_rpc():
    text = PROTOCOL_C.read_text(encoding="utf-8", errors="ignore")

    assert "Protocol_HandleTofRpc" in text
    assert "TofSafety_SendSnapshot();" in text
    assert '"tof"' in text
    assert '"snapshot"' in text
