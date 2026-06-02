#include "agv_ui/pages/HardwareConfigPage.h"

#include "agv_ui/RosBridge.h"
#include "agv_ui/Theme.h"
#include "agv_ui/widgets/ConfirmDialog.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QComboBox>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QSpinBox>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

namespace {
QSpinBox* makeSpin(int min, int max, int value) {
    auto* spin = new QSpinBox;
    spin->setRange(min, max);
    spin->setValue(value);
    spin->setMinimumHeight(34);
    spin->setButtonSymbols(QAbstractSpinBox::PlusMinus);
    spin->setStyleSheet(QString(
        "QSpinBox { background:#ffffff; border:1px solid %1;"
        " border-radius:6px; padding:4px; }")
        .arg(kBorder.name()));
    return spin;
}

QLabel* makeFieldLabel(const QString& text) {
    auto* label = new QLabel(text);
    label->setStyleSheet(QString("color:%1; font-weight:600;").arg(kTextDim.name()));
    return label;
}

QLabel* makeAngleValueLabel() {
    auto* label = new QLabel(QString::fromUtf8("--"));
    label->setMinimumHeight(34);
    label->setAlignment(Qt::AlignCenter);
    label->setStyleSheet(QString(
        "QLabel { color:%1; background:#ffffff; border:1px solid %2;"
        " border-radius:6px; padding:4px 8px; }")
        .arg(kText.name(), kBorder.name()));
    return label;
}

QString formatServoAngleFromRawPosition(int pos) {
    if (pos < 0) {
        return QString::fromUtf8("--");
    }
    if (pos > 4095) {
        pos = 4095;
    }
    const double angle = static_cast<double>(pos) * 360.0 / 4095.0;
    return QString("%1 deg").arg(angle, 0, 'f', 1);
}
} // namespace

HardwareConfigPage::HardwareConfigPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    buildUi();
    loadHardwareDefaults();
    if (bridge_) {
        connect(bridge_, &RosBridge::mcuRpcResult,
                this, &HardwareConfigPage::onMcuRpcResult);
    }
}

