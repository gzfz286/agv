from pathlib import Path


LOWER = Path("E:\\\u9879\u76ee\\\u7535\u88c5\u9879\u76ee\\\u4e0b\u4f4d\u673a")


def read(path: str) -> str:
    return (LOWER / path).read_text(encoding="gb18030", errors="ignore")


def function_body(text: str, name: str) -> str:
    start = text.index(f"static void {name}")
    next_func = text.find("\nstatic ", start + 1)
    if next_func == -1:
        next_func = text.find("\nvoid ", start + 1)
    return text[start:next_func]


def test_protocol_dispatches_new_denso_devices():
    text = read("source/protocol.c")
    for device in [
        'strcmp(cmd->device, "door")',
        'strcmp(cmd->device, "xyz")',
        'strcmp(cmd->device, "slot")',
        'strcmp(cmd->device, "io")',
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


def test_io_rpc_can_diagnose_direction_do_outputs_without_start_outputs():
    source = read("source/protocol.c")
    body = function_body(source, "Protocol_HandleIoRpc")

    assert 'strcmp(cmd->op, "set_do") == 0' in body
    assert 'strcmp(cmd->op, "read_do") == 0' in body
    assert "Protocol_DensoDirectionDoId" in body
    assert "DO_Write((INT8U)(do_id - 1), cmd->value != 0 ? 1U : 0U);" in body
    assert "DO_MulRead(DO_GROUP1_ID)" in body
    assert 'Protocol_SendAck(0, "io", cmd->op, "only direction DO9-DO16 writable");' in body
    assert 'strcmp(cmd->device, "io") == 0' in source


def test_denso_slot_and_config_fields_stay_wide_until_validation():
    header = read("source/protocol.h")
    for field in [
        "INT32S id_value;",
        "INT32S slot;",
        "INT32S speed_mv;",
        "INT32S bldc_speed_mv;",
        "INT32S tof_present_mm;",
        "INT32S tof_full_mm;",
        "INT32S tof_clear_mm;",
        "INT32S stable_samples;",
    ]:
        assert field in header

    source = read("source/protocol.c")
    assert 'cmd->id_value = Json_GetIntDefault(json, "id", 0);' in source
    assert 'cmd->slot = Json_GetIntDefault(json, "slot", 0);' in source
    assert 'cmd->stable_samples = Json_GetIntDefault(json, "stable_samples", -1);' in source
    assert "return cmd->id_value;" in source


def test_slot_roll_validates_before_speed_or_run_and_stops_on_failures():
    body = function_body(read("source/protocol.c"), "Protocol_HandleSlotRpc")

    invalid = body.index('Protocol_SendAck(0, "slot", cmd->op, "invalid slot");')
    speed = body.index("DensoCabin_SetCommonSpeedMv")
    run = body.index("DensoCabin_RunRollers")
    assert invalid < speed < run
    assert "slot < 1 || slot > DENSO_SLOT_COUNT" in body

    before_invalid_ack = body[:invalid]
    assert "DensoCabin_StopAllRollers();" in before_invalid_ack

    run_failed = body.index('Protocol_SendAck(0, "slot", cmd->op, "failed");')
    before_failed_ack = body[:run_failed]
    assert "DensoCabin_StopAllRollers();" in before_failed_ack
    assert 'Protocol_SendAck(1, "slot", cmd->op, "queued");' in body


def test_slot_stop_validates_and_fails_invalid_slot_before_stopping_one_slot():
    body = function_body(read("source/protocol.c"), "Protocol_HandleSlotRpc")
    stop_branch = body[body.index('strcmp(cmd->op, "stop") == 0'):]

    invalid = stop_branch.index('Protocol_SendAck(0, "slot", "stop", "invalid slot");')
    stop_one = stop_branch.index("DensoCabin_StopRollers((INT8U)slot);")
    queued = stop_branch.index('Protocol_SendAck(1, "slot", "stop", "queued");')

    assert "slot < 1 || slot > DENSO_SLOT_COUNT" in stop_branch[:invalid]
    assert "DensoCabin_StopAllRollers();" in stop_branch[:invalid]
    assert invalid < stop_one < queued


def test_unimplemented_door_xyz_sensor_do_not_ack_queued_success():
    source = read("source/protocol.c")
    for name, device in [
        ("Protocol_HandleDoorRpc", "door"),
        ("Protocol_HandleXyzRpc", "xyz"),
        ("Protocol_HandleSensorRpc", "sensor"),
    ]:
        body = function_body(source, name)
        assert 'Protocol_SendAck(0, "' + device + '", cmd->op, "not implemented");' in body
        assert 'Protocol_SendAck(1, "' + device + '", cmd->op, "queued");' not in body
