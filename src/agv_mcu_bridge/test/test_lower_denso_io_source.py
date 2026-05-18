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


def test_denso_io_map_uses_specified_do_din_and_dac():
    text = read("source/denso_cabin.c")
    for token in [
        "DENSO_SLOT_COUNT 7",
        "DENSO_ROLLER_COUNT 8",
        "DO17",
        "DO24",
        "DO9",
        "DO16",
        "DIN1",
        "DIN4",
        "DENSO_BLDC_SPEED_DAC_CH 1",
    ]:
        assert token in text


def test_denso_blue_speed_gates_use_8638_relay_outputs():
    text = read("source/denso_cabin.c")
    table = text.split("DensoBlueGateDo[DENSO_ROLLER_COUNT]", 1)[1].split("};", 1)[0]
    for relay_do in ["DO17_ID", "DO18_ID", "DO19_ID", "DO20_ID", "DO21_ID", "DO22_ID", "DO23_ID", "DO24_ID"]:
        assert relay_do in table
    for isolated_do in ["DO1_ID", "DO2_ID", "DO3_ID", "DO4_ID", "DO5_ID", "DO6_ID", "DO7_ID", "DO8_ID"]:
        assert isolated_do not in table
    assert "K1-K8 relay contacts switch BLDC blue speed wires" in text


def test_denso_stop_all_clears_all_blue_gates_before_direction_changes():
    text = read("source/denso_cabin.c")
    assert "DensoCabin_StopAllRollers" in text
    stop_idx = text.index("DensoCabin_StopAllRollers")
    assert text.index("DensoCabin_SetRollerDir", stop_idx) > stop_idx
    assert text.count("DensoCabin_SetBlueGate") >= 8


def test_denso_config_is_persisted_in_uservars():
    header = read("source/UserVars.h")
    source = read("source/UserVars.c")
    assert "DensoCabinConfig_t" in header
    assert "denso_cabin_cfg" in source


def test_denso_config_has_flash_runtime_sync_api():
    header = read("source/denso_cabin.h")
    source = read("source/denso_cabin.c")
    assert "DensoCabin_LoadConfig" in header
    assert "DensoCabin_SaveConfig" in header
    assert "DensoCabin_LoadConfig" in source
    assert "DensoCabin_SaveConfig" in source


def test_denso_init_loads_persisted_config_without_resetting_defaults():
    source = read("source/denso_cabin.c")
    init_body = source.split("void DensoCabin_Init(void)", 1)[1].split("void DensoCabin_Poll10ms", 1)[0]
    assert "DensoCabin_SetDefaults()" not in init_body
    assert "pConfigPara->User.DensoCabin" in init_body
    assert "DensoCabin_LoadConfig" in init_body


def test_denso_common_speed_clamps_saved_runtime_config():
    source = read("source/denso_cabin.c")
    body = source.split("void DensoCabin_SetCommonSpeedMv", 1)[1].split("INT8U DensoCabin_RunRollers", 1)[0]
    assert "if (mv > 10000U)" in body
    assert "mv = 10000U" in body
    assert body.index("mv = 10000U") < body.index("denso_cabin_cfg.bldc_speed_mv = mv")
    assert body.index("denso_cabin_cfg.bldc_speed_mv = mv") < body.index("DensoCabin_WriteSpeedDac(mv)")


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
