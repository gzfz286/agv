#include "agv_ui/pages/SettingsPage.h"
#include "agv_ui/widgets/TouchButton.h"
#include "agv_ui/widgets/ConfirmDialog.h"
#include "agv_ui/Theme.h"
#include "agv_ui/RosBridge.h"

#include <QApplication>
#include <QCheckBox>
#include <QFile>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QHostInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QNetworkInterface>
#include <QSpinBox>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

namespace {
QString readVersion() {
    QFile f("/opt/agv/VERSION");
    if (!f.open(QFile::ReadOnly)) {
        QFile f2("VERSION");
        if (!f2.open(QFile::ReadOnly)) return "P1.0";
        return QString::fromUtf8(f2.readAll().left(64));
    }
    return QString::fromUtf8(f.readAll().left(64));
}

QString primaryIp() {
    for (const auto& a : QNetworkInterface::allAddresses()) {
        if (a.protocol() == QAbstractSocket::IPv4Protocol && !a.isLoopback()) {
            return a.toString();
        }
    }
    return "无";
}

QFrame* makeRowCard(const QString& key, const QString& val) {
    auto* card = new QFrame;
    card->setStyleSheet(QString("background:%1; border-radius:10px;")
        .arg(QColor("#f1f5f9").name()));
    auto* lay = new QHBoxLayout(card);
    lay->setContentsMargins(14, 12, 14, 12);
    auto* k = new QLabel(key);
    k->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    auto* v = new QLabel(val);
    v->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;").arg(kText.name()));
    v->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
    lay->addWidget(k);
    lay->addWidget(v, 1);
    return card;
}

QSpinBox* makeSpin(int min, int max, int value) {
    auto* spin = new QSpinBox;
    spin->setRange(min, max);
    spin->setValue(value);
    spin->setMinimumHeight(38);
    spin->setButtonSymbols(QAbstractSpinBox::PlusMinus);
    spin->setStyleSheet(QString("QSpinBox { background:#ffffff; border:1px solid %1; border-radius:6px; padding:4px; }")
        .arg(kBorder.name()));
    return spin;
}

QCheckBox* makeCheck(const QString& text, bool checked = false) {
    auto* check = new QCheckBox(text);
    check->setChecked(checked);
    check->setMinimumHeight(32);
    return check;
}

int maskFromChecks(const std::array<QCheckBox*, 4>& checks) {
    int mask = 0;
    for (int i = 0; i < static_cast<int>(checks.size()); ++i) {
        if (checks[i] && checks[i]->isChecked()) {
            mask |= (1 << i);
        }
    }
    return mask;
}

void setChecksFromMask(const std::array<QCheckBox*, 4>& checks, int mask) {
    for (int i = 0; i < static_cast<int>(checks.size()); ++i) {
        if (checks[i]) {
            checks[i]->setChecked((mask & (1 << i)) != 0);
        }
    }
}
} // namespace

