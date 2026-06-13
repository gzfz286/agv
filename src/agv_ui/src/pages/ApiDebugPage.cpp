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
#include <QUrl>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

ApiDebugPage::ApiDebugPage(QWidget* parent)
    : QWidget(parent) {
    network_ = new QNetworkAccessManager(this);
    connect(network_, &QNetworkAccessManager::finished,
            this, &ApiDebugPage::onReplyFinished);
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
    title->setStyleSheet(QString("color:%1; background:transparent;").arg(kText.name()));
    form->addWidget(title, 0, 0, 1, 4);

    base_url_edit_ = new QLineEdit;
    base_url_edit_->setText(QString::fromUtf8("http://127.0.0.1:8080"));
    token_edit_ = new QLineEdit;
    token_edit_->setText(QString::fromUtf8("dev-token"));
    token_edit_->setEchoMode(QLineEdit::Password);

    preset_combo_ = new QComboBox;
    method_edit_ = new QLineEdit;
    method_edit_->setReadOnly(true);
    path_edit_ = new QLineEdit;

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
    status_label_->setWordWrap(true);
    status_label_->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    send_btn_ = new TouchButton(QString::fromUtf8("发送"), TouchButton::Primary);
    send_btn_->setIconText(QString::fromUtf8(">"));
    send_btn_->setMinimumHeight(kButtonHBig);
    send_btn_->setMinimumWidth(132);

    auto* actionRow = new QHBoxLayout;
    actionRow->setContentsMargins(0, 0, 0, 0);
    actionRow->addWidget(status_label_, 1);
    actionRow->addWidget(send_btn_);

    auto* requestTitle = new QLabel(QString::fromUtf8("请求 JSON"));
    requestTitle->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;").arg(kText.name()));
    auto* responseTitle = new QLabel(QString::fromUtf8("响应"));
    responseTitle->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;").arg(kText.name()));

    root->addWidget(formCard);
    root->addWidget(requestTitle);
    root->addWidget(request_view_);
    root->addLayout(actionRow);
    root->addWidget(responseTitle);
    root->addWidget(response_view_, 1);

    addPreset("GET", "/api/v1/agv/fleet/status", QString::fromUtf8("查询车队状态"));
    addPreset("GET", "/api/v1/agv/vehicles/AGV-01/status", QString::fromUtf8("查询车辆状态"));
    addPreset("GET", "/api/v1/agv/map", QString::fromUtf8("查询地图"));
    addPreset("GET", "/api/v1/agv/map/dock-points", QString::fromUtf8("查询点位"));
    addPreset("POST", "/api/v1/agv/tasks", QString::fromUtf8("创建测试任务"),
              QString::fromUtf8("{\n"
                                "  \"taskId\": \"API_TEST_001\",\n"
                                "  \"vehicleId\": \"AGV-01\",\n"
                                "  \"missionType\": \"MOVE_ONLY\",\n"
                                "  \"steps\": [\n"
                                "    {\"id\": \"S1\", \"type\": \"MOVE\", \"params\": {\"pointId\": \"home\"}}\n"
                                "  ]\n"
                                "}"));
    addPreset("POST", "/api/v1/agv/task/pause", QString::fromUtf8("暂停任务"),
              QString::fromUtf8("{\"taskId\":\"API_TEST_001\",\"vehicleId\":\"AGV-01\",\"reason\":\"debug\"}"));
    addPreset("POST", "/api/v1/agv/task/resume", QString::fromUtf8("恢复任务"),
              QString::fromUtf8("{\"taskId\":\"API_TEST_001\",\"vehicleId\":\"AGV-01\",\"reason\":\"debug\"}"));
    addPreset("POST", "/api/v1/agv/task/stop", QString::fromUtf8("停止任务"),
              QString::fromUtf8("{\"taskId\":\"API_TEST_001\",\"vehicleId\":\"AGV-01\",\"reason\":\"debug\"}"));
    addPreset("POST", "/api/v1/agv/vehicles/AGV-01/reset-cargo-state", QString::fromUtf8("重置货仓状态"),
              QString::fromUtf8("{\"vehicleId\":\"AGV-01\",\"operator\":\"debug\"}"));

    connect(preset_combo_, QOverload<int>::of(&QComboBox::currentIndexChanged),
            this, &ApiDebugPage::onPresetChanged);
    connect(send_btn_, &TouchButton::clicked,
            this, &ApiDebugPage::sendSelectedRequest);
    onPresetChanged(0);
}

void ApiDebugPage::addPreset(
    const QString& method,
    const QString& path,
    const QString& name,
    const QString& body) {
    presets_.append(Preset{name, method, path, body});
    if (preset_combo_) {
        preset_combo_->addItem(QString("%1  %2").arg(method, name));
    }
}

void ApiDebugPage::onPresetChanged(int index) {
    if (index < 0 || index >= presets_.size()) return;
    const auto& preset = presets_.at(index);
    if (method_edit_) method_edit_->setText(preset.method);
    if (path_edit_) path_edit_->setText(preset.path);
    if (request_view_) request_view_->setPlainText(preset.body);
}

QString ApiDebugPage::currentUrl() const {
    QString base = base_url_edit_ ? base_url_edit_->text().trimmed() : QString();
    while (base.endsWith('/')) {
        base.chop(1);
    }
    QString path = path_edit_ ? path_edit_->text().trimmed() : QString();
    if (!path.startsWith('/')) {
        path.prepend('/');
    }
    return base + path;
}

bool ApiDebugPage::requiresConfirmation(const QString& method, const QString& path) const {
    Q_UNUSED(path);
    return method.toUpper() == "POST";
}

void ApiDebugPage::sendSelectedRequest() {
    const QString method = method_edit_ ? method_edit_->text().trimmed().toUpper() : QString();
    const QString path = path_edit_ ? path_edit_->text().trimmed() : QString();
    if (requiresConfirmation(method, path) &&
        !ConfirmDialog::ask(this,
                            QString::fromUtf8("发送写操作"),
                            QString::fromUtf8("该请求可能改变 AGV 状态，确认发送?"))) {
        return;
    }

    QNetworkRequest request{QUrl(currentUrl())};
    request.setHeader(QNetworkRequest::ContentTypeHeader, "application/json");
    const QString token = token_edit_ ? token_edit_->text().trimmed() : QString();
    if (!token.isEmpty()) {
        const QString auth = QString::fromUtf8("Bearer ") + token;
        request.setRawHeader("Authorization", auth.toUtf8());
    }

    setBusy(true);
    if (response_view_) response_view_->clear();
    if (status_label_) {
        status_label_->setText(QString::fromUtf8("发送中: ") + method + QString::fromUtf8(" ") + path);
    }

    if (method == "GET") {
        network_->get(request);
    } else {
        const QByteArray body = request_view_ ? request_view_->toPlainText().toUtf8() : QByteArray();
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
    if (response_view_) {
        response_view_->setPlainText(prettyJson(body));
    }
    if (status_label_) {
        status_label_->setText(QString::fromUtf8("%1 HTTP %2  %3")
            .arg(QDateTime::currentDateTime().toString("HH:mm:ss"))
            .arg(status)
            .arg(reply->error() == QNetworkReply::NoError
                     ? QString::fromUtf8("完成")
                     : reply->errorString()));
    }
    reply->deleteLater();
    setBusy(false);
}

void ApiDebugPage::setBusy(bool busy) {
    if (send_btn_) {
        send_btn_->setEnabled(!busy);
    }
}

} // namespace agv::ui
