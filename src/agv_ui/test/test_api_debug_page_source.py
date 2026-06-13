from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_api_debug_page_uses_qt_network_and_safe_defaults():
    header = read("src/agv_ui/include/agv_ui/pages/ApiDebugPage.h")
    source = read("src/agv_ui/src/pages/ApiDebugPage.cpp")

    assert "class QNetworkAccessManager;" in header
    assert "QNetworkAccessManager* network_" in header
    assert "QVector<Preset> presets_" in header
    assert "#include <QNetworkAccessManager>" in source
    assert "#include <QNetworkReply>" in source
    assert "#include <QNetworkRequest>" in source
    assert 'base_url_edit_->setText(QString::fromUtf8("http://127.0.0.1:8080"))' in source
    assert 'token_edit_->setText(QString::fromUtf8("dev-token"))' in source


def test_api_debug_page_has_v14_endpoint_presets():
    source = read("src/agv_ui/src/pages/ApiDebugPage.cpp")

    for token in (
        'addPreset("GET", "/api/v1/agv/fleet/status"',
        'addPreset("GET", "/api/v1/agv/vehicles/AGV-01/status"',
        'addPreset("GET", "/api/v1/agv/map"',
        'addPreset("GET", "/api/v1/agv/map/dock-points"',
        'addPreset("POST", "/api/v1/agv/tasks"',
        'addPreset("POST", "/api/v1/agv/task/pause"',
        'addPreset("POST", "/api/v1/agv/task/resume"',
        'addPreset("POST", "/api/v1/agv/task/stop"',
        'addPreset("POST", "/api/v1/agv/vehicles/AGV-01/reset-cargo-state"',
    ):
        assert token in source


def test_api_debug_page_sends_bearer_token_and_json_body():
    source = read("src/agv_ui/src/pages/ApiDebugPage.cpp")

    assert 'request.setRawHeader("Authorization", auth.toUtf8())' in source
    assert 'request.setHeader(QNetworkRequest::ContentTypeHeader, "application/json")' in source
    assert "network_->get(request)" in source
    assert "network_->post(request, body)" in source


def test_api_debug_page_confirms_write_operations():
    source = read("src/agv_ui/src/pages/ApiDebugPage.cpp")

    assert "bool ApiDebugPage::requiresConfirmation" in source
    assert 'method.toUpper() == "POST"' in source
    assert "ConfirmDialog::ask" in source
    assert "return;" in source.split("ConfirmDialog::ask", 1)[1]


def test_api_debug_page_formats_response_and_status():
    header = read("src/agv_ui/include/agv_ui/pages/ApiDebugPage.h")
    source = read("src/agv_ui/src/pages/ApiDebugPage.cpp")

    assert "void onReplyFinished" in header
    assert "reply->attribute(QNetworkRequest::HttpStatusCodeAttribute)" in source
    assert "QJsonDocument::fromJson" in source
    assert "QJsonDocument::Indented" in source
    assert "response_view_->setPlainText" in source
    assert "status_label_->setText" in source
