#include "agv_ui/pages/HardwareConfigPage.h"

#include "agv_ui/RosBridge.h"
#include "agv_ui/Theme.h"
#include "agv_ui/widgets/ConfirmDialog.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QCheckBox>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QScrollArea>
#include <QSpinBox>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

namespace {
QSpinBox* makeSpin(int min, int max, int value) {
    auto* spin = new QSpinBox;
    spin->setRange(min, max);
    spin->setValue(value);
    spin->setMinimumHeight(38);
    spin->setButtonSymbols(QAbstractSpinBox::PlusMinus);
    spin->setStyleSheet(QString(
        "QSpinBox { background:#ffffff; border:1px solid %1;"
        " border-radius:6px; padding:4px; }")
        .arg(kBorder.name()));
    return spin;
}

QCheckBox* makeCheck(const QString& text, bool checked = false) {
    auto* check = new QCheckBox(text);
    check->setChecked(checked);
    check->setMinimumHeight(32);
    return check;
}

QLabel* makeFieldLabel(const QString& text) {
    auto* label = new QLabel(text);
    label->setStyleSheet(QString("color:%1; font-weight:600;").arg(kTextDim.name()));
    return label;
}

int maskFromChecks(const std::array<QCheckBox*, 4>& checks) {
    int mask = 0;
    for (int i = 0; i < static_cast<int>(checks.size()); ++i) {
        if (checks[i] && checks[i]->isChecked()) mask |= (1 << i);
    }
    return mask;
}

void setChecksFromMask(const std::array<QCheckBox*, 4>& checks, int mask) {
    for (int i = 0; i < static_cast<int>(checks.size()); ++i) {
        if (checks[i]) checks[i]->setChecked((mask & (1 << i)) != 0);
    }
}
} // namespace

HardwareConfigPage::HardwareConfigPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(0, 12, 0, 0);
    root->setSpacing(0);
    root->addWidget(makeHardwareConfigCard(), 1);

    if (bridge_) {
        connect(bridge_, &RosBridge::mcuRpcResult,
                this, &HardwareConfigPage::onMcuRpcResult);
    }
    loadHardwareDefaults();
}