void HardwareConfigPage::buildUi() {
    auto* pageRoot = new QVBoxLayout(this);
    pageRoot->setContentsMargins(0, 12, 0, 0);
    pageRoot->setSpacing(0);

    auto* card = new QFrame;
    card->setStyleSheet(qssCard());
    pageRoot->addWidget(card, 1);

    auto* outer = new QVBoxLayout(card);
    outer->setContentsMargins(18, 14, 18, 10);
    outer->setSpacing(7);

    auto* title = new QLabel(QString::fromUtf8("仓门/推杆硬件配置"));
    title->setFont(fontHeadline());
    outer->addWidget(title);

    auto* hint = new QLabel(QString::fromUtf8(
        "配置会写入下位机 Flash，重启下位机后生效。后续 ToF、防撞、充电继电器、灯光等也走同一个 mcu_rpc 扩展入口。"));
    hint->setWordWrap(true);
    hint->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    outer->addWidget(hint);

    auto* compactGrid = new QGridLayout;
    compactGrid->setHorizontalSpacing(8);
    compactGrid->setVerticalSpacing(5);
    outer->addLayout(compactGrid);

    compactGrid->addWidget(makeFieldLabel(QString::fromUtf8("开关门顺序延时 ms")), 0, 0);
    door_delay_ms_ = makeSpin(0, 5000, 300);
    door_delay_ms_->setMaximumWidth(90);
    compactGrid->addWidget(door_delay_ms_, 0, 1);

    compactGrid->addWidget(makeFieldLabel(QString::fromUtf8("TOF brake distance mm")), 0, 2);
    tof_stop_mm_ = makeSpin(100, 3000, 450);
    tof_stop_mm_->setMaximumWidth(90);
    compactGrid->addWidget(tof_stop_mm_, 0, 3);

    auto* btnReadTof = new TouchButton(QString::fromUtf8("Read TOF distance"), TouchButton::Ghost);
    btnReadTof->setMinimumHeight(44);
    compactGrid->addWidget(btnReadTof, 0, 4, 1, 2);

    const char* tofNames[4] = {"TOF FL", "TOF FR", "TOF RL", "TOF RR"};
    for (int i = 0; i < 4; ++i) {
        compactGrid->addWidget(makeFieldLabel(QString::fromUtf8(tofNames[i])),
                               1, i * 2);
        tof_distance_labels_[i] = new QLabel(QString::fromUtf8("--"));
        tof_distance_labels_[i]->setMinimumHeight(28);
        tof_distance_labels_[i]->setStyleSheet(QString(
            "QLabel { color:%1; background:#ffffff; border:1px solid %2;"
            " border-radius:6px; padding:4px 8px; }")
            .arg(kText.name(), kBorder.name()));
        compactGrid->addWidget(tof_distance_labels_[i], 1, i * 2 + 1);
    }

    auto* bayRow = new QHBoxLayout;
    bayRow->setSpacing(8);
    outer->addLayout(bayRow, 1);
    for (int index = 0; index < 4; ++index) {
        bayRow->addWidget(makeBayCard(index), 1);
    }

    status_ = new QLabel(QString::fromUtf8("未读取下位机配置"));
    status_->setWordWrap(true);
    status_->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    outer->addWidget(status_);

    auto* buttons = new QHBoxLayout;
    buttons->setSpacing(10);
    auto* btnRead = new TouchButton(QString::fromUtf8("读取配置"), TouchButton::Ghost);
    auto* btnReadServoAngles = new TouchButton(QString::fromUtf8("读取当前角度"), TouchButton::Ghost);
    auto* btnSave = new TouchButton(QString::fromUtf8("保存到 Flash"), TouchButton::Primary);
    auto* btnDefaults = new TouchButton(QString::fromUtf8("恢复默认"), TouchButton::Warning);
    auto* btnReset = new TouchButton(QString::fromUtf8("重启下位机"), TouchButton::Danger);
    btnRead->setMinimumHeight(46);
    btnReadServoAngles->setMinimumHeight(46);
    btnSave->setMinimumHeight(46);
    btnDefaults->setMinimumHeight(46);
    btnReset->setMinimumHeight(46);
    buttons->addWidget(btnRead, 1);
    buttons->addWidget(btnReadServoAngles, 1);
    buttons->addWidget(btnSave, 1);
    buttons->addWidget(btnDefaults, 1);
    buttons->addWidget(btnReset, 1);
    outer->addLayout(buttons);

    connect(btnRead, &TouchButton::clicked, this, &HardwareConfigPage::requestHardwareConfig);
    connect(btnReadServoAngles, &TouchButton::clicked, this, &HardwareConfigPage::requestServoCurrentAngles);
    connect(btnSave, &TouchButton::clicked, this, &HardwareConfigPage::saveHardwareConfig);
    connect(btnDefaults, &TouchButton::clicked, this, &HardwareConfigPage::restoreHardwareDefaults);
    connect(btnReset, &TouchButton::clicked, this, &HardwareConfigPage::restartLowerComputer);
    connect(btnReadTof, &TouchButton::clicked, this, &HardwareConfigPage::requestTofSnapshot);
}

QWidget* HardwareConfigPage::makeBayCard(int index) {
    auto* card = new QFrame;
    card->setMinimumHeight(0);
    card->setMaximumHeight(285);
    card->setStyleSheet(QString(
        "QFrame { background:#f8fafc; border:1px solid %1; border-radius:8px; }"
        "QLabel { background:transparent; }")
        .arg(kBorder.name()));
    auto* root = new QVBoxLayout(card);
    root->setContentsMargins(8, 8, 8, 8);
    root->setSpacing(5);

    auto* title = new QLabel(QString::fromUtf8("仓 %1").arg(index + 1));
    title->setFont(fontHeadline());
    root->addWidget(title);

    auto* grid = new QGridLayout;
    grid->setHorizontalSpacing(5);
    grid->setVerticalSpacing(4);
    auto& e = bay_editors_[index];

    e.motor_id = makeSpin(1, 247, index + 1);
    e.motor_dir = new QComboBox;
    e.motor_dir->addItem(QString::fromUtf8("正向"), 0);
    e.motor_dir->addItem(QString::fromUtf8("反向"), 1);
    e.motor_dir->setMinimumHeight(34);
    e.motor_dir->setStyleSheet(QString(
        "QComboBox { background:#ffffff; border:1px solid %1;"
        " border-radius:6px; padding:4px; }")
        .arg(kBorder.name()));
    e.motor_pulses = makeSpin(1, 1000000, 10000);
    e.motor_speed = makeSpin(1, 60000, 1200);
    e.left_servo_id = makeSpin(1, 253, index * 2 + 1);
    e.right_servo_id = makeSpin(1, 253, index * 2 + 2);
    e.left_current_angle = makeAngleValueLabel();
    e.right_current_angle = makeAngleValueLabel();
    e.left_open_angle = makeSpin(0, 360, 210);
    e.left_close_angle = makeSpin(0, 360, 180);
    e.right_open_angle = makeSpin(0, 360, 210);
    e.right_close_angle = makeSpin(0, 360, 180);
    e.servo_speed = makeSpin(1, 32767, 800);

    int field = 0;
    auto addField = [&](const QString& label, QWidget* editor) {
        const int row = field / 2;
        const int col = (field % 2) * 2;
        grid->addWidget(makeFieldLabel(label), row, col);
        grid->addWidget(editor, row, col + 1);
        ++field;
    };
    addField(QString::fromUtf8("电机ID"), e.motor_id);
    addField(QString::fromUtf8("方向"), e.motor_dir);
    addField(QString::fromUtf8("脉冲"), e.motor_pulses);
    addField(QString::fromUtf8("电机速度"), e.motor_speed);
    addField(QString::fromUtf8("左舵机ID"), e.left_servo_id);
    addField(QString::fromUtf8("右舵机ID"), e.right_servo_id);
    addField(QString::fromUtf8("左当前角"), e.left_current_angle);
    addField(QString::fromUtf8("右当前角"), e.right_current_angle);
    addField(QString::fromUtf8("舵机速度"), e.servo_speed);
    addField(QString::fromUtf8("左开角"), e.left_open_angle);
    addField(QString::fromUtf8("左关角"), e.left_close_angle);
    addField(QString::fromUtf8("右开角"), e.right_open_angle);
    addField(QString::fromUtf8("右关角"), e.right_close_angle);
    root->addLayout(grid);
    return card;
}

