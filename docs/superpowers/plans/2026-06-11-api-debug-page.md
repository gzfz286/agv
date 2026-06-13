# API Debug Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Settings tab that lets operators test the AGV V1.4 HTTP API locally on the target machine, while keeping dangerous task-control calls gated behind confirmation.

**Architecture:** Create a focused `ApiDebugPage` Qt widget and add it as a new tab in `SettingsPage`. The page owns its HTTP client, predefined endpoint presets, request/response display, and safety confirmation for write operations. Local PC API debugging remains external with curl/Postman against `http://192.168.4.31:8080`; the target-machine page defaults to `http://127.0.0.1:8080`.

**Tech Stack:** C++17, Qt6 Widgets, Qt6 Network (`QNetworkAccessManager`, `QNetworkRequest`, `QNetworkReply`), Qt JSON (`QJsonDocument`, `QJsonObject`), existing `TouchButton` and `ConfirmDialog`, Python source-contract tests.

---

## Scope

Build only the target-machine Settings tab in this plan. The local PC workflow is documentation and test examples, not a desktop app.

The first version must support:

- Read-only checks: fleet status, vehicle status, map, dock points.
- Write/debug checks: create sample task, pause, resume, stop, reset cargo state.
- Editable base URL and token.
- Request JSON and response JSON display.
- HTTP status, success/failure text, and timestamp.
- Confirmation before every POST that can affect AGV state.

The first version must not:

- Store tokens permanently.
- Replace third-party scheduler integration.
- Auto-run tasks on page open.
- Bypass the existing API bearer-token requirement.

## Files

- Create `src/agv_ui/include/agv_ui/pages/ApiDebugPage.h`
  - Declares the self-contained API debug widget.
- Create `src/agv_ui/src/pages/ApiDebugPage.cpp`
  - Builds the UI, sends HTTP requests, formats responses, owns endpoint presets.
- Modify `src/agv_ui/include/agv_ui/pages/SettingsPage.h`
  - Forward-declare and hold `ApiDebugPage* api_debug_page_`.
- Modify `src/agv_ui/src/pages/SettingsPage.cpp`
  - Include the new header and add an `API调试` tab.
- Modify `src/agv_ui/CMakeLists.txt`
  - Add the new source and header to `SRC` and `HEADERS`.
- Modify `src/agv_ui/test/test_task_ui_source.py`
  - Add source-contract tests for tab registration and safety confirmations.
- Create `src/agv_ui/test/test_api_debug_page_source.py`
  - Add focused source-contract tests for HTTP client setup, endpoint presets, token header, response handling, and write-operation confirmation.
- Modify `docs/integration_gateway_server_report.md` or create `docs/api_debug_workflow.md`
  - Document local PC curl commands and target-machine page usage.

## Task 1: Add Source-Contract Tests For Page Registration

**Files:**
- Modify: `src/agv_ui/test/test_task_ui_source.py`

- [ ] **Step 1: Write the failing Settings tab test**

Add this test near the existing Settings page tests:

```python
def test_settings_has_api_debug_tab():
    cmake = read("src/agv_ui/CMakeLists.txt")
    header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    source = read("src/agv_ui/src/pages/SettingsPage.cpp")

    assert "ApiDebugPage" in header
    assert "api_debug_page_" in header
    assert '#include "agv_ui/pages/ApiDebugPage.h"' in source
    assert "api_debug_page_ = new ApiDebugPage" in source
    assert 'tabs->addTab(api_debug_page_, QString::fromUtf8("API调试"))' in source
    assert "src/pages/ApiDebugPage.cpp" in cmake
    assert "include/agv_ui/pages/ApiDebugPage.h" in cmake
```

- [ ] **Step 2: Verify the test fails**

Run:

```powershell
python -m pytest src\agv_ui\test\test_task_ui_source.py -q -k settings_has_api_debug_tab
```

Expected: FAIL because `ApiDebugPage` does not exist yet.

## Task 2: Add Focused Tests For ApiDebugPage Source

