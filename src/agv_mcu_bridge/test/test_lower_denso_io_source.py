from pathlib import Path
import xml.etree.ElementTree as ET

LOWER = Path(r"E:\项目\电装项目\下位机")


def read(path: str) -> str:
    return (LOWER / path).read_text(encoding="gb18030", errors="ignore")


def keil_file_paths(path: Path) -> set[tuple[str, str]]:
    project = path.read_text(encoding="utf-8", errors="ignore")
    root = ET.fromstring(project)
    files = set()
    for node in root.findall(".//File"):
        name = node.findtext("FileName") or ""
        file_path = node.findtext("FilePath") or ""
        files.add((name, file_path.replace("/", "\\")))
    return files


def test_denso_cabin_sources_exist_and_are_in_keil_project():
    assert (LOWER / "source" / "denso_cabin.h").exists()
    assert (LOWER / "source" / "denso_cabin.c").exists()
    expected = ("denso_cabin.c", r"..\..\source\denso_cabin.c")
    for project_path in [
        LOWER / "AMKN8638.uvprojx",
        LOWER / "targets" / "AMKN8638" / "AMKN8638.uvprojx",
    ]:
        assert expected in keil_file_paths(project_path)


def test_denso_io_map_uses_specified_do_din_and_dac():
    text = read("source/denso_cabin.c")
    for token in [
        "DENSO_SLOT_COUNT 7",
        "DENSO_ROLLER_COUNT 8",
        "DO1",
        "DO8",
        "DO9",
        "DO16",
        "DIN1",
        "DIN4",
        "DENSO_BLDC_SPEED_DAC_CH 1",
    ]:
        assert token in text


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
