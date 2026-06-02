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
USER_APP = LOWER / "source" / "user_app.c"
PROTOCOL_C = LOWER / "source" / "protocol.c"
PROTOCOL_H = LOWER / "source" / "protocol.h"
ESTOP_C = LOWER / "source" / "hard_estop.c"
ESTOP_H = LOWER / "source" / "hard_estop.h"


def test_lower_hardware_estop_has_configurable_fail_safe_di():
    text = CONFIG_H.read_text(encoding="utf-8", errors="ignore")

    assert "#define HARD_ESTOP_EN" in text
    assert "#define HARD_ESTOP_EN           0" in text
    assert "#define HARD_ESTOP_DI_ID       DI1_ID" in text
    assert "#define HARD_ESTOP_ACTIVE_LEVEL 0" in text
    assert "#define HARD_ESTOP_REPORT_T_MS" in text


def test_lower_hardware_estop_module_is_compiled_and_polled_fast():
    project = PROJECT.read_text(encoding="utf-8", errors="ignore")
    app = USER_APP.read_text(encoding="utf-8", errors="ignore")

    assert "<FileName>hard_estop.c</FileName>" in project
    assert "<FileName>hard_estop.h</FileName>" in project
    assert '#include "hard_estop.h"' in app
    assert "HardEStop_Init();" in app
    assert "HardEStop_Process();" in app
    assert "pVars->SysTimer.T10msFlag" in app.split("HardEStop_Process();", 1)[0]


def test_lower_hardware_estop_latches_stops_and_reports_event():
    source = ESTOP_C.read_text(encoding="utf-8", errors="ignore")
    header = ESTOP_H.read_text(encoding="utf-8", errors="ignore")

    assert "DI_Read(HARD_ESTOP_DI_ID)" in source
    assert "HardEStop_IsLatched" in source
    assert "HardEStop_Clear" in source
    assert "Protocol_EStopAll();" in source
    assert '\\"device\\":\\"estop\\"' in source
    assert '\\"event\\":\\"hardware\\"' in source
    assert 'source\\":\\"di' in source
    assert "INT8U HardEStop_IsLatched(void);" in header
    assert "INT8U HardEStop_Clear(void);" in header


def test_lower_protocol_blocks_motion_while_hardware_estop_latched():
    source = PROTOCOL_C.read_text(encoding="utf-8", errors="ignore")
    header = PROTOCOL_H.read_text(encoding="utf-8", errors="ignore")

    assert "void Protocol_EStopAll(void);" in header
    assert "HardEStop_IsLatched()" in source
    assert "Protocol_EStopAll" in source
    assert "Motor_Stop" in source.split("void Protocol_EStopAll(void)", 1)[1]
    assert '"estop"' in source
    assert '"clear"' in source
    assert "hard estop latched" in source