QFrame* HardwareConfigPage::makeHardwareConfigCard() {
    auto* card = new QFrame;
    card->setStyleSheet(qssCard());
    auto* cardRoot = new QVBoxLayout(card);
    cardRoot->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    cardRoot->setSpacing(10);

    auto* scroll = new QScrollArea;
    scroll->setWidgetResizable(true);
    scroll->setFrameShape(QFrame::NoFrame);
    scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    scroll->setStyleSheet("QScrollArea { background: transparent; border: none; }");

    auto* scrollContent = new QWidget;
    auto* outer = new QVBoxLayout(scrollContent);
    outer->setContentsMargins(0, 0, 0, 0);
    outer->setSpacing(12);
    scroll->setWidget(scrollContent);
    cardRoot->addWidget(scroll, 1);

    auto* hd = new QLabel(QString::fromUtf8("电装箱体配置"));
    hd->setFont(fontHeadline());
    outer->addWidget(hd);

    auto* grid = new QGridLayout;
    grid->setHorizontalSpacing(12);
    grid->setVerticalSpacing(8);
    outer->addLayout(grid);

    auto addSpinRow = [grid](int row, int col, const QString& label, QSpinBox*& spin,
                             int min, int max, int value) {
        spin = makeSpin(min, max, value);
        grid->addWidget(makeFieldLabel(label), row, col * 2);
        grid->addWidget(spin, row, col * 2 + 1);
    };

    addSpinRow(0, 0, QString::fromUtf8("RS485_1"), denso_.rs485_drive_uart, 1, 5, 1);
    addSpinRow(0, 1, QString::fromUtf8("RS485_2"), denso_.rs485_tof_uart, 1, 5, 2);
    addSpinRow(1, 0, QString::fromUtf8("上门地址"), denso_.door_upper_addr, 1, 247, 1);
    addSpinRow(1, 1, QString::fromUtf8("下门地址"), denso_.door_lower_addr, 1, 247, 2);
    addSpinRow(2, 0, QString::fromUtf8("X 地址"), denso_.xyz_x_addr, 1, 247, 11);
    addSpinRow(2, 1, QString::fromUtf8("Y 地址"), denso_.xyz_y_addr, 1, 247, 12);
    addSpinRow(3, 0, QString::fromUtf8("Z1 地址"), denso_.xyz_z1_addr, 1, 247, 13);
    addSpinRow(3, 1, QString::fromUtf8("Z2 地址"), denso_.xyz_z2_addr, 1, 247, 14);
    addSpinRow(4, 0, QString::fromUtf8("箱体末端 TOF 地址"), denso_.tof_cabin_end_addr, 1, 247, 31);
    addSpinRow(4, 1, QString::fromUtf8("公共无刷速度"), denso_.bldc_speed_mv, 0, 60000, 1200);
    addSpinRow(5, 0, QString::fromUtf8("TOF有料 mm"), denso_.tof_present_mm, 0, 5000, 180);
    addSpinRow(5, 1, QString::fromUtf8("TOF完全到位 mm"), denso_.tof_full_mm, 0, 5000, 80);
    addSpinRow(6, 0, QString::fromUtf8("TOF清空 mm"), denso_.tof_clear_mm, 0, 5000, 350);
    addSpinRow(6, 1, QString::fromUtf8("稳定采样"), denso_.stable_samples, 1, 100, 3);

    auto* polarityGrid = new QGridLayout;
    polarityGrid->setHorizontalSpacing(12);
    polarityGrid->setVerticalSpacing(6);
    const QStringList homeLabels = {
        QString::fromUtf8("X原点"),
        QString::fromUtf8("Y原点"),
        QString::fromUtf8("Z1原点"),
        QString::fromUtf8("Z2原点"),
    };
    const QStringList dirLabels = {
        QString::fromUtf8("X方向反转"),
        QString::fromUtf8("Y方向反转"),
        QString::fromUtf8("Z1方向反转"),
        QString::fromUtf8("Z2方向反转"),
    };
    for (int i = 0; i < 4; ++i) {
        denso_.home_polarity[i] = makeCheck(homeLabels[i], false);
        denso_.roller_dir_invert[i] = makeCheck(dirLabels[i], false);
        polarityGrid->addWidget(denso_.home_polarity[i], i / 2, (i % 2) * 2);
        polarityGrid->addWidget(denso_.roller_dir_invert[i], i / 2, (i % 2) * 2 + 1);
    }
    outer->addLayout(polarityGrid);

    auto* tofRow = new QHBoxLayout;
    tofRow->setSpacing(10);
    auto* btnReadTof = new TouchButton(QString::fromUtf8("读取 TOF"), TouchButton::Ghost);
    btnReadTof->setMinimumHeight(kButtonHBig);
    tofRow->addWidget(btnReadTof);
    tofRow->addWidget(makeFieldLabel(QString::fromUtf8("箱体末端 TOF")));
    tof_distance_labels_[0] = new QLabel(QString::fromUtf8("--"));
    tof_distance_labels_[0]->setMinimumHeight(30);
    tof_distance_labels_[0]->setStyleSheet(QString(
        "color:%1; background:#f8fafc; border:1px solid %2;"
        " border-radius:6px; padding:4px 8px;")
        .arg(kText.name(), kBorder.name()));
    tofRow->addWidget(tof_distance_labels_[0]);
    tofRow->addStretch(1);
    outer->addLayout(tofRow);

    auto* buttons = new QHBoxLayout;
    buttons->setSpacing(10);
    auto* btnRead = new TouchButton(QString::fromUtf8("读取下位机配置"), TouchButton::Ghost);
    auto* btnSave = new TouchButton(QString::fromUtf8("保存到下位机 Flash"), TouchButton::Primary);
    auto* btnDefaults = new TouchButton(QString::fromUtf8("恢复默认"), TouchButton::Warning);
    auto* btnReset = new TouchButton(QString::fromUtf8("重启下位机"), TouchButton::Danger);
    for (auto* btn : {btnRead, btnSave, btnDefaults, btnReset}) {
        btn->setMinimumHeight(kButtonHBig);
    }
    buttons->addWidget(btnRead, 1);
    buttons->addWidget(btnSave, 1);
    buttons->addWidget(btnDefaults, 1);
    buttons->addWidget(btnReset, 1);
    cardRoot->addLayout(buttons);

    connect(btnRead, &TouchButton::clicked, this, &HardwareConfigPage::requestHardwareConfig);
    connect(btnSave, &TouchButton::clicked, this, &HardwareConfigPage::saveHardwareConfig);
    connect(btnDefaults, &TouchButton::clicked, this, &HardwareConfigPage::restoreHardwareDefaults);
    connect(btnReset, &TouchButton::clicked, this, &HardwareConfigPage::restartLowerComputer);
    connect(btnReadTof, &TouchButton::clicked, this, &HardwareConfigPage::requestTofSnapshot);

    return card;
}