void HardwareConfigPage::loadHardwareDefaults() {
    if (door_delay_ms_) door_delay_ms_->setValue(300);
    if (tof_stop_mm_) tof_stop_mm_->setValue(450);
    for (auto* label : tof_distance_labels_) {
        if (label) label->setText(QString::fromUtf8("--"));
    }
    clearServoCurrentAngleLabels();
    for (int index = 0; index < 4; ++index) {
        auto& e = bay_editors_[index];
        if (!e.motor_id) continue;
        e.motor_id->setValue(index + 1);
        e.motor_dir->setCurrentIndex(0);
        e.motor_pulses->setValue(10000);
        e.motor_speed->setValue(1200);
        e.left_servo_id->setValue(index * 2 + 1);
        e.right_servo_id->setValue(index * 2 + 2);
        e.left_open_angle->setValue(210);
        e.left_close_angle->setValue(180);
        e.right_open_angle->setValue(210);
        e.right_close_angle->setValue(180);
        e.servo_speed->setValue(800);
    }
}

void HardwareConfigPage::requestHardwareConfig() {
    if (!bridge_) return;
    pending_rpc_action_ = "get";
    setStatus(QString::fromUtf8("正在读取下位机配置..."));
    bridge_->requestMcuRpc(R"({"cmd":"rpc","device":"config","op":"get"})");
}

void HardwareConfigPage::requestServoCurrentAngles() {
    if (!bridge_) return;

    pending_servo_angle_ids_.clear();
    active_servo_angle_id_ = 0;
    servo_angle_read_had_error_ = false;
    clearServoCurrentAngleLabels();

    for (const auto& e : bay_editors_) {
        if (!e.left_servo_id || !e.right_servo_id) continue;
        const int ids[] = {e.left_servo_id->value(), e.right_servo_id->value()};
        for (int id : ids) {
            bool exists = false;
            for (int queued_id : pending_servo_angle_ids_) {
                if (queued_id == id) {
                    exists = true;
                    break;
                }
            }
            if (!exists) {
                pending_servo_angle_ids_.push_back(id);
            }
        }
    }

    setStatus(QString::fromUtf8("正在读取飞特舵机当前角度..."));
    requestNextServoCurrentAngle();
}

void HardwareConfigPage::requestNextServoCurrentAngle() {
    if (!bridge_) return;
    if (pending_servo_angle_ids_.empty()) {
        active_servo_angle_id_ = 0;
        pending_rpc_action_.clear();
        setStatus(
            servo_angle_read_had_error_
                ? QString::fromUtf8("舵机角度读取完成，部分舵机无响应")
                : QString::fromUtf8("舵机当前角度已更新"),
            servo_angle_read_had_error_);
        return;
    }

    active_servo_angle_id_ = pending_servo_angle_ids_.front();
    pending_servo_angle_ids_.erase(pending_servo_angle_ids_.begin());
    pending_rpc_action_ = "servo_angle_diag";
    bridge_->requestMcuRpc(QString(R"({"cmd":"rpc","device":"servo","op":"diag","id":%1})")
                               .arg(active_servo_angle_id_));
}