**Files:**
- Create: `src/agv_ui/test/test_api_debug_page_source.py`

- [ ] **Step 1: Write failing tests**

Create the file with:

```python
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_api_debug_page_uses_qt_network_and_safe_defaults():
    header = read("src/agv_ui/include/agv_ui/pages/ApiDebugPage.h")
    source = read("src/agv_ui/src/pages/ApiDebugPage.cpp")

    assert "class QNetworkAccessManager;" in header
    assert "QNetworkAccessManager* network_" in header
    assert '#include <QNetworkAccessManager>' in source
    assert '#include <QNetworkReply>' in source
    assert '#include <QNetworkRequest>' in source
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
```

- [ ] **Step 2: Verify tests fail**

Run:

```powershell
python -m pytest src\agv_ui\test\test_api_debug_page_source.py -q
```

Expected: FAIL because the new page files do not exist.

## Task 3: Create ApiDebugPage Header

**Files:**
- Create: `src/agv_ui/include/agv_ui/pages/ApiDebugPage.h`

- [ ] **Step 1: Add the header**

Create:

```cpp
#pragma once

#include <QWidget>

class QComboBox;
class QLabel;
class QLineEdit;
class QNetworkAccessManager;
class QNetworkReply;
class QPlainTextEdit;
class QString;

namespace agv::ui {
class TouchButton;

class ApiDebugPage : public QWidget {
    Q_OBJECT
public:
    explicit ApiDebugPage(QWidget* parent = nullptr);

private:
    struct Preset {
        QString name;
        QString method;
        QString path;
        QString body;
    };

    void buildUi();
    void addPreset(const QString& method, const QString& path, const QString& name, const QString& body = QString());
    void onPresetChanged(int index);
    void sendSelectedRequest();
    void onReplyFinished(QNetworkReply* reply);
    bool requiresConfirmation(const QString& method, const QString& path) const;
    QString currentUrl() const;
    QString prettyJson(const QByteArray& data) const;
    void setBusy(bool busy);

    QNetworkAccessManager* network_{nullptr};
    QLineEdit* base_url_edit_{nullptr};
    QLineEdit* token_edit_{nullptr};
    QComboBox* preset_combo_{nullptr};
    QLineEdit* method_edit_{nullptr};
    QLineEdit* path_edit_{nullptr};
    QPlainTextEdit* request_view_{nullptr};
    QPlainTextEdit* response_view_{nullptr};
    QLabel* status_label_{nullptr};
    TouchButton* send_btn_{nullptr};
};

} // namespace agv::ui
```

- [ ] **Step 2: Run the focused tests**

Run:

```powershell
python -m pytest src\agv_ui\test\test_api_debug_page_source.py -q
```

Expected: FAIL because the `.cpp` implementation is still missing.

## Task 4: Create ApiDebugPage Implementation

**Files:**
- Create: `src/agv_ui/src/pages/ApiDebugPage.cpp`

- [ ] **Step 1: Implement UI and presets**

Create the page with these implementation details:

