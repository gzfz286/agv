from pathlib import Path
import xml.etree.ElementTree as ET


LOWER = Path(r"E:\项目\电装项目\下位机")


def read(path: str) -> str:
    return (LOWER / path).read_text(encoding="gb18030", errors="ignore")


def keil_file_entries(path: Path) -> list[tuple[str, str]]:
    project = path.read_text(encoding="utf-8", errors="ignore")
    root = ET.fromstring(project)
    files = []
    for node in root.findall(".//File"):
        name = node.findtext("FileName") or ""
        file_path = node.findtext("FilePath") or ""
        files.append((name, file_path.replace("/", "\\")))
    return files


def keil_file_paths(path: Path) -> set[tuple[str, str]]:
    return set(keil_file_entries(path))


def test_denso_cabin_sources_exist_and_are_in_keil_project():
    assert (LOWER / "source" / "denso_cabin.h").exists()
    assert (LOWER / "source" / "denso_cabin.c").exists()
    expected = ("denso_cabin.c", r"..\..\source\denso_cabin.c")
    for project_path in [
        LOWER / "AMKN8638.uvprojx",
        LOWER / "targets" / "AMKN8638" / "AMKN8638.uvprojx",
    ]:
        assert expected in keil_file_paths(project_path)
        assert keil_file_entries(project_path).count(expected) == 1


def test_denso_io_map_uses_six_slots_plus_platform_roller():
    header = read("source/denso_cabin.h")
    source = read("source/denso_cabin.c")

    for token in [
        "DENSO_SLOT_COUNT 6",
        "DENSO_ROLLER_COUNT 7",
        "DO1_ID",
        "DO7_ID",
        "DO9_ID",
        "DO15_ID",
        "DIN1",
        "DIN4",
        "DAC1_ID",
    ]:
        assert token in header or token in source


def test_denso_roller_start_and_direction_outputs_fit_do1_to_do16():
    text = read("source/denso_cabin.c")
    start_table = text.split("DensoRollerStartDo[DENSO_ROLLER_COUNT]", 1)[1].split("};", 1)[0]
    dir_table = text.split("DensoRollerDirDo[DENSO_ROLLER_COUNT]", 1)[1].split("};", 1)[0]

    for start_do in ["DO1_ID", "DO2_ID", "DO3_ID", "DO4_ID", "DO5_ID", "DO6_ID", "DO7_ID"]:
        assert start_do in start_table
    for direction_do in ["DO9_ID", "DO10_ID", "DO11_ID", "DO12_ID", "DO13_ID", "DO14_ID", "DO15_ID"]:
        assert direction_do in dir_table
    for unavailable_do in ["DO17_ID", "DO18_ID", "DO19_ID", "DO20_ID", "DO21_ID", "DO22_ID", "DO23_ID"]:
        assert unavailable_do not in start_table
    assert "DO8_ID" not in start_table
    assert "DO16_ID" not in dir_table


def test_denso_platform_and_slot3_roller_outputs_match_field_wiring():
    text = read("source/denso_cabin.c")
    start_table = text.split("DensoRollerStartDo[DENSO_ROLLER_COUNT]", 1)[1].split("};", 1)[0]
    dir_table = text.split("DensoRollerDirDo[DENSO_ROLLER_COUNT]", 1)[1].split("};", 1)[0]

    assert "#define DENSO_PLATFORM_ROLLER_INDEX 6U" in text
    assert "#define DENSO_SLOT_TO_ROLLER(slot) ((INT8U)((slot) - 1U))" in text
    assert "DO1_ID, DO2_ID, DO7_ID, DO4_ID, DO5_ID, DO6_ID, DO3_ID" in start_table
    assert "DO9_ID, DO10_ID, DO11_ID, DO12_ID, DO13_ID, DO14_ID, DO15_ID" in dir_table


def test_denso_roller_start_outputs_are_low_active_and_power_up_stopped():
    source = read("source/denso_cabin.c")
    io_config = read("targets/AMKN8638/config/AMKN8638_IOConfig.h")

    set_start_body = source.split("static void DensoCabin_SetRollerStart", 1)[1].split(
        "static void DensoCabin_SetRollerDir", 1)[0]
    assert "DO_Write(DensoRollerStartDo[roller], on ? 0U : 1U);" in set_start_body
    for channel in range(1, 8):
        assert f"#define DO{channel}_INIT_VAL  1" in io_config


def test_denso_stop_all_clears_all_roller_starts_before_direction_changes():
    text = read("source/denso_cabin.c")
    assert "DensoCabin_StopAllRollers" in text
    stop_idx = text.index("DensoCabin_StopAllRollers")
    assert text.index("DensoCabin_SetRollerDir", stop_idx) > stop_idx
    assert text.count("DensoCabin_SetRollerStart") >= 7


