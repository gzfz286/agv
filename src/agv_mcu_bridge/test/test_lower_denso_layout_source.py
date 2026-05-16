from pathlib import Path


DENSO_LOWER = Path(r"E:\项目\电装项目\下位机")
REAL_ESTATE_LOWER = Path(r"E:\项目\地产机器人\下位机(FreeRTOS)")


def test_denso_lower_project_has_full_sdk_roots():
    assert (DENSO_LOWER / "source").exists()
    assert (DENSO_LOWER / "libapp").exists()
    assert (DENSO_LOWER / "FreeRTOS").exists()
    assert (DENSO_LOWER / "targets" / "AMKN8638" / "AMKN8638.uvprojx").exists()


def test_denso_uvprojx_does_not_reference_real_estate_path():
    project = DENSO_LOWER / "targets" / "AMKN8638" / "AMKN8638.uvprojx"
    text = project.read_text(encoding="utf-8", errors="ignore")
    assert str(REAL_ESTATE_LOWER) not in text
    assert "地产机器人" not in text


def test_denso_target_paths_resolve_inside_denso_lower_tree():
    project = DENSO_LOWER / "targets" / "AMKN8638" / "AMKN8638.uvprojx"
    text = project.read_text(encoding="utf-8", errors="ignore")
    assert r"..\..\source\protocol.c" in text
    resolved = (project.parent / r"..\..\source\protocol.c").resolve()
    assert str(resolved).startswith(str(DENSO_LOWER.resolve()))