```cpp
#include "agv_ui/pages/ApiDebugPage.h"

#include "agv_ui/Theme.h"
#include "agv_ui/widgets/ConfirmDialog.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QComboBox>
#include <QDateTime>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QJsonDocument>
#include <QLabel>
#include <QLineEdit>
#include <QNetworkAccessManager>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPlainTextEdit>
#include <QScrollArea>
#include <QUrl>
#include <QVBoxLayout>

namespace agv::ui {
using namespace theme;

ApiDebugPage::ApiDebugPage(QWidget* parent) : QWidget(parent) {
    network_ = new QNetworkAccessManager(this);
    connect(network_, &QNetworkAccessManager::finished, this, &ApiDebugPage::onReplyFinished);
    buildUi();
}

void ApiDebugPage::buildUi() {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(0, 8, 0, 0);
    root->setSpacing(10);

    auto* formCard = new QFrame;
    formCard->setStyleSheet(qssCard());
    auto* form = new QGridLayout(formCard);
    form->setContentsMargins(12, 10, 12, 10);
    form->setHorizontalSpacing(10);
    form->setVerticalSpacing(8);

    auto* title = new QLabel(QString::fromUtf8("API 调试"));
    title->setFont(fontHeadline());
    form->addWidget(title, 0, 0, 1, 4);

    base_url_edit_ = new QLineEdit;
    base_url_edit_->setText(QString::fromUtf8("http://127.0.0.1:8080"));
    token_edit_ = new QLineEdit;
    token_edit_->setText(QString::fromUtf8("dev-token"));
    token_edit_->setEchoMode(QLineEdit::Password);

    preset_combo_ = new QComboBox;
    method_edit_ = new QLineEdit;
    path_edit_ = new QLineEdit;
    method_edit_->setReadOnly(true);

    form->addWidget(new QLabel(QString::fromUtf8("Base URL")), 1, 0);
    form->addWidget(base_url_edit_, 1, 1);
    form->addWidget(new QLabel(QString::fromUtf8("Token")), 1, 2);
    form->addWidget(token_edit_, 1, 3);
    form->addWidget(new QLabel(QString::fromUtf8("预设接口")), 2, 0);
    form->addWidget(preset_combo_, 2, 1, 1, 3);
    form->addWidget(new QLabel(QString::fromUtf8("方法")), 3, 0);
    form->addWidget(method_edit_, 3, 1);
    form->addWidget(new QLabel(QString::fromUtf8("路径")), 3, 2);
    form->addWidget(path_edit_, 3, 3);

    request_view_ = new QPlainTextEdit;
    request_view_->setPlaceholderText(QString::fromUtf8("GET 请求可留空；POST 请求填写 JSON"));
    request_view_->setMinimumHeight(132);
    response_view_ = new QPlainTextEdit;
    response_view_->setReadOnly(true);
    response_view_->setMinimumHeight(220);

    status_label_ = new QLabel(QString::fromUtf8("未发送请求"));
    status_label_->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    send_btn_ = new TouchButton(QString::fromUtf8("发送"), TouchButton::Primary);
    send_btn_->setMinimumHeight(kButtonHBig);
    send_btn_->setIconText(QString::fromUtf8(">"));

    auto* actionRow = new QHBoxLayout;
    actionRow->addWidget(status_label_, 1);
    actionRow->addWidget(send_btn_);

    root->addWidget(formCard);
    root->addWidget(new QLabel(QString::fromUtf8("请求 JSON")));
    root->addWidget(request_view_);
    root->addLayout(actionRow);
    root->addWidget(new QLabel(QString::fromUtf8("响应")));
    root->addWidget(response_view_, 1);

    addPreset("GET", "/api/v1/agv/fleet/status", QString::fromUtf8("查询车队状态"));
    addPreset("GET", "/api/v1/agv/vehicles/AGV-01/status", QString::fromUtf8("查询车辆状态"));
    addPreset("GET", "/api/v1/agv/map", QString::fromUtf8("查询地图"));
    addPreset("GET", "/api/v1/agv/map/dock-points", QString::fromUtf8("查询点位"));
    addPreset("POST", "/api/v1/agv/tasks", QString::fromUtf8("创建测试任务"), QString::fromUtf8(
        "{\n"
        "  \"taskId\": \"API_TEST_001\",\n"
        "  \"vehicleId\": \"AGV-01\",\n"
        "  \"missionType\": \"MOVE_ONLY\",\n"
        "  \"steps\": [\n"
        "    {\"type\": \"MOVE\", \"target\": \"P_HOME\"}\n"
        "  ]\n"
        "}"));
    addPreset("POST", "/api/v1/agv/task/pause", QString::fromUtf8("暂停任务"), QString::fromUtf8("{\"taskId\":\"API_TEST_001\",\"vehicleId\":\"AGV-01\",\"reason\":\"debug\"}"));
    addPreset("POST", "/api/v1/agv/task/resume", QString::fromUtf8("恢复任务"), QString::fromUtf8("{\"taskId\":\"API_TEST_001\",\"vehicleId\":\"AGV-01\",\"reason\":\"debug\"}"));
    addPreset("POST", "/api/v1/agv/task/stop", QString::fromUtf8("停止任务"), QString::fromUtf8("{\"taskId\":\"API_TEST_001\",\"vehicleId\":\"AGV-01\",\"reason\":\"debug\"}"));
    addPreset("POST", "/api/v1/agv/vehicles/AGV-01/reset-cargo-state", QString::fromUtf8("重置货仓状态"), QString::fromUtf8("{\"vehicleId\":\"AGV-01\",\"operator\":\"debug\"}"));

    connect(preset_combo_, QOverload<int>::of(&QComboBox::currentIndexChanged), this, &ApiDebugPage::onPresetChanged);
    connect(send_btn_, &TouchButton::clicked, this, &ApiDebugPage::sendSelectedRequest);
    onPresetChanged(0);
}
```

