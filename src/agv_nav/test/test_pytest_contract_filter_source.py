from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
PYTEST_INI = ROOT / "pytest.ini"
CONFTEST = ROOT / "conftest.py"


def test_default_pytest_configuration_marks_external_contract_tests():
    pytest_ini = PYTEST_INI.read_text(encoding="utf-8")
    conftest = CONFTEST.read_text(encoding="utf-8")

    assert "external_lower" in pytest_ini
    assert "legacy_contract" in pytest_ini
    assert "AGV_RUN_EXTERNAL_CONTRACTS" in conftest
    assert "test_lower_" in conftest
    assert "test_denso_cabin_ui_source.py" in conftest
    assert "test_mcu_settings_source.py" in conftest