void HardwareConfigPage::loadHardwareDefaults() {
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
        if (label) label->setText(QString::fromUtf8("--"));
    }
}

void HardwareConfigPage::requestHardwareConfig() {
    if (!bridge_ || !beginMcuRpcAction("get")) return;
    bridge_->sendDensoRpc("config", "get");
}

void HardwareConfigPage::saveHardwareConfig() {
    if (!bridge_ || !denso_.rs485_drive_uart) return;
    if (!beginMcuRpcAction("save_denso_config")) return;

    QJsonArray xyz_addr;
    xyz_addr.append(denso_.xyz_x_addr->value());
    xyz_addr.append(denso_.xyz_y_addr->value());
    xyz_addr.append(denso_.xyz_z1_addr->value());
    xyz_addr.append(denso_.xyz_z2_addr->value());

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

void HardwareConfigPage::restoreHardwareDefaults() {
    loadHardwareDefaults();
    if (!bridge_ || !beginMcuRpcAction("defaults")) return;
    bridge_->sendDensoRpc("config", "defaults");
}

void HardwareConfigPage::restartLowerComputer() {
    if (!bridge_) return;
    if (!ConfirmDialog::ask(this, QString::fromUtf8("重启下位机"),
                            QString::fromUtf8("确认重启下位机控制板?"))) {
        return;
    }
    if (!beginMcuRpcAction("reset")) return;
    bridge_->sendDensoRpc("system", "reset");
}

void HardwareConfigPage::requestTofSnapshot() {
    if (!bridge_ || !beginMcuRpcAction("tof_snapshot")) return;
    const int id = denso_.tof_cabin_end_addr ? denso_.tof_cabin_end_addr->value() : 0;
    bridge_->sendDensoRpc("sensor", "tof_read", id);
}

bool HardwareConfigPage::beginMcuRpcAction(const QString& action) {
    if (!pending_rpc_action_.isEmpty()) {
        if (bridge_) {
            emit bridge_->notification(
                "warn", QString::fromUtf8("下位机配置请求处理中，请稍后再试"));
        }
        return false;
    }
    pending_rpc_action_ = action;
    return true;
}

void HardwareConfigPage::updateTofDistanceLabels(const QJsonObject& obj) {
    int distance = obj.value("distance_mm").toInt(
        obj.value("tof_mm").toInt(obj.value("mm").toInt(obj.value("value").toInt(0))));
    if (distance <= 0) distance = obj.value("fl").toInt(0);
    setTofDistanceLabel(0, distance, obj.value("stale").toBool(false));
}

void HardwareConfigPage::setTofDistanceLabel(int index, int distance_mm, bool stale) {
    if (index < 0 || index >= static_cast<int>(tof_distance_labels_.size())) return;
    auto* label = tof_distance_labels_[index];
    if (!label) return;
    if (stale || distance_mm <= 0) {
        label->setText(QString::fromUtf8("--"));
        return;
    }
    label->setText(QString("%1 mm").arg(distance_mm));
}

void HardwareConfigPage::onMcuRpcResult(
    bool success, const QString& response_json, const QString& detail) {
    const QString action = pending_rpc_action_;
    pending_rpc_action_.clear();
    if (!success) {
        if (bridge_) emit bridge_->notification("warn", detail);
        return;
    }
    if (action == "save_denso_config") {
        if (bridge_) {
            emit bridge_->notification(
                "info", QString::fromUtf8("电装箱体配置已写入下位机 Flash，重启下位机后生效"));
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