- [ ] **Step 2: Implement request logic**

Add the remaining methods:

```cpp
void ApiDebugPage::addPreset(const QString& method, const QString& path, const QString& name, const QString& body) {
    Preset p{name, method, path, body};
    preset_combo_->addItem(QString("%1  %2").arg(method, name), QVariant::fromValue(preset_combo_->count()));
    preset_combo_->setProperty(QString("preset_%1").arg(preset_combo_->count() - 1).toUtf8().constData(),
                               QStringList{p.name, p.method, p.path, p.body});
}

void ApiDebugPage::onPresetChanged(int index) {
    const auto values = preset_combo_->property(QString("preset_%1").arg(index).toUtf8().constData()).toStringList();
    if (values.size() < 4) return;
    method_edit_->setText(values.at(1));
    path_edit_->setText(values.at(2));
    request_view_->setPlainText(values.at(3));
}

QString ApiDebugPage::currentUrl() const {
    QString base = base_url_edit_->text().trimmed();
    while (base.endsWith('/')) base.chop(1);
    QString path = path_edit_->text().trimmed();
    if (!path.startsWith('/')) path.prepend('/');
    return base + path;
}

bool ApiDebugPage::requiresConfirmation(const QString& method, const QString& path) const {
    Q_UNUSED(path);
    return method.toUpper() == "POST";
}

void ApiDebugPage::sendSelectedRequest() {
    const QString method = method_edit_->text().trimmed().toUpper();
    const QString path = path_edit_->text().trimmed();
    if (requiresConfirmation(method, path) &&
        !ConfirmDialog::ask(this, QString::fromUtf8("发送写操作"),
                            QString::fromUtf8("该请求可能改变 AGV 状态，确认发送?"))) {
        return;
    }

    QNetworkRequest request(QUrl(currentUrl()));
    request.setHeader(QNetworkRequest::ContentTypeHeader, "application/json");
    const QString token = token_edit_->text().trimmed();
    if (!token.isEmpty()) {
        const QString auth = QString::fromUtf8("Bearer ") + token;
        request.setRawHeader("Authorization", auth.toUtf8());
    }

    setBusy(true);
    status_label_->setText(QString::fromUtf8("发送中: ") + method + QString::fromUtf8(" ") + path);
    if (method == "GET") {
        network_->get(request);
    } else {
        const QByteArray body = request_view_->toPlainText().toUtf8();
        network_->post(request, body);
    }
}

QString ApiDebugPage::prettyJson(const QByteArray& data) const {
    QJsonParseError error{};
    const auto doc = QJsonDocument::fromJson(data, &error);
    if (error.error == QJsonParseError::NoError && !doc.isNull()) {
        return QString::fromUtf8(doc.toJson(QJsonDocument::Indented));
    }
    return QString::fromUtf8(data);
}

void ApiDebugPage::onReplyFinished(QNetworkReply* reply) {
    const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    const QByteArray body = reply->readAll();
    response_view_->setPlainText(prettyJson(body));
    status_label_->setText(QString::fromUtf8("%1 HTTP %2  %3")
        .arg(QDateTime::currentDateTime().toString("HH:mm:ss"))
        .arg(status)
        .arg(reply->error() == QNetworkReply::NoError ? QString::fromUtf8("完成") : reply->errorString()));
    reply->deleteLater();
    setBusy(false);
}

void ApiDebugPage::setBusy(bool busy) {
    if (send_btn_) send_btn_->setEnabled(!busy);
}
```

