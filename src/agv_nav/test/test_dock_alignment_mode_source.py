from pathlib import Path


PKG = Path(__file__).resolve().parents[1]
ROOT = PKG.parents[1]
SETUP = PKG / "setup.py"
LAUNCH = PKG / "launch" / "nav.launch.py"
CONFIG = PKG / "config" / "dock_alignment_mode.yaml"
NODE = PKG / "agv_nav" / "dock_alignment_mode_node.py"
MSGS = ROOT / "src" / "agv_msgs"


def test_dock_alignment_mode_service_contract_is_declared():
    cmake = (MSGS / "CMakeLists.txt").read_text(encoding="utf-8")
    srv = MSGS / "srv" / "SetDockAlignmentMode.srv"

    assert "srv/SetDockAlignmentMode.srv" in cmake
    text = srv.read_text(encoding="utf-8")
    assert "string mode" in text
    assert "bool success" in text
    assert "string message" in text


def test_dock_alignment_mode_node_is_registered_launched_and_configured():
    setup = SETUP.read_text(encoding="utf-8")
    launch = LAUNCH.read_text(encoding="utf-8")
    config = CONFIG.read_text(encoding="utf-8")

    assert "dock_alignment_mode_node = agv_nav.dock_alignment_mode_node:main" in setup
    assert "executable='dock_alignment_mode_node'" in launch
    assert "dock_alignment_mode.yaml" in launch
    assert "mode: \"hybrid\"" in config


def test_dock_alignment_mode_node_publishes_state_and_serves_mode_changes():
    text = NODE.read_text(encoding="utf-8")

    assert "SetDockAlignmentMode" in text
    assert "set_dock_alignment_mode" in text
    assert "dock_alignment/mode" in text
    assert "dock_alignment/status" in text
    assert "TRANSIENT_LOCAL" in text
    assert "select_mode" in text