void HardwareConfigPage::updateServoCurrentAngleLabel(int servo_id, const QJsonObject& obj) {
    const QString angle = formatServoAngleFromRawPosition(obj.value("pos").toInt(-1));
    for (auto& e : bay_editors_) {
        if (e.left_servo_id && e.left_current_angle && e.left_servo_id->value() == servo_id) {
            e.left_current_angle->setText(angle);
        }
        if (e.right_servo_id && e.right_current_angle && e.right_servo_id->value() == servo_id) {
            e.right_current_angle->setText(angle);
        }
    }
}

void HardwareConfigPage::clearServoCurrentAngleLabels() {
    for (auto& e : bay_editors_) {
        if (e.left_current_angle) {
            e.left_current_angle->setText(QString::fromUtf8("--"));
        }
        if (e.right_current_angle) {
            e.right_current_angle->setText(QString::fromUtf8("--"));
        }
    }
}

void HardwareConfigPage::saveHardwareConfig() {
    if (!bridge_ || !door_delay_ms_) return;
    QJsonObject root;
    root["cmd"] = "ui_config";
    root["op"] = "save_hardware";
    root["door_delay_ms"] = door_delay_ms_->value();
    if (tof_stop_mm_) {
        root["tof_stop_mm"] = tof_stop_mm_->value();
    }
    QJsonArray bays;
    for (int index = 0; index < 4; ++index) {
        const auto& e = bay_editors_[index];
        QJsonObject bay;
        bay["id"] = index + 1;
        bay["motor_id"] = e.motor_id->value();
        bay["motor_dir"] = e.motor_dir->currentData().toInt();
        bay["motor_pulses"] = e.motor_pulses->value();
        bay["motor_speed"] = e.motor_speed->value();
        bay["left_servo_id"] = e.left_servo_id->value();
        bay["right_servo_id"] = e.right_servo_id->value();
        bay["left_open_angle"] = e.left_open_angle->value();
        bay["left_close_angle"] = e.left_close_angle->value();
        bay["right_open_angle"] = e.right_open_angle->value();
        bay["right_close_angle"] = e.right_close_angle->value();
        bay["servo_speed"] = e.servo_speed->value();
        bays.append(bay);
    }
    root["bays"] = bays;
    pending_rpc_action_ = "save_hardware";
    setStatus(QString::fromUtf8("正在写入下位机 Flash..."));
    bridge_->requestMcuRpc(QString::fromUtf8(
        QJsonDocument(root).toJson(QJsonDocument::Compact)));
}

void HardwareConfigPage::restoreHardwareDefaults() {
    loadHardwareDefaults();
    if (!bridge_) return;
    pending_rpc_action_ = "defaults";
    setStatus(QString::fromUtf8("正在恢复下位机默认硬件配置..."));
    bridge_->requestMcuRpc(R"({"cmd":"rpc","device":"config","op":"defaults"})");
}

void HardwareConfigPage::restartLowerComputer() {
    if (!bridge_) return;
    if (!ConfirmDialog::ask(this, QString::fromUtf8("重启下位机"),
                            QString::fromUtf8("确认重启下位机控制板?"))) {
        return;
    }
    pending_rpc_action_ = "reset";
    setStatus(QString::fromUtf8("正在请求下位机重启..."));
    bridge_->requestMcuRpc(R"({"cmd":"rpc","device":"system","op":"reset"})");
}

void HardwareConfigPage::requestTofSnapshot() {
    if (!bridge_) return;
    pending_rpc_action_ = "tof_snapshot";
    setStatus(QString::fromUtf8("Reading TOF distance once..."));
    bridge_->requestMcuRpc(R"({"cmd":"rpc","device":"tof","op":"snapshot"})");
}