If `QVariant::fromValue(Preset)` is desired later, register a metatype. For this first version, string-list properties keep the page simple and avoid metatype setup.

- [ ] **Step 3: Run focused tests**

Run:

```powershell
python -m pytest src\agv_ui\test\test_api_debug_page_source.py -q
```

Expected: PASS for the new page tests after adjusting exact string assertions to the committed code.

## Task 5: Register The Page In Settings And Build

**Files:**
- Modify: `src/agv_ui/include/agv_ui/pages/SettingsPage.h`
- Modify: `src/agv_ui/src/pages/SettingsPage.cpp`
- Modify: `src/agv_ui/CMakeLists.txt`

- [ ] **Step 1: Update SettingsPage header**

Add:

```cpp
class ApiDebugPage;
```

Add private member:

```cpp
ApiDebugPage* api_debug_page_{nullptr};
```

- [ ] **Step 2: Update SettingsPage source**

Add include:

```cpp
#include "agv_ui/pages/ApiDebugPage.h"
```

In the constructor, after `task_editor_` allocation:

```cpp
api_debug_page_ = new ApiDebugPage;
```

Add the tab after the system tab:

```cpp
tabs->addTab(api_debug_page_, QString::fromUtf8("API调试"));
```

- [ ] **Step 3: Update CMake**

Add to `SRC`:

```cmake
    src/pages/ApiDebugPage.cpp
```

Add to `HEADERS`:

```cmake
    include/agv_ui/pages/ApiDebugPage.h
```

- [ ] **Step 4: Run registration test**

Run:

```powershell
python -m pytest src\agv_ui\test\test_task_ui_source.py -q -k settings_has_api_debug_tab
```

Expected: PASS.

## Task 6: Document Local PC And Target-Machine Debug Workflows

**Files:**
- Create: `docs/api_debug_workflow.md`

- [ ] **Step 1: Write workflow document**

Create:

