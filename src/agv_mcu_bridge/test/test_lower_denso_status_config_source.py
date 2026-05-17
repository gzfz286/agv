from pathlib import Path


LOWER = Path(r"E:\项目\电装项目\下位机")


def read(path: str) -> str:
    return (LOWER / path).read_text(encoding="gb18030", errors="ignore")


def c_strings(text: str) -> str:
    return text.replace('\\"', '"')


def block_after(text: str, marker: str) -> str:
    start = text.index(marker)
    next_func = len(text)
    for token in ["\nstatic ", "\nvoid ", "\nINT8U "]:
        pos = text.find(token, start + 1)
        if pos != -1:
            next_func = min(next_func, pos)
    return text[start:next_func]


def test_denso_status_event_function_exists_and_sends_bridge_contract_keys():
    header = read("source/denso_cabin.h")
    source = read("source/denso_cabin.c")

    assert "void DensoCabin_SendStatusEvent(void);" in header

    body = c_strings(block_after(source, "DensoCabin_SendStatusEvent"))
    for token in [
        'Protocol_SendLine',
        '"type":"event"',
        '"device":"denso"',
        '"event":"status"',
        '"x_home"',
        '"y_home"',
        '"z1_home"',
        '"z2_home"',
        '"tof_mm"',
        '"slot"',
        '"roller_running"',
        '"fault"',
    ]:
        assert token in body


def test_denso_poll_or_rpc_sends_status_event_with_throttle_token():
    source = read("source/denso_cabin.c")
    protocol = read("source/protocol.c")

    assert "DENSO_STATUS_EVENT_INTERVAL_TICKS" in source
    poll = block_after(source, "DensoCabin_Poll10ms")
    assert "DensoCabin_SendStatusEvent();" in poll
    assert "denso_status_event_ticks" in source
    assert "DENSO_STATUS_EVENT_INTERVAL_TICKS" in source
    assert "DensoCabin_SendStatusEvent();" in protocol or source.count("DensoCabin_SendStatusEvent();") > 1


def test_protocol_command_and_parse_include_new_denso_config_fields():
    header = read("source/protocol.h")
    source = read("source/protocol.c")
    for field in [
        "INT32S rs485_drive_uart;",
        "INT32S rs485_tof_uart;",
        "INT32S door_upper_addr;",
        "INT32S door_lower_addr;",
        "INT32S tof_cabin_end_addr;",
        "INT32S home_polarity_mask;",
        "INT32S roller_dir_invert_mask;",
        "INT32S xyz_x_addr;",
        "INT32S xyz_y_addr;",
        "INT32S xyz_z1_addr;",
        "INT32S xyz_z2_addr;",
    ]:
        assert field in header

    for key in [
        "rs485_drive_uart",
        "rs485_tof_uart",
        "door_upper_addr",
        "door_lower_addr",
        "tof_cabin_end_addr",
        "home_polarity_mask",
        "roller_dir_invert_mask",
        "xyz_x_addr",
        "xyz_y_addr",
        "xyz_z1_addr",
        "xyz_z2_addr",
    ]:
        assert f'Json_GetIntDefault(json, "{key}",' in source

    assert "Json_GetIntArray4Default" in source
    assert '"xyz_addr"' in source


def test_config_set_denso_writes_new_runtime_fields_and_persists():
    source = read("source/protocol.c")
    body = block_after(source, "Protocol_HandleConfigSetDenso")

    for token in [
        "denso_cabin_cfg.rs485_drive_uart",
        "denso_cabin_cfg.rs485_tof_uart",
        "denso_cabin_cfg.door_upper_addr",
        "denso_cabin_cfg.door_lower_addr",
        "denso_cabin_cfg.xyz_addr[0]",
        "denso_cabin_cfg.xyz_addr[1]",
        "denso_cabin_cfg.xyz_addr[2]",
        "denso_cabin_cfg.xyz_addr[3]",
        "denso_cabin_cfg.tof_cabin_end_addr",
        "denso_cabin_cfg.home_polarity_mask",
        "denso_cabin_cfg.roller_dir_invert_mask",
        "AgvCfg_ClampU8(cmd->rs485_drive_uart, 1, 5)",
        "AgvCfg_ClampU8(cmd->door_upper_addr, 1, 247)",
        "AgvCfg_ClampU8(cmd->home_polarity_mask, 0, 255)",
        "DensoCabin_SaveConfig(&pConfigPara->User.DensoCabin)",
    ]:
        assert token in body


def test_config_get_outputs_denso_keys_for_settings_page_refill():
    source = read("source/protocol.c")
    body = c_strings(block_after(source, "Protocol_SendConfigJson"))

    for key in [
        "rs485_drive_uart",
        "rs485_tof_uart",
        "door_upper_addr",
        "door_lower_addr",
        "xyz_addr",
        "xyz_x_addr",
        "xyz_y_addr",
        "xyz_z1_addr",
        "xyz_z2_addr",
        "tof_cabin_end_addr",
        "bldc_speed_mv",
        "tof_present_mm",
        "tof_full_mm",
        "tof_clear_mm",
        "stable_samples",
        "home_polarity_mask",
        "roller_dir_invert_mask",
    ]:
        assert f'"{key}"' in body