SettingsPage::SettingsPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(20, 20, 20, 20);
    root->setSpacing(kCardGap);

    auto* infoCard = new QFrame;
    infoCard->setStyleSheet(qssCard());
    auto* infoLay = new QVBoxLayout(infoCard);
    infoLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    infoLay->setSpacing(10);
    auto* hd = new QLabel("系统信息");
    hd->setFont(fontHeadline());
    infoLay->addWidget(hd);
    infoLay->addWidget(makeRowCard("软件版本", readVersion().split('\n').first()));
    infoLay->addWidget(makeRowCard("主机名", QHostInfo::localHostName()));
    infoLay->addWidget(makeRowCard("IP 地址", primaryIp()));
    infoLay->addWidget(makeRowCard("ROS 命名空间", "/"));
    root->addWidget(infoCard);

    auto* speedCard = new QFrame;
    speedCard->setStyleSheet(qssCard());
    auto* speedLay = new QVBoxLayout(speedCard);
    speedLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    speedLay->setSpacing(10);
    auto* speedHd = new QLabel("导航速度");
    speedHd->setFont(fontHeadline());
    speedLay->addWidget(speedHd);
    auto* speedRow = new QHBoxLayout;
    speedRow->setSpacing(10);
    auto* btnSlow = new TouchButton("低速", TouchButton::Ghost);
    auto* btnStandard = new TouchButton("标准", TouchButton::Primary);
    auto* btnFast = new TouchButton("快速", TouchButton::Ghost);
    btnSlow->setMinimumHeight(kButtonHBig);
    btnStandard->setMinimumHeight(kButtonHBig);
    btnFast->setMinimumHeight(kButtonHBig);
    speedRow->addWidget(btnSlow, 1);
    speedRow->addWidget(btnStandard, 1);
    speedRow->addWidget(btnFast, 1);
    speedLay->addLayout(speedRow);
    speedLay->addWidget(makeRowCard("当前默认", "标准: 0.38 m/s"));
    root->addWidget(speedCard);

    root->addWidget(makeHardwareConfigCard());

    auto* sysCard = new QFrame;
    sysCard->setStyleSheet(qssCard());
    auto* sysLay = new QVBoxLayout(sysCard);
    sysLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    sysLay->setSpacing(10);
    auto* hd2 = new QLabel("系统操作");
    hd2->setFont(fontHeadline());
    sysLay->addWidget(hd2);
    auto* row = new QHBoxLayout;
    row->setSpacing(10);
    auto* btnRestart = new TouchButton("重启 UI", TouchButton::Ghost);
    auto* btnExit = new TouchButton("退出程序", TouchButton::Danger);
    btnRestart->setMinimumHeight(kButtonHBig);
    btnExit->setMinimumHeight(kButtonHBig);
    row->addWidget(btnRestart, 1);
    row->addWidget(btnExit, 1);
    sysLay->addLayout(row);
    root->addWidget(sysCard);
    root->addStretch(1);

    connect(btnRestart, &TouchButton::clicked, this, [this]() {
        if (ConfirmDialog::ask(this, "重启", "确认重启 UI 程序?")) {
            qApp->exit(42);
        }
    });
    connect(btnExit, &TouchButton::clicked, this, [this]() {
        if (ConfirmDialog::ask(this, "退出", "确认退出程序?")) {
            qApp->quit();
        }
    });
    connect(btnSlow, &TouchButton::clicked, this, [this]() {
        if (bridge_) bridge_->requestNavigationSpeedProfile("slow");
    });
    connect(btnStandard, &TouchButton::clicked, this, [this]() {
        if (bridge_) bridge_->requestNavigationSpeedProfile("standard");
    });
    connect(btnFast, &TouchButton::clicked, this, [this]() {
        if (bridge_) bridge_->requestNavigationSpeedProfile("fast");
    });
    if (bridge_) {
        connect(bridge_, &RosBridge::mcuRpcResult,
                this, &SettingsPage::onMcuRpcResult);
    }
    loadHardwareDefaults();
}

