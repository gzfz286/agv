from pathlib import Path


LOWER = Path(r"E:\项目\电装项目\下位机")


def read(path: str) -> str:
    return (LOWER / path).read_text(encoding="gb18030", errors="ignore")


def test_protocol_dispatches_new_denso_devices():
    text = read("source/protocol.c")
    for device in [
        'strcmp(cmd->device, "door")',
        'strcmp(cmd->device, "xyz")',
        'strcmp(cmd->device, "slot")',
        'strcmp(cmd->device, "sensor")',
        'strcmp(cmd->device, "sequence")',
    ]:
        assert device in text


def test_protocol_parses_denso_fields():
    text = read("source/protocol.c")
    for field in [
        '"slot"',
        '"direction"',
        '"speed_mv"',
        '"bldc_speed_mv"',
        '"tof_full_mm"',
        '"stable_samples"',
    ]:
        assert field in text


def test_denso_rpc_handlers_stop_all_on_fault_paths():
    text = read("source/protocol.c")
    assert "DensoCabin_StopAllRollers()" in text
    assert "Protocol_HandleSequenceRpc" in text
    assert "Protocol_HandleSlotRpc" in text
