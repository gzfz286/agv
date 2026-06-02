from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_hold_button_accepts_touch_events_for_manual_jog_buttons():
    header = read("src/agv_ui/include/agv_ui/widgets/HoldButton.h")
    source = read("src/agv_ui/src/widgets/HoldButton.cpp")

    assert "bool event(QEvent* event) override;" in header
    assert "void beginHold();" in header
    assert "void endHold();" in header
    assert "setAttribute(Qt::WA_AcceptTouchEvents, true)" in source
    assert "QEvent::TouchBegin" in source
    assert "QEvent::TouchUpdate" in source
    assert "QEvent::TouchEnd" in source
    assert "QEvent::TouchCancel" in source
    assert "emit pressed();" in source
    assert "emit released();" in source