QFrame* SettingsPage::makeHardwareConfigCard() {
    auto* card = new QFrame;
    card->setStyleSheet(qssCard());
    auto* outer = new QVBoxLayout(card);
    outer->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    outer->setSpacing(10);

    auto* hd = new QLabel("电装箱体配置");
    hd->setFont(fontHeadline());
    outer->addWidget(hd);

    auto* grid = new QGridLayout;
    grid->setHorizontalSpacing(12);
    grid->setVerticalSpacing(8);
    auto addSpinRow = [grid](int row, int col, const QString& label, QSpinBox*& spin,
                             int min, int max, int value) {
        auto* name = new QLabel(label);
        name->setStyleSheet(QString("color:%1; font-weight:600;").arg(kTextDim.name()));
        spin = makeSpin(min, max, value);
        grid->addWidget(name, row, col * 2);
        grid->addWidget(spin, row, col * 2 + 1);
    };

    addSpinRow(0, 0, "RS485_1", denso_.rs485_drive_uart, 1, 8, 1);
    addSpinRow(0, 1, "RS485_2", denso_.rs485_tof_uart, 1, 8, 2);
    addSpinRow(1, 0, "上门地址", denso_.door_upper_addr, 1, 247, 1);
    addSpinRow(1, 1, "下门地址", denso_.door_lower_addr, 1, 247, 2);
    addSpinRow(2, 0, "X 地址", denso_.xyz_x_addr, 1, 247, 11);
    addSpinRow(2, 1, "Y 地址", denso_.xyz_y_addr, 1, 247, 12);
    addSpinRow(3, 0, "Z1 地址", denso_.xyz_z1_addr, 1, 247, 13);
    addSpinRow(3, 1, "Z2 地址", denso_.xyz_z2_addr, 1, 247, 14);
    addSpinRow(4, 0, "箱体末端 TOF 地址", denso_.tof_cabin_end_addr, 1, 247, 31);
    addSpinRow(4, 1, "公共无刷速度", denso_.bldc_speed_mv, 0, 60000, 1200);
    addSpinRow(5, 0, "TOF有料 mm", denso_.tof_present_mm, 0, 5000, 180);
    addSpinRow(5, 1, "TOF完全到位 mm", denso_.tof_full_mm, 0, 5000, 80);
    addSpinRow(6, 0, "TOF清空 mm", denso_.tof_clear_mm, 0, 5000, 350);
    addSpinRow(6, 1, "稳定采样", denso_.stable_samples, 1, 100, 3);
    outer->addLayout(grid);

    auto* polarityGrid = new QGridLayout;
    polarityGrid->setHorizontalSpacing(12);
    polarityGrid->setVerticalSpacing(6);
    const QStringList homeLabels = {"X原点", "Y原点", "Z1原点", "Z2原点"};
    const QStringList dirLabels = {"X方向反转", "Y方向反转", "Z1方向反转", "Z2方向反转"};
    for (int i = 0; i < 4; ++i) {
        denso_.home_polarity[i] = makeCheck(homeLabels[i], false);
        denso_.roller_dir_invert[i] = makeCheck(dirLabels[i], false);
        polarityGrid->addWidget(denso_.home_polarity[i], i / 2, (i % 2) * 2);
        polarityGrid->addWidget(denso_.roller_dir_invert[i], i / 2, (i % 2) * 2 + 1);
    }
    outer->addLayout(polarityGrid);

    auto* tofRow = new QHBoxLayout;
    tofRow->setSpacing(10);
    auto* btnReadTof = new TouchButton("读取 TOF", TouchButton::Ghost);
    btnReadTof->setMinimumHeight(kButtonHBig);
    tofRow->addWidget(btnReadTof);
    tofRow->addWidget(new QLabel("箱体末端 TOF"));
    tof_distance_labels_[0] = new QLabel("--");
    tof_distance_labels_[0]->setMinimumHeight(30);
    tof_distance_labels_[0]->setStyleSheet(QString("color:%1; background:#f8fafc; border:1px solid %2; border-radius:6px; padding:4px 8px;")
        .arg(kText.name(), kBorder.name()));
    tofRow->addWidget(tof_distance_labels_[0]);
    tofRow->addStretch(1);
    outer->addLayout(tofRow);

    auto* buttons = new QHBoxLayout;
    buttons->setSpacing(10);
    auto* btnRead = new TouchButton("读取下位机配置", TouchButton::Ghost);
    auto* btnSave = new TouchButton("保存到下位机 Flash", TouchButton::Primary);
    auto* btnDefaults = new TouchButton("恢复默认", TouchButton::Warning);
    auto* btnReset = new TouchButton("重启下位机", TouchButton::Danger);
    buttons->addWidget(btnRead, 1);
    buttons->addWidget(btnSave, 1);
    buttons->addWidget(btnDefaults, 1);
    buttons->addWidget(btnReset, 1);
    outer->addLayout(buttons);

    connect(btnRead, &TouchButton::clicked, this, &SettingsPage::requestHardwareConfig);
    connect(btnSave, &TouchButton::clicked, this, &SettingsPage::saveHardwareConfig);
    connect(btnDefaults, &TouchButton::clicked, this, &SettingsPage::restoreHardwareDefaults);
    connect(btnReset, &TouchButton::clicked, this, &SettingsPage::restartLowerComputer);
    connect(btnReadTof, &TouchButton::clicked, this, &SettingsPage::requestTofSnapshot);

    return card;
}

