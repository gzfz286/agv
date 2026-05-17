from pathlib import Path

LOWER = Path(r"E:\项目\电装项目\下位机")


def read(path: str) -> str:
    return (LOWER / path).read_text(encoding="gb18030", errors="ignore")


def test_denso_cabin_sources_exist_and_are_in_keil_project():
    assert (LOWER / "source" / "denso_cabin.h").exists()
    assert (LOWER / "source" / "denso_cabin.c").exists()
    project = (LOWER / "AMKN8638.uvprojx").read_text(encoding="utf-8", errors="ignore")
    assert "denso_cabin.c" in project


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
