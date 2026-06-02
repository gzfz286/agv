from pathlib import Path


PKG = Path(__file__).resolve().parents[1]
SETUP = PKG / "setup.py"
LAUNCH = PKG / "launch" / "nav.launch.py"
CONFIG = PKG / "config" / "phone_remote.yaml"
NODE = PKG / "agv_nav" / "phone_remote_node.py"


def test_phone_remote_node_is_registered_launched_and_configured():
    setup = SETUP.read_text(encoding="utf-8")
    launch = LAUNCH.read_text(encoding="utf-8")
    config = CONFIG.read_text(encoding="utf-8")

    assert "phone_remote_node = agv_nav.phone_remote_node:main" in setup
    assert "executable='phone_remote_node'" in launch
    assert "phone_remote.yaml" in launch
    assert "enabled: false" in config
    assert "port: 8088" in config
    assert "command_timeout_s: 0.50" in config
    assert "max_linear_mps: 0.12" in config


def test_phone_remote_node_serves_web_page_and_publishes_into_safety_chain():
    text = NODE.read_text(encoding="utf-8")

    assert "ThreadingHTTPServer" in text
    assert "set_phone_remote_enabled" in text
    assert "phone_remote/enabled" in text
    assert "phone_remote/status" in text
    assert "cmd_vel_nav" in text
    assert "evaluate_phone_remote" in text
    assert "pointerdown" in text
    assert "/api/cmd" in text
    assert "/api/stop" in text