void SettingsPage::loadHardwareDefaults() {
    if (denso_.rs485_drive_uart) denso_.rs485_drive_uart->setValue(1);
    if (denso_.rs485_tof_uart) denso_.rs485_tof_uart->setValue(2);
    if (denso_.door_upper_addr) denso_.door_upper_addr->setValue(1);
    if (denso_.door_lower_addr) denso_.door_lower_addr->setValue(2);
    if (denso_.xyz_x_addr) denso_.xyz_x_addr->setValue(11);
    if (denso_.xyz_y_addr) denso_.xyz_y_addr->setValue(12);
    if (denso_.xyz_z1_addr) denso_.xyz_z1_addr->setValue(13);
    if (denso_.xyz_z2_addr) denso_.xyz_z2_addr->setValue(14);
    if (denso_.tof_cabin_end_addr) denso_.tof_cabin_end_addr->setValue(31);
    if (denso_.bldc_speed_mv) denso_.bldc_speed_mv->setValue(1200);
    if (denso_.tof_present_mm) denso_.tof_present_mm->setValue(180);
    if (denso_.tof_full_mm) denso_.tof_full_mm->setValue(80);
    if (denso_.tof_clear_mm) denso_.tof_clear_mm->setValue(350);
    if (denso_.stable_samples) denso_.stable_samples->setValue(3);
    setChecksFromMask(denso_.home_polarity, 0);
    setChecksFromMask(denso_.roller_dir_invert, 0);
    for (auto* label : tof_distance_labels_) {
        if (label) label->setText("--");
    }
}

void SettingsPage::requestHardwareConfig() {
    if (!bridge_) return;
    if (!beginMcuRpcAction("get")) return;
    bridge_->sendDensoRpc("config", "get");
}

void SettingsPage::saveHardwareConfig() {
    if (!bridge_ || !denso_.rs485_drive_uart) return;
    if (!beginMcuRpcAction("save_denso_config")) return;
    QJsonObject root;
    root["cmd"] = "rpc";
    root["device"] = "config";
    root["op"] = "set";
    root["rs485_drive_uart"] = denso_.rs485_drive_uart->value();
    root["rs485_tof_uart"] = denso_.rs485_tof_uart->value();
    root["door_upper_addr"] = denso_.door_upper_addr->value();
    root["door_lower_addr"] = denso_.door_lower_addr->value();
    root["xyz_x_addr"] = denso_.xyz_x_addr->value();
    root["xyz_y_addr"] = denso_.xyz_y_addr->value();
    root["xyz_z1_addr"] = denso_.xyz_z1_addr->value();
    root["xyz_z2_addr"] = denso_.xyz_z2_addr->value();
    QJsonArray xyz_addr;
    xyz_addr.append(denso_.xyz_x_addr->value());
    xyz_addr.append(denso_.xyz_y_addr->value());
    xyz_addr.append(denso_.xyz_z1_addr->value());
    xyz_addr.append(denso_.xyz_z2_addr->value());
    root["xyz_addr"] = xyz_addr;
    root["tof_cabin_end_addr"] = denso_.tof_cabin_end_addr->value();
    root["bldc_speed_mv"] = denso_.bldc_speed_mv->value();
    root["tof_present_mm"] = denso_.tof_present_mm->value();
    root["tof_full_mm"] = denso_.tof_full_mm->value();
    root["tof_clear_mm"] = denso_.tof_clear_mm->value();
    root["stable_samples"] = denso_.stable_samples->value();
    root["home_polarity_mask"] = maskFromChecks(denso_.home_polarity);
    root["roller_dir_invert_mask"] = maskFromChecks(denso_.roller_dir_invert);
    bridge_->requestMcuRpc(QString::fromUtf8(
        QJsonDocument(root).toJson(QJsonDocument::Compact)));
}

void SettingsPage::restoreHardwareDefaults() {
    loadHardwareDefaults();
    if (!bridge_) return;
    if (!beginMcuRpcAction("defaults")) return;
    bridge_->sendDensoRpc("config", "defaults");
}

void SettingsPage::restartLowerComputer() {
    if (!bridge_) return;
    if (!ConfirmDialog::ask(this, "重启下位机", "确认重启下位机控制板?")) return;
    if (!beginMcuRpcAction("reset")) return;
    bridge_->sendDensoRpc("system", "reset");
}

void SettingsPage::requestTofSnapshot() {
    if (!bridge_) return;
    if (!beginMcuRpcAction("tof_snapshot")) return;
    const int id = denso_.tof_cabin_end_addr ? denso_.tof_cabin_end_addr->value() : 0;
    bridge_->sendDensoRpc("sensor", "tof_read", id);
}

bool SettingsPage::beginMcuRpcAction(const QString& action) {
    if (!pending_rpc_action_.isEmpty()) {
        if (bridge_) {
            emit bridge_->notification("warn", "下位机配置请求处理中，请稍后再试");
        }
        return false;
    }
    pending_rpc_action_ = action;
    return true;
}

