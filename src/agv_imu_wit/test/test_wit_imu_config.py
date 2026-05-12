from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / "src" / "agv_imu_wit" / "config" / "wit_imu.yaml"


def _param(text: str, name: str) -> float:
    match = re.search(rf"^\s*{re.escape(name)}:\s*([-+]?[0-9]*\.?[0-9]+)\s*$", text, re.M)
    assert match, f"missing {name}"
    return float(match.group(1))


def test_modbus_gyro_scale_matches_vehicle_imu_range():
    text = CONFIG.read_text(encoding="utf-8")

    assert _param(text, "gyro_dps_full_scale") == 500.0
