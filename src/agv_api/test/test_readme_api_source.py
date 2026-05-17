from pathlib import Path


def test_readme_documents_v1_4_api_and_denso_lower_isolation():
    root = Path(__file__).resolve().parents[3]
    text = (root / "README.md").read_text(encoding="utf-8")
    assert "AGV 控制系统 API V1.4" in text
    assert "/api/v1/agv/tasks" in text
    assert "door/slot/xyz" in text
    assert "API/status foundation" in text
    assert "第 8 个虚拟禁用仓" in text
    assert "targetCabin" in text
    assert "sourceCabin" in text
    assert "E:\\项目\\电装项目\\下位机" in text
    assert "不要修改原地产项目" in text