void SettingsPage::updateTofDistanceLabels(const QJsonObject& obj) {
    int distance = obj.value("distance_mm").toInt(
        obj.value("tof_mm").toInt(obj.value("mm").toInt(obj.value("value").toInt(0))));
    if (distance <= 0) {
        distance = obj.value("fl").toInt(0);
    }
    setTofDistanceLabel(0, distance, obj.value("stale").toBool(false));
}

void SettingsPage::setTofDistanceLabel(int index, int distance_mm, bool stale) {
    if (index < 0 || index >= static_cast<int>(tof_distance_labels_.size())) return;
    auto* label = tof_distance_labels_[index];
    if (!label) return;
    if (stale || distance_mm <= 0) {
        label->setText("--");
        return;
    }
    label->setText(QString("%1 mm").arg(distance_mm));
}

void SettingsPage::onMcuRpcResult(bool success, const QString& response_json, const QString& /*detail*/) {
    const QString action = pending_rpc_action_;
    pending_rpc_action_.clear();
    if (!success) return;
    if (action == "save_denso_config") {
        if (bridge_) {
            emit bridge_->notification("info", "电装箱体配置已写入下位机 Flash，重启下位机后生效");
        }
        return;
    }
    if (action == "tof_snapshot") {
        const auto doc = QJsonDocument::fromJson(response_json.toUtf8());
        if (doc.isObject()) updateTofDistanceLabels(doc.object());
        return;
    }
    if (action != "get") return;

    const auto doc = QJsonDocument::fromJson(response_json.toUtf8());
    if (!doc.isObject()) return;
    const auto obj = doc.object();
    const auto cfg = obj.value("config").isObject() ? obj.value("config").toObject() : obj;
    if (denso_.rs485_drive_uart) denso_.rs485_drive_uart->setValue(cfg.value("rs485_drive_uart").toInt(1));
    if (denso_.rs485_tof_uart) denso_.rs485_tof_uart->setValue(cfg.value("rs485_tof_uart").toInt(2));
    if (denso_.door_upper_addr) denso_.door_upper_addr->setValue(cfg.value("door_upper_addr").toInt(1));
    if (denso_.door_lower_addr) denso_.door_lower_addr->setValue(cfg.value("door_lower_addr").toInt(2));
    if (denso_.xyz_x_addr) denso_.xyz_x_addr->setValue(cfg.value("xyz_x_addr").toInt(11));
    if (denso_.xyz_y_addr) denso_.xyz_y_addr->setValue(cfg.value("xyz_y_addr").toInt(12));
    if (denso_.xyz_z1_addr) denso_.xyz_z1_addr->setValue(cfg.value("xyz_z1_addr").toInt(13));
    if (denso_.xyz_z2_addr) denso_.xyz_z2_addr->setValue(cfg.value("xyz_z2_addr").toInt(14));
    const auto xyz = cfg.value("xyz_addr").toArray();
    if (xyz.size() >= 4) {
        denso_.xyz_x_addr->setValue(xyz[0].toInt(11));
        denso_.xyz_y_addr->setValue(xyz[1].toInt(12));
        denso_.xyz_z1_addr->setValue(xyz[2].toInt(13));
        denso_.xyz_z2_addr->setValue(xyz[3].toInt(14));
    }
    if (denso_.tof_cabin_end_addr) denso_.tof_cabin_end_addr->setValue(cfg.value("tof_cabin_end_addr").toInt(31));
    if (denso_.bldc_speed_mv) denso_.bldc_speed_mv->setValue(cfg.value("bldc_speed_mv").toInt(1200));
    if (denso_.tof_present_mm) denso_.tof_present_mm->setValue(cfg.value("tof_present_mm").toInt(180));
    if (denso_.tof_full_mm) denso_.tof_full_mm->setValue(cfg.value("tof_full_mm").toInt(80));
    if (denso_.tof_clear_mm) denso_.tof_clear_mm->setValue(cfg.value("tof_clear_mm").toInt(350));
    if (denso_.stable_samples) denso_.stable_samples->setValue(cfg.value("stable_samples").toInt(3));
    setChecksFromMask(denso_.home_polarity, cfg.value("home_polarity_mask").toInt(0));
    setChecksFromMask(denso_.roller_dir_invert, cfg.value("roller_dir_invert_mask").toInt(0));
}

} // namespace agv::ui