void HardwareConfigPage::updateTofDistanceLabels(const QJsonObject& obj) {
    const int stale_mask = obj.value("stale_mask").toInt(0);
    const char* keys[4] = {"fl", "fr", "rl", "rr"};
    for (int i = 0; i < 4; ++i) {
        setTofDistanceLabel(i, obj.value(keys[i]).toInt(0), (stale_mask & (1 << i)) != 0);
    }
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
    if (!success) {
        if (pending_rpc_action_ == "servo_angle_diag") {
            servo_angle_read_had_error_ = true;
            setStatus(QString::fromUtf8("舵机 %1 读取失败: %2")
                          .arg(active_servo_angle_id_)
                          .arg(detail.isEmpty() ? QString::fromUtf8("no response") : detail),
                      true);
            requestNextServoCurrentAngle();
            return;
        }
        setStatus(detail.isEmpty() ? QString::fromUtf8("MCU RPC 执行失败") : detail, true);
        return;
    }
    if (pending_rpc_action_ == "save_hardware") {
        setStatus(QString::fromUtf8("硬件配置已写入下位机 Flash，重启下位机后生效"));
        return;
    }
    if (pending_rpc_action_ == "defaults") {
        setStatus(QString::fromUtf8("已恢复默认配置，保存并重启后生效"));
        return;
    }
    if (pending_rpc_action_ == "reset") {
        setStatus(QString::fromUtf8("已发送下位机重启请求"));
        return;
    }
    if (pending_rpc_action_ == "tof_snapshot") {
        const auto doc = QJsonDocument::fromJson(response_json.toUtf8());
        if (doc.isObject()) {
            const auto obj = doc.object();
            if (obj.value("type").toString() == "tof_snapshot") {
                updateTofDistanceLabels(obj);
                setStatus(QString::fromUtf8("TOF distance snapshot updated"));
                return;
            }
        }
        setStatus(QString::fromUtf8("TOF snapshot response format error"), true);
        return;
    }
    if (pending_rpc_action_ == "servo_angle_diag") {
        const auto doc = QJsonDocument::fromJson(response_json.toUtf8());
        if (doc.isObject()) {
            const auto obj = doc.object();
            if (obj.value("type").toString() == "rpc"
                && obj.value("device").toString() == "servo"
                && obj.value("op").toString() == "diag"
                && obj.value("ok").toInt(0) == 1) {
                updateServoCurrentAngleLabel(obj.value("id").toInt(active_servo_angle_id_), obj);
            } else {
                servo_angle_read_had_error_ = true;
            }
        } else {
            servo_angle_read_had_error_ = true;
        }
        requestNextServoCurrentAngle();
        return;
    }
    if (pending_rpc_action_ != "get") {
        return;
    }
    const auto doc = QJsonDocument::fromJson(response_json.toUtf8());
    if (!doc.isObject()) {
        setStatus(QString::fromUtf8("下位机返回格式不是配置对象"), true);
        return;
    }
    const auto obj = doc.object();
    if (obj.value("type").toString() != "cfg") {
        setStatus(QString::fromUtf8("下位机返回的不是硬件配置"), true);
        return;
    }
    if (door_delay_ms_) {
        door_delay_ms_->setValue(obj.value("door_delay_ms").toInt(300));
    }
    if (tof_stop_mm_) {
        tof_stop_mm_->setValue(obj.value("tof_stop_mm").toInt(450));
    }
    const auto bays = obj.value("bays").toArray();
    for (int index = 0; index < bays.size() && index < 4; ++index) {
        const auto bay = bays[index].toObject();
        auto& e = bay_editors_[index];
        e.motor_id->setValue(bay.value("motor_id").toInt(index + 1));
        e.motor_dir->setCurrentIndex(bay.value("motor_dir").toInt(0) == 0 ? 0 : 1);
        e.motor_pulses->setValue(bay.value("motor_pulses").toInt(10000));
        e.motor_speed->setValue(bay.value("motor_speed").toInt(1200));
        e.left_servo_id->setValue(bay.value("left_servo_id").toInt(index * 2 + 1));
        e.right_servo_id->setValue(bay.value("right_servo_id").toInt(index * 2 + 2));
        e.left_open_angle->setValue(bay.value("left_open_angle").toInt(210));
        e.left_close_angle->setValue(bay.value("left_close_angle").toInt(180));
        e.right_open_angle->setValue(bay.value("right_open_angle").toInt(210));
        e.right_close_angle->setValue(bay.value("right_close_angle").toInt(180));
        e.servo_speed->setValue(bay.value("servo_speed").toInt(800));
    }
    setStatus(QString::fromUtf8("已读取下位机硬件配置"));
}

void HardwareConfigPage::setStatus(const QString& text, bool warn) {
    if (!status_) return;
    status_->setText(text);
    status_->setStyleSheet(QString("color:%1;").arg(
        warn ? QColor("#b45309").name() : kTextDim.name()));
}

} // namespace agv::ui