def test_denso_config_is_persisted_in_uservars():
    header = read("source/UserVars.h")
    config = read("source/configpara.h")
    denso = read("source/denso_cabin.c")
    assert "DensoCabinConfig_t" in header
    assert "DensoCabinConfig_t DensoCabin" in config
    assert "pConfigPara->User.DensoCabin" in denso


def test_denso_config_has_flash_runtime_sync_api():
    header = read("source/denso_cabin.h")
    source = read("source/denso_cabin.c")
    assert "DensoCabin_LoadConfig" in header
    assert "DensoCabin_SaveConfig" in header
    assert "DensoCabin_LoadConfig" in source
    assert "DensoCabin_SaveConfig" in source


def test_denso_init_loads_persisted_config_without_resetting_defaults():
    source = read("source/denso_cabin.c")
    init_body = source.split("void DensoCabin_Init(void)", 1)[1].split("void DensoCabin_SetHardwareEnabled", 1)[0]
    assert "DensoCabin_SetDefaults()" not in init_body
    assert "pConfigPara->User.DensoCabin" in init_body
    assert "DensoCabin_LoadConfig" in init_body


def test_denso_common_speed_clamps_saved_runtime_config():
    source = read("source/denso_cabin.c")
    body = source.split("void DensoCabin_SetCommonSpeedMv", 1)[1].split("INT8U DensoCabin_RunPlatformRoller", 1)[0]
    assert "if (mv > 10000U)" in body
    assert "mv = 10000U" in body
    assert body.index("mv = 10000U") < body.index("denso_cabin_cfg.bldc_speed_mv = mv")
    assert body.index("denso_cabin_cfg.bldc_speed_mv = mv") < body.index("DensoCabin_WriteSpeedDac(mv)")


def test_platform_roll_rpc_uses_same_in_out_direction_parser_as_slot_roll():
    protocol = read("source/protocol.c")

    helper = protocol.split("static INT8U Protocol_DensoRollForward", 1)[1].split(
        "static void Protocol_HandleSlotRpc", 1
    )[0]
    assert 'strcmp(cmd->direction, "reverse") == 0' in helper
    assert 'strcmp(cmd->direction, "out") == 0' in helper

    slot_handler = protocol.split("static void Protocol_HandleSlotRpc", 1)[1].split(
        "static void Protocol_HandleElectricLatchRpc", 1
    )[0]
    assert "INT8U forward = Protocol_DensoRollForward(cmd);" in slot_handler
    assert "DensoCabin_RunPlatformRoller(forward)" in slot_handler


def test_io_rpc_can_diagnose_direction_do_outputs_without_start_outputs():
    protocol = read("source/protocol.c")

    helper = protocol.split("static INT8U Protocol_DensoDirectionDoId", 1)[1].split(
        "static void Protocol_HandleIoRpc", 1
    )[0]
    assert "(cmd->id_value < 9) || (cmd->id_value > 16)" in helper

    handler = protocol.split("static void Protocol_HandleIoRpc", 1)[1].split(
        "static void Protocol_HandleElectricLatchRpc", 1
    )[0]
    assert 'strcmp(cmd->op, "set_do") == 0' in handler
    assert 'strcmp(cmd->op, "read_do") == 0' in handler
    assert "Protocol_DensoDirectionDoId(cmd)" in handler
    assert "DO_Write((INT8U)(do_id - 1), cmd->value != 0 ? 1U : 0U);" in handler
    assert "DO_MulRead(DO_GROUP1_ID)" in handler
    assert 'Protocol_SendAck(0, "io", cmd->op, "only direction DO9-DO16 writable");' in handler
    assert 'strcmp(cmd->device, "io") == 0' in protocol


def test_denso_headers_do_not_create_uservars_include_cycle():
    denso_header = read("source/denso_cabin.h")
    uservars_header = read("source/UserVars.h")
    config_header = read("source/configpara.h")
    assert '#include "UserVars.h"' not in denso_header
    assert '#include "UserVars.h"' not in config_header
    assert '#include "configpara.h"' in uservars_header


def test_denso_runtime_is_initialized_from_user_app_after_config_restore():
    source = read("source/user_app.c")
    assert '#include "denso_cabin.h"' in source
    init_body = source.split("void User_MainAppInit(void)", 1)[1].split("/*******************************************************************************", 1)[0]
    assert "Protocol_Init();" in init_body
    assert "HardEStop_Init();" in init_body
    assert "TofSafety_Init();" in init_body
    assert "DensoCabin_Init();" in init_body
    assert init_body.index("TofSafety_Init();") < init_body.index("DensoCabin_Init();")


def test_denso_runtime_is_polled_from_10ms_user_app_path():
    source = read("source/user_app.c")
    app_body = source.split("void User_MainApp(void)", 1)[1]
    assert "DensoCabin_Poll10ms();" in app_body
    assert app_body.index("HardEStop_Process();") < app_body.index("DensoCabin_Poll10ms();")
