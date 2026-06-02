from __future__ import annotations

import os
from pathlib import Path

import pytest


EXTERNAL_LOWER_PREFIXES = (
    "test_lower_",
)
LEGACY_CONTRACT_FILES = {
    "test_denso_cabin_ui_source.py",
    "test_mcu_settings_source.py",
}


def pytest_collection_modifyitems(config, items):
    if os.environ.get("AGV_RUN_EXTERNAL_CONTRACTS") == "1":
        return

    skip_external = pytest.mark.skip(
        reason="external lower-computer contract test; set AGV_RUN_EXTERNAL_CONTRACTS=1"
    )
    skip_legacy = pytest.mark.skip(
        reason="legacy UI/hardware source contract; set AGV_RUN_EXTERNAL_CONTRACTS=1"
    )
    for item in items:
        name = Path(str(item.fspath)).name
        if any(name.startswith(prefix) for prefix in EXTERNAL_LOWER_PREFIXES):
            item.add_marker(pytest.mark.external_lower)
            item.add_marker(skip_external)
        elif name in LEGACY_CONTRACT_FILES:
            item.add_marker(pytest.mark.legacy_contract)
            item.add_marker(skip_legacy)