```markdown
# API 调试流程

## 本机模拟第三方调度系统

目标机当前地址：

```powershell
$base = "http://192.168.4.31:8080"
$headers = @{ Authorization = "Bearer dev-token" }
Invoke-RestMethod -Method Get -Uri "$base/api/v1/agv/fleet/status" -Headers $headers
Invoke-RestMethod -Method Get -Uri "$base/api/v1/agv/vehicles/AGV-01/status" -Headers $headers
```

创建测试任务前，确认车辆空闲、点位存在、现场安全。

```powershell
$body = @{
  taskId = "API_TEST_001"
  vehicleId = "AGV-01"
  missionType = "MOVE_ONLY"
  steps = @(@{ type = "MOVE"; target = "P_HOME" })
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Post -Uri "$base/api/v1/agv/tasks" -Headers $headers -ContentType "application/json" -Body $body
```

## 目标机设置页

进入 `设置 -> API调试`，默认地址为 `http://127.0.0.1:8080`。先执行只读接口，确认 API 服务在线；再按需要执行写操作。所有 POST 操作会弹出确认框。

## 判断问题位置

- 本机 curl 不通，目标机页面通：网络或第三方访问路径问题。
- 本机和目标机页面都不通：AGV API 服务或 `agv-stack.service` 问题。
- API 返回成功但车辆不动：任务执行桥接或任务管理链路问题。
```

- [ ] **Step 2: Run a local API smoke test**

Run:

```powershell
curl.exe --noproxy "*" --interface 192.168.4.2 --max-time 3 -H "Authorization: Bearer dev-token" http://192.168.4.31:8080/api/v1/agv/fleet/status
```

Expected: response contains `"ok": true`.

## Task 7: Verify Locally

**Files:**
- All files above.

- [ ] **Step 1: Run focused Python source-contract tests**

Run:

```powershell
python -m pytest src\agv_ui\test\test_api_debug_page_source.py src\agv_ui\test\test_task_ui_source.py -q -k "api_debug or settings_has_api_debug_tab or settings_header_has_always_visible_exit_button"
```

Expected: PASS for selected tests.

- [ ] **Step 2: Build agv_ui locally if ROS/Qt environment is available**

Run on an Ubuntu/ROS environment:

```bash
cd ~/agv_ws
. /opt/ros/humble/setup.bash
colcon build --base-paths src/agv_ui --symlink-install --packages-select agv_ui --event-handlers console_direct+
```

Expected: `Summary: 1 package finished`.

If local Windows cannot build ROS2/Qt, use the target-machine build in Task 8 as the compile verification.

## Task 8: Deploy To Target Machine

**Files:**
- Target: `/home/ok/agv_ws/src/agv_ui/...`

- [ ] **Step 1: Sync changed files**

Run from this workspace:

```powershell
scp src\agv_ui\include\agv_ui\pages\ApiDebugPage.h ok@192.168.4.31:/home/ok/agv_ws/src/agv_ui/include/agv_ui/pages/ApiDebugPage.h
scp src\agv_ui\src\pages\ApiDebugPage.cpp ok@192.168.4.31:/home/ok/agv_ws/src/agv_ui/src/pages/ApiDebugPage.cpp
scp src\agv_ui\include\agv_ui\pages\SettingsPage.h ok@192.168.4.31:/home/ok/agv_ws/src/agv_ui/include/agv_ui/pages/SettingsPage.h
scp src\agv_ui\src\pages\SettingsPage.cpp ok@192.168.4.31:/home/ok/agv_ws/src/agv_ui/src/pages/SettingsPage.cpp
scp src\agv_ui\CMakeLists.txt ok@192.168.4.31:/home/ok/agv_ws/src/agv_ui/CMakeLists.txt
```

Before syncing `SettingsPage.*`, compare target and local versions because the target may lag behind the current workspace. If the target is older, port only the API tab additions onto the target version.

- [ ] **Step 2: Build on target**

Run:

```powershell
ssh ok@192.168.4.31 "cd ~/agv_ws && . /opt/ros/humble/setup.bash && colcon build --base-paths src/agv_ui --symlink-install --packages-select agv_ui --event-handlers console_direct+"
```

Expected: `Summary: 1 package finished`.

- [ ] **Step 3: Restart target service**

Run:

```powershell
ssh -t ok@192.168.4.31 "sudo systemctl restart agv-stack.service"
```

Expected: password prompt, then service restarts.

- [ ] **Step 4: Verify service and API**

Run:

```powershell
ssh ok@192.168.4.31 "systemctl is-active agv-stack.service; journalctl -u agv-stack.service -n 30 --no-pager"
curl.exe --noproxy "*" --interface 192.168.4.2 --max-time 5 -H "Authorization: Bearer dev-token" http://192.168.4.31:8080/api/v1/agv/fleet/status
```

Expected: service is `active`, logs include `agv_ui_node` and `AGV API listening on 0.0.0.0:8080`, API response contains `"ok": true`.

## Self-Review

- Spec coverage: The plan covers local PC API debugging documentation, target Settings API tab, read-only endpoints, write endpoints, token header, JSON request/response display, confirmation for POST calls, local tests, target build, and target restart.
- Placeholder scan: No `TBD`, `TODO`, or unbounded “handle later” items remain.
- Type consistency: `ApiDebugPage`, `api_debug_page_`, `sendSelectedRequest`, `onReplyFinished`, and `requiresConfirmation` are named consistently across tests, header, and implementation tasks.

