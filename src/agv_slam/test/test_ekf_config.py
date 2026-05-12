from pathlib import Path
import re


CONFIG = Path(__file__).parents[1] / "config" / "ekf.yaml"


def _bool_list(name: str) -> list[bool]:
    text = CONFIG.read_text(encoding="utf-8")
    match = re.search(rf"^\s*{re.escape(name)}:\s*\[(.*?)\]", text, re.MULTILINE | re.DOTALL)
    assert match is not None, f"{name} missing from {CONFIG}"
    result = []
    for token in re.findall(r"\b(?:true|false)\b", match.group(1)):
        result.append(token == "true")
    return result


def _bool_value(name: str) -> bool:
    text = CONFIG.read_text(encoding="utf-8")
    match = re.search(rf"^\s*{re.escape(name)}:\s*(true|false)\b", text, re.MULTILINE)
    assert match is not None, f"{name} missing from {CONFIG}"
    return match.group(1) == "true"


def test_ekf_fuses_wheel_odom_and_relative_imu_yaw():
    text = CONFIG.read_text(encoding="utf-8")
    odom_config = _bool_list("odom0_config")
    imu_config = _bool_list("imu0_config")

    assert "odom0: /odom/wheel" in text
    assert odom_config == [
        False, False, False,
        False, False, False,
        True, False, False,
        False, False, True,
        False, False, False,
    ]

    assert "imu0: /imu/data" in text
    assert imu_config == [
        False, False, False,
        False, False, True,
        False, False, False,
        False, False, True,
        False, False, False,
    ]
    assert _bool_value("imu0_differential") is False
    assert _bool_value("imu0_relative") is True
