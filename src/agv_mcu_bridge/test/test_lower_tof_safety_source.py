from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
LOWER = (
    ROOT.parent
    / "下位机(FreeRTOS)"
    / "AMKNxxxx_FreeRTOS_V1.31.01_20251119"
    / "AMKNxxxx_FreeRTOS_V1.31.01_20251119"
)
CONFIG_H = LOWER / "targets" / "AMKN8638" / "config" / "AMKN8638_Config.h"
PROJECT = LOWER / "targets" / "AMKN8638" / "AMKN8638.uvprojx"
USER_CANAPP = LOWER / "source" / "user_canapp.c"
USER_APP = LOWER / "source" / "user_app.c"
PROTOCOL_H = LOWER / "source" / "protocol.h"
TOF_C = LOWER / "source" / "tof_safety.c"
TOF_H = LOWER / "source" / "tof_safety.h"


def test_lower_can1_is_standard_1mbps_for_tofsense_m():
    text = CONFIG_H.read_text(encoding="utf-8", errors="ignore")

    assert "#define CAN1_IDE         CAN_STD_ID" in text
    assert "#define CAN1_BAUD" in text
    assert "1000000" in text


def test_lower_tof_safety_module_is_compiled_and_called():
    project = PROJECT.read_text(encoding="utf-8", errors="ignore")
    canapp = USER_CANAPP.read_text(encoding="utf-8", errors="ignore")
    app = USER_APP.read_text(encoding="utf-8", errors="ignore")
    proto_h = PROTOCOL_H.read_text(encoding="utf-8", errors="ignore")

    assert "<FileName>tof_safety.c</FileName>" in project
    assert "<FileName>tof_safety.h</FileName>" in project
    assert '#include "tof_safety.h"' in canapp
    assert "TofSafety_OnCan(&pRxMsg[i]);" in canapp
    assert "TofSafety_Init();" in app
    assert "TofSafety_Process();" in app
    assert "void Protocol_SendLine(const char *s);" in proto_h


def test_lower_tof_parser_understands_tofsense_can_frame0():
    text = TOF_C.read_text(encoding="utf-8", errors="ignore")
    header = TOF_H.read_text(encoding="utf-8", errors="ignore")

    assert "#define TOF_CAN_BASE_ID 0x200" in text
    assert "TOF_FRONT_LEFT_ID" in text
    assert "TOF_FRONT_RIGHT_ID" in text
    assert "TOF_REAR_LEFT_ID" in text
    assert "TOF_REAR_RIGHT_ID" in text
    assert "dis_status" in text
    assert "signal_strength" in text
    assert "index" in text
    assert "front_min_mm" in text
    assert "rear_min_mm" in text
    assert "stale_mask" in text
    assert "Protocol_SendLine" in text
    assert "Protocol_GetTofStopMm" in text
    assert "TofSafety_SendSnapshot" in text
    assert "tof_snapshot" in text
    assert "void TofSafety_OnCan(const CAN_RX_MSG *msg);" in header
    assert "void TofSafety_SendSnapshot(void);" in header
