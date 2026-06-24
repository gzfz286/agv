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
constexpr int kMd2865SpeedMax = 240000;
constexpr int kLaserCount = 7;
constexpr int kDensoTickMs = 10;
constexpr int kDensoMaxTicks = 60000;
const std::array<const char*, kLaserCount> kLaserLabels = {
    "平台", "1仓", "2仓", "3仓", "4仓", "5仓", "6仓"
};

int ticksFromMs(int ms) {
    if (ms <= 0) return 1;
    return (ms + kDensoTickMs - 1) / kDensoTickMs;
}

int msFromTicks(int ticks) {
    if (ticks <= 0) return kDensoTickMs;
    return ticks * kDensoTickMs;
}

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

void configureActionTimeSpin(QSpinBox* spin) {
    if (!spin) return;
    spin->setRange(kDensoTickMs, kDensoMaxTicks * kDensoTickMs);
    spin->setSuffix(" ms");
    spin->setSingleStep(1000);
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

QLabel* makeSectionLabel(const QString& text) {
    auto* label = new QLabel(text);
    label->setStyleSheet(QString("color:%1; font-weight:700; padding-top:4px;")
        .arg(kText.name()));
    return label;
}

QJsonArray xyzJogSpeedArray(const std::array<QSpinBox*, 3>& spins) {
    QJsonArray arr;
    const int x = spins[0] ? spins[0]->value() : kMd2865SpeedMax;
    const int y = spins[1] ? spins[1]->value() : kMd2865SpeedMax;
    const int zz = spins[2] ? spins[2]->value() : kMd2865SpeedMax;
    arr.append(x);
    arr.append(y);
    arr.append(zz);
    arr.append(zz);
    return arr;
}

void setSpinArray4(const QJsonArray& arr, const std::array<QSpinBox*, 4>& spins) {
    for (int i = 0; i < static_cast<int>(spins.size()) && i < arr.size(); ++i) {
        if (spins[i]) spins[i]->setValue(arr[i].toInt(0));
    }
}

int firstNonZeroAxisValue(const QJsonArray& arr, const int axis_index) {
    if (axis_index < 0) return 0;
    for (int row = 0; row < arr.size(); ++row) {
        const auto values = arr[row].toArray();
        if (values.isEmpty()) {
            if (row == 0 && axis_index < arr.size()) {
                const int value = arr[axis_index].toInt(0);
                if (value != 0) return value;
            }
            continue;
        }
        if (axis_index < values.size()) {
            const int value = values[axis_index].toInt(0);
            if (value != 0) return value;
        }
    }
    return 0;
}

void setXyzJogSpeedArray(const QJsonArray& arr, const std::array<QSpinBox*, 3>& spins) {
    const int defaults[3] = {kMd2865SpeedMax, kMd2865SpeedMax, kMd2865SpeedMax};
    for (int i = 0; i < static_cast<int>(spins.size()); ++i) {
        if (!spins[i]) continue;
        const int source_index = i;
        spins[i]->setValue(arr.size() > source_index ? arr[source_index].toInt(defaults[i]) : defaults[i]);
    }
}

void setDoorSpinArray(const QJsonObject& cfg, const char* key,
                      QSpinBox* upper, QSpinBox* lower, int fallback) {
    const auto arr = cfg.value(key).toArray();
    if (upper) upper->setValue(arr.size() > 0 ? arr[0].toInt(fallback) : fallback);
    if (lower) lower->setValue(arr.size() > 1 ? arr[1].toInt(fallback) : fallback);
}

int doorOpenPositionFromConfig(const QJsonObject& cfg, const char* scalar_key,
                               int door_index, int fallback) {
    if (cfg.contains(scalar_key)) return cfg.value(scalar_key).toInt(fallback);
    const auto positions = cfg.value("door_open_position").toArray();
    if (positions.size() > door_index) return positions[door_index].toInt(fallback);
    const auto turns = cfg.value("door_open_turns").toArray();
    const auto pulses = cfg.value("door_open_pulses").toArray();
    const int turn = turns.size() > door_index ? turns[door_index].toInt(0) : 0;
    const int pulse = pulses.size() > door_index ? pulses[door_index].toInt(0) : 0;
    return (turn << 16) | (pulse & 0xFFFF);
}
} // namespace

HardwareConfigPage::HardwareConfigPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(0, 12, 0, 0);
    root->setSpacing(0);
    root->addWidget(makeHardwareConfigCard(), 1);

    if (bridge_) {
        connect(bridge_, &RosBridge::mcuRpcResultForRequest,
                this, &HardwareConfigPage::onMcuRpcResult);
    }
    loadHardwareDefaults();
}

int HardwareConfigPage::doorOpenPositionFromEditors(
    const DensoCabinEditors::DoorMotionEditors& editors) {
    if (editors.open_position) return editors.open_position->value();
    const int turns = editors.open_turns ? editors.open_turns->value() : 0;
    const int pulses = editors.open_pulses ? editors.open_pulses->value() : 0;
    return (turns << 16) | (pulses & 0xFFFF);
}

void HardwareConfigPage::setDoorOpenPositionEditors(
    DensoCabinEditors::DoorMotionEditors& editors, int position) {
    if (position < 0) position = 0;
    if (editors.open_position) editors.open_position->setValue(position);
    if (editors.open_turns) editors.open_turns->setValue((position >> 16) & 0xFFFF);
    if (editors.open_pulses) editors.open_pulses->setValue(position & 0xFFFF);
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

    addSpinRow(0, 0, QString::fromUtf8("A1/B1 运动轴485"), denso_.rs485_drive_uart, 1, 5, 2);
    addSpinRow(0, 1, QString::fromUtf8("A2/B2 TOF/激光485"), denso_.rs485_tof_uart, 1, 5, 5);
    addSpinRow(1, 0, QString::fromUtf8("上门地址"), denso_.door_upper_addr, 1, 247, 11);
    addSpinRow(1, 1, QString::fromUtf8("下门地址"), denso_.door_lower_addr, 1, 247, 12);
    addSpinRow(2, 0, QString::fromUtf8("X 地址"), denso_.xyz_x_addr, 1, 247, 1);
    addSpinRow(2, 1, QString::fromUtf8("Y 地址"), denso_.xyz_y_addr, 1, 247, 2);
    addSpinRow(3, 0, QString::fromUtf8("Z1 地址"), denso_.xyz_z1_addr, 1, 247, 3);
    addSpinRow(3, 1, QString::fromUtf8("Z2 地址"), denso_.xyz_z2_addr, 1, 247, 4);
    addSpinRow(4, 0, QString::fromUtf8("平台激光地址"), denso_.tof_cabin_end_addr, 1, 247, 7);
    addSpinRow(4, 1, QString::fromUtf8("公共无刷速度"), denso_.bldc_speed_mv, 0, 60000, 2500);
    addSpinRow(5, 0, QString::fromUtf8("TOF有料 mm"), denso_.tof_present_mm, 0, 5000, 350);
    addSpinRow(5, 1, QString::fromUtf8("TOF完全到位 mm"), denso_.tof_full_mm, 0, 5000, 80);
    addSpinRow(6, 0, QString::fromUtf8("TOF左误差 mm"), denso_.tof_present_left_tol_mm, 0, 1000, 5);
    addSpinRow(6, 1, QString::fromUtf8("TOF右误差 mm"), denso_.tof_present_right_tol_mm, 0, 1000, 5);
    addSpinRow(7, 0, QString::fromUtf8("TOF清空 mm"), denso_.tof_clear_mm, 0, 5000, 600);
    addSpinRow(7, 1, QString::fromUtf8("稳定采样"), denso_.stable_samples, 1, 100, 3);

    addSpinRow(8, 0, QString::fromUtf8("A1/B1 仓门485"), denso_.rs485_door_uart, 1, 5, 2);

    denso_.laser_addr[0] = denso_.tof_cabin_end_addr;
    denso_.laser_present_mm[0] = denso_.tof_present_mm;
    denso_.laser_present_left_tol_mm[0] = denso_.tof_present_left_tol_mm;
    denso_.laser_present_right_tol_mm[0] = denso_.tof_present_right_tol_mm;
    denso_.laser_clear_mm[0] = denso_.tof_clear_mm;

    outer->addWidget(makeSectionLabel(QString::fromUtf8("仓内激光传感器")));
    auto* laserGrid = new QGridLayout;
    laserGrid->setHorizontalSpacing(10);
    laserGrid->setVerticalSpacing(6);
    outer->addLayout(laserGrid);
    laserGrid->addWidget(makeFieldLabel(QString::fromUtf8("位置")), 0, 0);
    laserGrid->addWidget(makeFieldLabel(QString::fromUtf8("地址")), 0, 1);
    laserGrid->addWidget(makeFieldLabel(QString::fromUtf8("入仓到位 mm")), 0, 2);
    laserGrid->addWidget(makeFieldLabel(QString::fromUtf8("左误差")), 0, 3);
    laserGrid->addWidget(makeFieldLabel(QString::fromUtf8("右误差")), 0, 4);
    laserGrid->addWidget(makeFieldLabel(QString::fromUtf8("工件到位平台位置")), 0, 5);
    laserGrid->addWidget(makeFieldLabel(QString::fromUtf8("左误差")), 0, 6);
    laserGrid->addWidget(makeFieldLabel(QString::fromUtf8("右误差")), 0, 7);
    laserGrid->addWidget(makeFieldLabel(QString::fromUtf8("清空 mm")), 0, 8);
    for (int i = 1; i < kLaserCount; ++i) {
        laserGrid->addWidget(makeFieldLabel(QString::fromUtf8(kLaserLabels[i])), i, 0);
        denso_.laser_addr[i] = makeSpin(1, 247, i);
        denso_.laser_present_mm[i] = makeSpin(0, 5000, 350);
        denso_.laser_present_left_tol_mm[i] = makeSpin(0, 1000, 5);
        denso_.laser_present_right_tol_mm[i] = makeSpin(0, 1000, 5);
        denso_.slot_to_platform_present_mm[i - 1] = makeSpin(0, 5000, 350);
        denso_.slot_to_platform_present_left_tol_mm[i - 1] = makeSpin(0, 1000, 5);
        denso_.slot_to_platform_present_right_tol_mm[i - 1] = makeSpin(0, 1000, 5);
        denso_.laser_clear_mm[i] = makeSpin(0, 5000, 600);
        laserGrid->addWidget(denso_.laser_addr[i], i, 1);
        laserGrid->addWidget(denso_.laser_present_mm[i], i, 2);
        laserGrid->addWidget(denso_.laser_present_left_tol_mm[i], i, 3);
        laserGrid->addWidget(denso_.laser_present_right_tol_mm[i], i, 4);
        laserGrid->addWidget(denso_.slot_to_platform_present_mm[i - 1], i, 5);
        laserGrid->addWidget(denso_.slot_to_platform_present_left_tol_mm[i - 1], i, 6);
        laserGrid->addWidget(denso_.slot_to_platform_present_right_tol_mm[i - 1], i, 7);
        laserGrid->addWidget(denso_.laser_clear_mm[i], i, 8);
    }

    outer->addWidget(makeSectionLabel(QString::fromUtf8("目标位置脉冲")));
    auto* positionGrid = new QGridLayout;
    positionGrid->setHorizontalSpacing(10);
    positionGrid->setVerticalSpacing(6);
    outer->addLayout(positionGrid);
    const QStringList axisLabels = {
        QString::fromUtf8("X"),
        QString::fromUtf8("Y"),
        QString::fromUtf8("Z1"),
        QString::fromUtf8("Z2"),
    };
    positionGrid->addWidget(makeFieldLabel(QString::fromUtf8("位置")), 0, 0);
    for (int axis = 0; axis < 4; ++axis) {
        positionGrid->addWidget(makeFieldLabel(axisLabels[axis]), 0, axis + 1);
    }
    auto addPositionRow = [positionGrid](int row, const QString& label,
                                         std::array<QSpinBox*, 4>& editors) {
        positionGrid->addWidget(makeFieldLabel(label), row, 0);
        for (int axis = 0; axis < 4; ++axis) {
            editors[axis] = makeSpin(-2000000000, 2000000000, 0);
            positionGrid->addWidget(editors[axis], row, axis + 1);
        }
    };
    addPositionRow(1, QString::fromUtf8("上门对接"), denso_.door_positions[0]);
    addPositionRow(2, QString::fromUtf8("下门对接"), denso_.door_positions[1]);
    for (int slot = 0; slot < 6; ++slot) {
        addPositionRow(slot + 3, QString::fromUtf8("%1仓位置").arg(slot + 1),
                       denso_.slot_positions[slot]);
    }

    outer->addWidget(makeSectionLabel(QString::fromUtf8("门电机动作参数")));
    auto addDoorOpenPositionRow = [positionGrid](int row, const QString& label,
                                                 DensoCabinEditors::DoorMotionEditors& editors,
                                                 QSpinBox*& alias) {
        positionGrid->addWidget(makeFieldLabel(label), row, 0);
        editors.open_position = makeSpin(0, 2000000000, 0);
        alias = editors.open_position;
        positionGrid->addWidget(editors.open_position, row, 1, 1, 2);
    };
    addDoorOpenPositionRow(9, QString::fromUtf8("上门开门位置"), denso_.door_motion[0],
                           denso_.door_open_positions[0]);
    addDoorOpenPositionRow(10, QString::fromUtf8("下门开门位置"), denso_.door_motion[1],
                           denso_.door_open_positions[1]);

    auto* doorMotionGrid = new QGridLayout;
    doorMotionGrid->setHorizontalSpacing(10);
    doorMotionGrid->setVerticalSpacing(6);
    outer->addLayout(doorMotionGrid);
    const QStringList doorLabels = {QString::fromUtf8("上门"), QString::fromUtf8("下门")};
    auto addDoorMotionRow = [doorMotionGrid, &doorLabels](int door,
        DensoCabinEditors::DoorMotionEditors& editors) {
        const int row = door * 2;
        doorMotionGrid->addWidget(makeSectionLabel(doorLabels[door]), row, 0, 1, 8);
        const struct Field {
            const char* label;
            QSpinBox** target;
            int minv;
            int maxv;
            int value;
        } fields[] = {
            {"关圈", &editors.close_turns, 0, 65535, 0},
            {"关余脉冲", &editors.close_pulses, 0, 65535, 0},
            {"速度", &editors.speed, 0, kMd2865SpeedMax, 300},
            {"加速", &editors.accel, 0, kMd2865SpeedMax, 100},
            {"减速", &editors.decel, 0, kMd2865SpeedMax, 100},
            {"超时", &editors.timeout_ticks, 1, 60000, 1000},
        };
        for (int i = 0; i < 6; ++i) {
            *fields[i].target = makeSpin(fields[i].minv, fields[i].maxv, fields[i].value);
            doorMotionGrid->addWidget(makeFieldLabel(QString::fromUtf8(fields[i].label)),
                                      row + 1, i * 2);
            doorMotionGrid->addWidget(*fields[i].target, row + 1, i * 2 + 1);
        }
    };
    addDoorMotionRow(0, denso_.door_motion[0]);
    addDoorMotionRow(1, denso_.door_motion[1]);

    outer->addWidget(makeSectionLabel(QString::fromUtf8("XYZZ 运动参数")));
    auto* xyzGrid = new QGridLayout;
    xyzGrid->setHorizontalSpacing(12);
    xyzGrid->setVerticalSpacing(8);
    outer->addLayout(xyzGrid);
    auto addXyzSpinRow = [xyzGrid](int row, int col, const QString& label, QSpinBox*& spin,
                                   int min, int max, int value) {
        spin = makeSpin(min, max, value);
        xyzGrid->addWidget(makeFieldLabel(label), row, col * 2);
        xyzGrid->addWidget(spin, row, col * 2 + 1);
    };
    addXyzSpinRow(0, 0, QString::fromUtf8("回原速度"), denso_.xyz_home_speed, 1, kMd2865SpeedMax, 6000);
    addXyzSpinRow(0, 1, QString::fromUtf8("回原超时"), denso_.xyz_home_timeout_ticks, 1, 60000, 6000);
    const QStringList jogSpeedLabels = {
        QString::fromUtf8("X点动速度"),
        QString::fromUtf8("Y点动速度"),
        QString::fromUtf8("ZZ点动速度"),
    };
    for (int axis = 0; axis < static_cast<int>(denso_.xyz_jog_speed.size()); ++axis) {
        denso_.xyz_jog_speed[axis] = makeSpin(1, kMd2865SpeedMax, kMd2865SpeedMax);
        xyzGrid->addWidget(makeFieldLabel(jogSpeedLabels[axis]), 1, axis * 2);
        xyzGrid->addWidget(denso_.xyz_jog_speed[axis], 1, axis * 2 + 1);
    }
    addXyzSpinRow(2, 0, QString::fromUtf8("移动超时"), denso_.xyz_move_timeout_ticks, 1, 60000, 3000);
    addXyzSpinRow(2, 1, QString::fromUtf8("位置容差"), denso_.xyz_position_tolerance, 0, 100000, 20);
    addXyzSpinRow(3, 0, QString::fromUtf8("零速阈值"), denso_.xyz_speed_zero_threshold, 0, 100000, 5);
    addXyzSpinRow(3, 1, QString::fromUtf8("Y中位"), denso_.y_mid_position, -2000000000, 2000000000, 0);
    addXyzSpinRow(4, 0, QString::fromUtf8("Y+仓位"), denso_.y_plus_position, -2000000000, 2000000000, 0);
    addXyzSpinRow(4, 1, QString::fromUtf8("Y-样柜"), denso_.y_minus_position, -2000000000, 2000000000, 0);
    addXyzSpinRow(5, 0, QString::fromUtf8("ZZ抬升脉冲"), denso_.z_lift_pulses, 0, 2000000, 180000);

    outer->addWidget(makeSectionLabel(QString::fromUtf8("取放样动作时间")));
    auto* actionTimeGrid = new QGridLayout;
    actionTimeGrid->setHorizontalSpacing(12);
    actionTimeGrid->setVerticalSpacing(8);
    outer->addLayout(actionTimeGrid);
    auto addActionTimeSpinRow = [actionTimeGrid](int row, int col, const QString& label,
                                        QSpinBox*& spin, int min, int max, int value) {
        spin = makeSpin(min, max, value);
        configureActionTimeSpin(spin);
        actionTimeGrid->addWidget(makeFieldLabel(label), row, col * 2);
        actionTimeGrid->addWidget(spin, row, col * 2 + 1);
    };
    addActionTimeSpinRow(0, 0, QString::fromUtf8("样柜到平台滚轮时间"), denso_.conveyor_to_platform_timeout_ticks, 1, 60000, 3000);
    addActionTimeSpinRow(0, 1, QString::fromUtf8("平台到仓滚轮时间"), denso_.platform_to_slot_timeout_ticks, 1, 60000, 3000);
    addActionTimeSpinRow(1, 0, QString::fromUtf8("仓到平台滚轮时间"), denso_.slot_to_platform_timeout_ticks, 1, 60000, 3000);
    addActionTimeSpinRow(1, 1, QString::fromUtf8("平台到样柜滚轮时间"), denso_.platform_to_conveyor_timeout_ticks, 1, 60000, 3000);
    addActionTimeSpinRow(2, 0, QString::fromUtf8("电动卡扣动作时间"), denso_.electric_latch_action_ticks, 1, 60000, 1000);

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

    auto* tofGrid = new QGridLayout;
    tofGrid->setHorizontalSpacing(10);
    tofGrid->setVerticalSpacing(6);
    auto* btnReadTof = new TouchButton(QString::fromUtf8("读取 TOF"), TouchButton::Ghost);
    btnReadTof->setMinimumHeight(kButtonHBig);
    tofGrid->addWidget(btnReadTof, 0, 0, 1, 2);
    for (int i = 0; i < kLaserCount; ++i) {
        const int row = 1 + i / 4;
        const int col = (i % 4) * 2;
        tofGrid->addWidget(makeFieldLabel(QString::fromUtf8(kLaserLabels[i])), row, col);
        tof_distance_labels_[i] = new QLabel(QString::fromUtf8("--"));
        tof_distance_labels_[i]->setMinimumHeight(30);
        tof_distance_labels_[i]->setStyleSheet(QString(
            "color:%1; background:#f8fafc; border:1px solid %2;"
            " border-radius:6px; padding:4px 8px;")
            .arg(kText.name(), kBorder.name()));
        tofGrid->addWidget(tof_distance_labels_[i], row, col + 1);
    }
    outer->addLayout(tofGrid);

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
    mcu_rpc_status_label_ = new QLabel;
    mcu_rpc_status_label_->setWordWrap(true);
    mcu_rpc_status_label_->setMinimumHeight(38);
    setHardwareConfigStatus(QString::fromUtf8("下位机配置状态：待读取"));
    cardRoot->addWidget(mcu_rpc_status_label_);
    cardRoot->addLayout(buttons);

    connect(btnRead, &TouchButton::clicked, this, &HardwareConfigPage::requestHardwareConfig);
    connect(btnSave, &TouchButton::clicked, this, &HardwareConfigPage::saveHardwareConfig);
    connect(btnDefaults, &TouchButton::clicked, this, &HardwareConfigPage::restoreHardwareDefaults);
    connect(btnReset, &TouchButton::clicked, this, &HardwareConfigPage::restartLowerComputer);
    connect(btnReadTof, &TouchButton::clicked, this, &HardwareConfigPage::requestTofSnapshot);

    return card;
}

void HardwareConfigPage::loadHardwareDefaults() {
    if (denso_.rs485_drive_uart) denso_.rs485_drive_uart->setValue(2);
    if (denso_.rs485_tof_uart) denso_.rs485_tof_uart->setValue(5);
    if (denso_.door_upper_addr) denso_.door_upper_addr->setValue(11);
    if (denso_.door_lower_addr) denso_.door_lower_addr->setValue(12);
    if (denso_.xyz_x_addr) denso_.xyz_x_addr->setValue(1);
    if (denso_.xyz_y_addr) denso_.xyz_y_addr->setValue(2);
    if (denso_.xyz_z1_addr) denso_.xyz_z1_addr->setValue(3);
    if (denso_.xyz_z2_addr) denso_.xyz_z2_addr->setValue(4);
    laser_addr_cache_ = {{7, 1, 2, 3, 4, 5, 6}};
    for (int i = 0; i < static_cast<int>(laser_addr_cache_.size()); ++i) {
        if (denso_.laser_addr[i]) denso_.laser_addr[i]->setValue(laser_addr_cache_[i]);
    }
    if (denso_.bldc_speed_mv) denso_.bldc_speed_mv->setValue(2500);
    if (denso_.tof_full_mm) denso_.tof_full_mm->setValue(80);
    for (int i = 0; i < static_cast<int>(laser_addr_cache_.size()); ++i) {
        if (denso_.laser_present_mm[i]) denso_.laser_present_mm[i]->setValue(350);
        if (denso_.laser_present_left_tol_mm[i]) denso_.laser_present_left_tol_mm[i]->setValue(5);
        if (denso_.laser_present_right_tol_mm[i]) denso_.laser_present_right_tol_mm[i]->setValue(5);
        if (denso_.laser_clear_mm[i]) denso_.laser_clear_mm[i]->setValue(600);
    }
    for (int i = 0; i < static_cast<int>(denso_.slot_to_platform_present_mm.size()); ++i) {
        if (denso_.slot_to_platform_present_mm[i]) denso_.slot_to_platform_present_mm[i]->setValue(350);
        if (denso_.slot_to_platform_present_left_tol_mm[i]) denso_.slot_to_platform_present_left_tol_mm[i]->setValue(5);
        if (denso_.slot_to_platform_present_right_tol_mm[i]) denso_.slot_to_platform_present_right_tol_mm[i]->setValue(5);
    }
    if (denso_.stable_samples) denso_.stable_samples->setValue(3);
    if (denso_.rs485_door_uart) denso_.rs485_door_uart->setValue(2);
    for (auto& row : denso_.door_positions) {
        for (auto* spin : row) {
            if (spin) spin->setValue(0);
        }
    }
    for (auto& row : denso_.slot_positions) {
        for (auto* spin : row) {
            if (spin) spin->setValue(0);
        }
    }
    for (auto& door : denso_.door_motion) {
        if (door.open_position) door.open_position->setValue(0);
        if (door.open_turns) door.open_turns->setValue(0);
        if (door.open_pulses) door.open_pulses->setValue(0);
        if (door.close_turns) door.close_turns->setValue(0);
        if (door.close_pulses) door.close_pulses->setValue(0);
        if (door.speed) door.speed->setValue(300);
        if (door.accel) door.accel->setValue(100);
        if (door.decel) door.decel->setValue(100);
        if (door.timeout_ticks) door.timeout_ticks->setValue(1000);
    }
    if (denso_.xyz_home_speed) denso_.xyz_home_speed->setValue(6000);
    for (auto* spin : denso_.xyz_jog_speed) {
        if (spin) spin->setValue(kMd2865SpeedMax);
    }
    if (denso_.xyz_home_timeout_ticks) denso_.xyz_home_timeout_ticks->setValue(6000);
    if (denso_.xyz_move_timeout_ticks) denso_.xyz_move_timeout_ticks->setValue(3000);
    if (denso_.xyz_position_tolerance) denso_.xyz_position_tolerance->setValue(20);
    if (denso_.xyz_speed_zero_threshold) denso_.xyz_speed_zero_threshold->setValue(5);
    if (denso_.z_lift_pulses) denso_.z_lift_pulses->setValue(180000);
    if (denso_.y_mid_position) denso_.y_mid_position->setValue(0);
    if (denso_.y_plus_position) denso_.y_plus_position->setValue(0);
    if (denso_.y_minus_position) denso_.y_minus_position->setValue(0);
    if (denso_.conveyor_to_platform_timeout_ticks) denso_.conveyor_to_platform_timeout_ticks->setValue(10000);
    if (denso_.platform_to_slot_timeout_ticks) denso_.platform_to_slot_timeout_ticks->setValue(10000);
    if (denso_.slot_to_platform_timeout_ticks) denso_.slot_to_platform_timeout_ticks->setValue(10000);
    if (denso_.platform_to_conveyor_timeout_ticks) denso_.platform_to_conveyor_timeout_ticks->setValue(10000);
    if (denso_.electric_latch_action_ticks) denso_.electric_latch_action_ticks->setValue(10000);
    setChecksFromMask(denso_.home_polarity, 0x0F);
    setChecksFromMask(denso_.roller_dir_invert, 0);
    for (auto* label : tof_distance_labels_) {
        if (label) label->setText(QString::fromUtf8("--"));
    }
}

void HardwareConfigPage::requestHardwareConfig() {
    if (!bridge_) {
        setHardwareConfigStatus(QString::fromUtf8("下位机配置状态：ROS 桥未连接，无法读取"), true);
        return;
    }
    if (!beginMcuRpcAction("get")) return;
    setHardwareConfigStatus(QString::fromUtf8("正在读取下位机配置..."));
    QJsonObject root;
    root["cmd"] = "rpc";
    root["device"] = "config";
    root["op"] = "get";
    sendHardwareMcuRpc(root);
}

void HardwareConfigPage::saveHardwareConfig() {
    if (!bridge_ || !denso_.rs485_drive_uart) {
        setHardwareConfigStatus(QString::fromUtf8("下位机配置状态：页面未连接到 ROS 桥，无法保存"), true);
        return;
    }
    if (!beginMcuRpcAction("save_denso_config")) return;
    notifyHardwareConfigSaving();

    QJsonArray xyz_addr;
    xyz_addr.append(denso_.xyz_x_addr->value());
    xyz_addr.append(denso_.xyz_y_addr->value());
    xyz_addr.append(denso_.xyz_z1_addr->value());
    xyz_addr.append(denso_.xyz_z2_addr->value());

    QJsonArray door_addr;
    door_addr.append(denso_.door_upper_addr->value());
    door_addr.append(denso_.door_lower_addr->value());

    QJsonArray laserAddr;
    QJsonArray laserPresent;
    QJsonArray laserPresentLeftTol;
    QJsonArray laserPresentRightTol;
    QJsonArray laserClear;
    for (int i = 0; i < static_cast<int>(laser_addr_cache_.size()); ++i) {
        if (denso_.laser_addr[i]) {
            laser_addr_cache_[i] = denso_.laser_addr[i]->value();
        }
        laserAddr.append(laser_addr_cache_[i]);
        laserPresent.append(denso_.laser_present_mm[i] ? denso_.laser_present_mm[i]->value() : 350);
        laserPresentLeftTol.append(denso_.laser_present_left_tol_mm[i] ? denso_.laser_present_left_tol_mm[i]->value() : 5);
        laserPresentRightTol.append(denso_.laser_present_right_tol_mm[i] ? denso_.laser_present_right_tol_mm[i]->value() : 5);
        laserClear.append(denso_.laser_clear_mm[i] ? denso_.laser_clear_mm[i]->value() : 600);
    }
    QJsonArray slotToPlatformPresent;
    QJsonArray slotToPlatformPresentLeftTol;
    QJsonArray slotToPlatformPresentRightTol;
    for (int i = 0; i < static_cast<int>(denso_.slot_to_platform_present_mm.size()); ++i) {
        slotToPlatformPresent.append(
            denso_.slot_to_platform_present_mm[i] ? denso_.slot_to_platform_present_mm[i]->value() : 350);
        slotToPlatformPresentLeftTol.append(
            denso_.slot_to_platform_present_left_tol_mm[i] ? denso_.slot_to_platform_present_left_tol_mm[i]->value() : 5);
        slotToPlatformPresentRightTol.append(
            denso_.slot_to_platform_present_right_tol_mm[i] ? denso_.slot_to_platform_present_right_tol_mm[i]->value() : 5);
    }

    auto makeSetChunk = []() {
        QJsonObject chunk;
        chunk["cmd"] = "rpc";
        chunk["device"] = "config";
        chunk["op"] = "set";
        return chunk;
    };

    pending_save_chunks_.clear();
    QJsonObject chunk = makeSetChunk();
    chunk["rs485_drive_uart"] = denso_.rs485_drive_uart->value();
    chunk["rs485_laser_uart"] = denso_.rs485_tof_uart->value();
    chunk["rs485_door_uart"] = denso_.rs485_door_uart->value();
    chunk["door_addr"] = door_addr;
    chunk["xyz_addr"] = xyz_addr;
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["laser_addr"] = laserAddr;
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["laser_present_mm"] = laserPresent;
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["laser_present_left_tol_mm"] = laserPresentLeftTol;
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["laser_present_right_tol_mm"] = laserPresentRightTol;
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["laser_clear_mm"] = laserClear;
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["bldc_speed_mv"] = denso_.bldc_speed_mv->value();
    chunk["stable_samples"] = denso_.stable_samples->value();
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["slot_to_platform_present_mm"] = slotToPlatformPresent;
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["slot_to_platform_present_left_tol_mm"] = slotToPlatformPresentLeftTol;
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["slot_to_platform_present_right_tol_mm"] = slotToPlatformPresentRightTol;
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["door_upper_open_position"] = doorOpenPositionFromEditors(denso_.door_motion[0]);
    chunk["door_lower_open_position"] = doorOpenPositionFromEditors(denso_.door_motion[1]);
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["door_upper_close_turns"] = denso_.door_motion[0].close_turns->value();
    chunk["door_upper_close_pulses"] = denso_.door_motion[0].close_pulses->value();
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["door_lower_close_turns"] = denso_.door_motion[1].close_turns->value();
    chunk["door_lower_close_pulses"] = denso_.door_motion[1].close_pulses->value();
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["door_upper_speed"] = denso_.door_motion[0].speed->value();
    chunk["door_upper_accel"] = denso_.door_motion[0].accel->value();
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["door_upper_decel"] = denso_.door_motion[0].decel->value();
    chunk["door_upper_timeout_ticks"] = denso_.door_motion[0].timeout_ticks->value();
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["door_lower_speed"] = denso_.door_motion[1].speed->value();
    chunk["door_lower_accel"] = denso_.door_motion[1].accel->value();
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["door_lower_decel"] = denso_.door_motion[1].decel->value();
    chunk["door_lower_timeout_ticks"] = denso_.door_motion[1].timeout_ticks->value();
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["xyz_home_speed"] = denso_.xyz_home_speed->value();
    chunk["xyz_jog_speed"] = xyzJogSpeedArray(denso_.xyz_jog_speed);
    chunk["xyz_home_timeout_ticks"] = denso_.xyz_home_timeout_ticks->value();
    chunk["xyz_move_timeout_ticks"] = denso_.xyz_move_timeout_ticks->value();
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["xyz_position_tolerance"] = denso_.xyz_position_tolerance->value();
    chunk["xyz_speed_zero_threshold"] = denso_.xyz_speed_zero_threshold->value();
    chunk["z_lift_pulses"] = denso_.z_lift_pulses->value();
    chunk["home_polarity_mask"] = maskFromChecks(denso_.home_polarity);
    chunk["roller_dir_invert_mask"] = maskFromChecks(denso_.roller_dir_invert);
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["y_mid_position"] = denso_.y_mid_position->value();
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["conveyor_to_platform_timeout_ticks"] = ticksFromMs(denso_.conveyor_to_platform_timeout_ticks->value());
    chunk["platform_to_slot_timeout_ticks"] = ticksFromMs(denso_.platform_to_slot_timeout_ticks->value());
    pending_save_chunks_.append(chunk);

    chunk = makeSetChunk();
    chunk["slot_to_platform_timeout_ticks"] = ticksFromMs(denso_.slot_to_platform_timeout_ticks->value());
    chunk["platform_to_conveyor_timeout_ticks"] = ticksFromMs(denso_.platform_to_conveyor_timeout_ticks->value());
    chunk["electric_latch_action_ticks"] = ticksFromMs(denso_.electric_latch_action_ticks->value());
    pending_save_chunks_.append(chunk);

    chunk = QJsonObject();
    chunk["cmd"] = "rpc";
    chunk["device"] = "config";
    chunk["op"] = "save";
    pending_save_chunks_.append(chunk);

    pending_save_chunk_total_ = pending_save_chunks_.size();
    sendNextHardwareSaveChunk();
}

void HardwareConfigPage::restoreHardwareDefaults() {
    loadHardwareDefaults();
    if (!bridge_) {
        setHardwareConfigStatus(QString::fromUtf8("已恢复页面默认值，但 ROS 桥未连接，未写入下位机"), true);
        return;
    }
    if (!beginMcuRpcAction("defaults")) return;
    setHardwareConfigStatus(QString::fromUtf8("正在恢复下位机默认配置..."));
    QJsonObject root;
    root["cmd"] = "rpc";
    root["device"] = "config";
    root["op"] = "defaults";
    sendHardwareMcuRpc(root);
}

void HardwareConfigPage::restartLowerComputer() {
    if (!bridge_) {
        setHardwareConfigStatus(QString::fromUtf8("下位机配置状态：ROS 桥未连接，无法发送重启"), true);
        return;
    }
    if (!ConfirmDialog::ask(this, QString::fromUtf8("重启下位机"),
                            QString::fromUtf8("确认重启下位机控制板?"))) {
        return;
    }
    if (!beginMcuRpcAction("reset")) return;
    setHardwareConfigStatus(QString::fromUtf8("正在发送重启下位机命令..."));
    QJsonObject root;
    root["cmd"] = "rpc";
    root["device"] = "system";
    root["op"] = "reset";
    sendHardwareMcuRpc(root);
}

void HardwareConfigPage::requestTofSnapshot() {
    if (!bridge_) {
        setHardwareConfigStatus(QString::fromUtf8("下位机配置状态：ROS 桥未连接，无法读取 TOF"), true);
        return;
    }
    if (!beginMcuRpcAction("tof_snapshot")) return;
    setHardwareConfigStatus(QString::fromUtf8("正在读取 TOF 距离..."));
    QJsonObject root;
    root["cmd"] = "rpc";
    root["device"] = "sensor";
    root["op"] = "laser_read_all";
    sendHardwareMcuRpc(root);
}

bool HardwareConfigPage::beginMcuRpcAction(const QString& action) {
    if (!pending_rpc_action_.isEmpty()) {
        setHardwareConfigStatus(
            QString::fromUtf8("下位机配置请求处理中，请稍后再试"), true);
        if (bridge_) {
            emit bridge_->notification(
                "warn", QString::fromUtf8("下位机配置请求处理中，请稍后再试"));
        }
        return false;
    }
    if (action != "save_denso_config") {
        pending_save_chunks_.clear();
        pending_save_chunk_total_ = 0;
    }
    pending_rpc_action_ = action;
    pending_rpc_request_json_.clear();
    return true;
}

void HardwareConfigPage::sendHardwareMcuRpc(const QJsonObject& root) {
    if (!bridge_) return;
    pending_rpc_request_json_ = QString::fromUtf8(
        QJsonDocument(root).toJson(QJsonDocument::Compact));
    bridge_->requestMcuRpc(pending_rpc_request_json_);
}

void HardwareConfigPage::sendNextHardwareSaveChunk() {
    if (pending_save_chunks_.isEmpty()) return;

    const int current = pending_save_chunk_total_ - pending_save_chunks_.size() + 1;
    const QJsonObject chunk = pending_save_chunks_.takeFirst();
    pending_rpc_action_ = "save_denso_config";
    setHardwareConfigStatus(
        QString::fromUtf8("正在分段保存硬件配置到下位机... (%1/%2)")
            .arg(current)
            .arg(pending_save_chunk_total_));
    sendHardwareMcuRpc(chunk);
}

void HardwareConfigPage::notifyHardwareConfigSaving() {
    setHardwareConfigStatus(QString::fromUtf8("正在保存硬件配置到下位机 Flash..."));
    if (!bridge_) return;
    emit bridge_->notification(
        "info", QString::fromUtf8("正在保存硬件配置到下位机 Flash..."));
}

void HardwareConfigPage::setHardwareConfigStatus(const QString& text, bool warning) {
    if (!mcu_rpc_status_label_) return;
    const QString fg = warning ? QString("#b91c1c") : kText.name();
    const QString bg = warning ? QString("#fef2f2") : QString("#ecfdf5");
    const QString border = warning ? QString("#fecaca") : QString("#bbf7d0");
    mcu_rpc_status_label_->setText(text);
    mcu_rpc_status_label_->setStyleSheet(QString(
        "QLabel { color:%1; background:%2; border:1px solid %3;"
        " border-radius:8px; padding:8px 10px; font-weight:600; }")
        .arg(fg, bg, border));
}

void HardwareConfigPage::updateTofDistanceLabels(const QJsonObject& obj) {
    const auto laser_mm = obj.value("laser_mm").toArray();
    if (!laser_mm.isEmpty()) {
        const bool stale = obj.value("stale").toBool(false);
        for (int i = 0; i < static_cast<int>(tof_distance_labels_.size()) && i < laser_mm.size(); ++i) {
            setTofDistanceLabel(i, laser_mm[i].toInt(0), stale);
        }
        for (int i = laser_mm.size(); i < static_cast<int>(tof_distance_labels_.size()); ++i) {
            setTofDistanceLabel(i, 0, true);
        }
        return;
    }
    int distance = obj.value("distance_mm").toInt(
        obj.value("tof_mm").toInt(obj.value("mm").toInt(obj.value("value").toInt(0))));
    if (distance <= 0) distance = obj.value("fl").toInt(0);
    const int index = obj.value("laser").toInt(0);
    setTofDistanceLabel(index, distance, obj.value("stale").toBool(false));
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
    const QString& request_json, bool success, const QString& response_json, const QString& detail) {
    if (pending_rpc_request_json_.isEmpty()
        || request_json != pending_rpc_request_json_) {
        return;
    }
    const QString action = pending_rpc_action_;
    pending_rpc_action_.clear();
    pending_rpc_request_json_.clear();
    if (action.isEmpty()) return;
    if (!success) {
        pending_save_chunks_.clear();
        pending_save_chunk_total_ = 0;
        setHardwareConfigStatus(
            QString::fromUtf8("下位机配置请求失败：%1").arg(detail), true);
        if (bridge_) emit bridge_->notification("warn", detail);
        return;
    }
    if (action == "save_denso_config") {
        if (!pending_save_chunks_.isEmpty()) {
            sendNextHardwareSaveChunk();
            return;
        }
        pending_save_chunk_total_ = 0;
        setHardwareConfigStatus(QString::fromUtf8("硬件配置已写入下位机 Flash，正在回读确认"));
        if (bridge_) {
            emit bridge_->notification(
                "info", QString::fromUtf8("硬件配置已写入下位机 Flash，正在回读确认"));
        }
        requestHardwareConfig();
        return;
    }
    if (action == "tof_snapshot") {
        const auto doc = QJsonDocument::fromJson(response_json.toUtf8());
        if (doc.isObject()) updateTofDistanceLabels(doc.object());
        setHardwareConfigStatus(QString::fromUtf8("TOF 距离读取完成"));
        return;
    }
    if (action == "defaults") {
        setHardwareConfigStatus(QString::fromUtf8("默认配置已写入下位机，正在回读确认"));
        requestHardwareConfig();
        return;
    }
    if (action == "reset") {
        setHardwareConfigStatus(QString::fromUtf8("重启命令已发送；下位机复位后请重新读取配置"));
        return;
    }
    if (action != "get") return;

    const auto doc = QJsonDocument::fromJson(response_json.toUtf8());
    if (!doc.isObject()) {
        setHardwareConfigStatus(QString::fromUtf8("下位机配置读取失败：返回内容不是 JSON 对象"), true);
        return;
    }
    const auto obj = doc.object();
    const auto cfg = obj.value("config").isObject() ? obj.value("config").toObject() : obj;
    if (denso_.rs485_drive_uart) denso_.rs485_drive_uart->setValue(cfg.value("rs485_drive_uart").toInt(2));
    const int laser_uart = cfg.contains("rs485_laser_uart")
        ? cfg.value("rs485_laser_uart").toInt(5)
        : cfg.value("rs485_tof_uart").toInt(5);
    if (denso_.rs485_tof_uart) denso_.rs485_tof_uart->setValue(laser_uart);
    if (denso_.rs485_door_uart) denso_.rs485_door_uart->setValue(cfg.value("rs485_door_uart").toInt(2));
    if (denso_.door_upper_addr) denso_.door_upper_addr->setValue(cfg.value("door_upper_addr").toInt(11));
    if (denso_.door_lower_addr) denso_.door_lower_addr->setValue(cfg.value("door_lower_addr").toInt(12));
    if (denso_.xyz_x_addr) denso_.xyz_x_addr->setValue(cfg.value("xyz_x_addr").toInt(1));
    if (denso_.xyz_y_addr) denso_.xyz_y_addr->setValue(cfg.value("xyz_y_addr").toInt(2));
    if (denso_.xyz_z1_addr) denso_.xyz_z1_addr->setValue(cfg.value("xyz_z1_addr").toInt(3));
    if (denso_.xyz_z2_addr) denso_.xyz_z2_addr->setValue(cfg.value("xyz_z2_addr").toInt(4));
    const auto xyz = cfg.value("xyz_addr").toArray();
    if (xyz.size() >= 4) {
        denso_.xyz_x_addr->setValue(xyz[0].toInt(1));
        denso_.xyz_y_addr->setValue(xyz[1].toInt(2));
        denso_.xyz_z1_addr->setValue(xyz[2].toInt(3));
        denso_.xyz_z2_addr->setValue(xyz[3].toInt(4));
    }
    const auto door_addr = cfg.value("door_addr").toArray();
    if (door_addr.size() >= 2) {
        denso_.door_upper_addr->setValue(door_addr[0].toInt(11));
        denso_.door_lower_addr->setValue(door_addr[1].toInt(12));
    }
    const auto laser_addr = cfg.value("laser_addr").toArray();
    if (laser_addr.size() >= static_cast<int>(laser_addr_cache_.size())) {
        for (int i = 0; i < static_cast<int>(laser_addr_cache_.size()); ++i) {
            laser_addr_cache_[i] = laser_addr[i].toInt((i == 0) ? 7 : i);
        }
    } else if (cfg.contains("tof_cabin_end_addr")) {
        laser_addr_cache_[0] = cfg.value("tof_cabin_end_addr").toInt(laser_addr_cache_[0]);
    }
    for (int i = 0; i < static_cast<int>(laser_addr_cache_.size()); ++i) {
        if (denso_.laser_addr[i]) denso_.laser_addr[i]->setValue(laser_addr_cache_[i]);
    }
    setSpinArray4(cfg.value("upper_door_position").toArray(), denso_.door_positions[0]);
    setSpinArray4(cfg.value("lower_door_position").toArray(), denso_.door_positions[1]);
    const auto slotArray = cfg.value("slot_positions").toArray();
    for (int slot = 0; slot < static_cast<int>(denso_.slot_positions.size()) && slot < slotArray.size(); ++slot) {
        setSpinArray4(slotArray[slot].toArray(), denso_.slot_positions[slot]);
    }
    if (denso_.bldc_speed_mv) denso_.bldc_speed_mv->setValue(cfg.value("bldc_speed_mv").toInt(2500));
    const auto laser_present = cfg.value("laser_present_mm").toArray();
    const auto laser_present_left_tol = cfg.value("laser_present_left_tol_mm").toArray();
    const auto laser_present_right_tol = cfg.value("laser_present_right_tol_mm").toArray();
    const auto laser_clear = cfg.value("laser_clear_mm").toArray();
    const auto slot_to_platform_present = cfg.value("slot_to_platform_present_mm").toArray();
    const auto slot_to_platform_present_left_tol = cfg.value("slot_to_platform_present_left_tol_mm").toArray();
    const auto slot_to_platform_present_right_tol = cfg.value("slot_to_platform_present_right_tol_mm").toArray();
    if (denso_.tof_full_mm) denso_.tof_full_mm->setValue(cfg.value("tof_full_mm").toInt(80));
    for (int i = 0; i < static_cast<int>(laser_addr_cache_.size()); ++i) {
        const int present_mm = i < laser_present.size()
            ? laser_present[i].toInt(350)
            : cfg.value("tof_present_mm").toInt(350);
        const int present_left_tol_mm = i < laser_present_left_tol.size()
            ? laser_present_left_tol[i].toInt(5)
            : 5;
        const int present_right_tol_mm = i < laser_present_right_tol.size()
            ? laser_present_right_tol[i].toInt(5)
            : 5;
        const int clear_mm = i < laser_clear.size()
            ? laser_clear[i].toInt(600)
            : cfg.value("tof_clear_mm").toInt(600);
        if (denso_.laser_present_mm[i]) denso_.laser_present_mm[i]->setValue(present_mm);
        if (denso_.laser_present_left_tol_mm[i]) denso_.laser_present_left_tol_mm[i]->setValue(present_left_tol_mm);
        if (denso_.laser_present_right_tol_mm[i]) denso_.laser_present_right_tol_mm[i]->setValue(present_right_tol_mm);
        if (denso_.laser_clear_mm[i]) denso_.laser_clear_mm[i]->setValue(clear_mm);
    }
    for (int i = 0; i < static_cast<int>(denso_.slot_to_platform_present_mm.size()); ++i) {
        const int present_mm = i < slot_to_platform_present.size()
            ? slot_to_platform_present[i].toInt(350)
            : 350;
        const int left_tol_mm = i < slot_to_platform_present_left_tol.size()
            ? slot_to_platform_present_left_tol[i].toInt(5)
            : 5;
        const int right_tol_mm = i < slot_to_platform_present_right_tol.size()
            ? slot_to_platform_present_right_tol[i].toInt(5)
            : 5;
        if (denso_.slot_to_platform_present_mm[i]) denso_.slot_to_platform_present_mm[i]->setValue(present_mm);
        if (denso_.slot_to_platform_present_left_tol_mm[i]) denso_.slot_to_platform_present_left_tol_mm[i]->setValue(left_tol_mm);
        if (denso_.slot_to_platform_present_right_tol_mm[i]) denso_.slot_to_platform_present_right_tol_mm[i]->setValue(right_tol_mm);
    }
    if (denso_.stable_samples) denso_.stable_samples->setValue(cfg.value("stable_samples").toInt(3));
    setChecksFromMask(denso_.home_polarity, cfg.value("home_polarity_mask").toInt(0x0F));
    setChecksFromMask(denso_.roller_dir_invert, cfg.value("roller_dir_invert_mask").toInt(0));
    setDoorSpinArray(cfg, "door_open_turns", denso_.door_motion[0].open_turns, denso_.door_motion[1].open_turns, 0);
    setDoorSpinArray(cfg, "door_open_pulses", denso_.door_motion[0].open_pulses, denso_.door_motion[1].open_pulses, 0);
    const int upperDoorOpenPosition = cfg.value("door_upper_open_position").toInt(
        doorOpenPositionFromConfig(cfg, "door_upper_open_position", 0, 0));
    const int lowerDoorOpenPosition = cfg.value("door_lower_open_position").toInt(
        doorOpenPositionFromConfig(cfg, "door_lower_open_position", 1, 0));
    setDoorOpenPositionEditors(denso_.door_motion[0], upperDoorOpenPosition);
    setDoorOpenPositionEditors(denso_.door_motion[1], lowerDoorOpenPosition);
    setDoorSpinArray(cfg, "door_close_turns", denso_.door_motion[0].close_turns, denso_.door_motion[1].close_turns, 0);
    setDoorSpinArray(cfg, "door_close_pulses", denso_.door_motion[0].close_pulses, denso_.door_motion[1].close_pulses, 0);
    setDoorSpinArray(cfg, "door_speed", denso_.door_motion[0].speed, denso_.door_motion[1].speed, 300);
    setDoorSpinArray(cfg, "door_accel", denso_.door_motion[0].accel, denso_.door_motion[1].accel, 100);
    setDoorSpinArray(cfg, "door_decel", denso_.door_motion[0].decel, denso_.door_motion[1].decel, 100);
    setDoorSpinArray(cfg, "door_timeout_ticks", denso_.door_motion[0].timeout_ticks, denso_.door_motion[1].timeout_ticks, 1000);
    if (denso_.xyz_home_speed) denso_.xyz_home_speed->setValue(cfg.value("xyz_home_speed").toInt(6000));
    setXyzJogSpeedArray(cfg.value("xyz_jog_speed").toArray(), denso_.xyz_jog_speed);
    if (denso_.xyz_home_timeout_ticks) denso_.xyz_home_timeout_ticks->setValue(cfg.value("xyz_home_timeout_ticks").toInt(6000));
    if (denso_.xyz_move_timeout_ticks) denso_.xyz_move_timeout_ticks->setValue(cfg.value("xyz_move_timeout_ticks").toInt(3000));
    if (denso_.xyz_position_tolerance) denso_.xyz_position_tolerance->setValue(cfg.value("xyz_position_tolerance").toInt(20));
    if (denso_.xyz_speed_zero_threshold) denso_.xyz_speed_zero_threshold->setValue(cfg.value("xyz_speed_zero_threshold").toInt(5));
    if (denso_.z_lift_pulses) denso_.z_lift_pulses->setValue(cfg.value("z_lift_pulses").toInt(180000));
    int y_plus_position = cfg.value("y_plus_position").toInt(0);
    if (y_plus_position == 0) y_plus_position = firstNonZeroAxisValue(slotArray, 1);
    int y_minus_position = cfg.value("y_minus_position").toInt(0);
    if (y_minus_position == 0) y_minus_position = firstNonZeroAxisValue(cfg.value("lower_door_position").toArray(), 1);
    if (denso_.y_mid_position) denso_.y_mid_position->setValue(cfg.value("y_mid_position").toInt(0));
    if (denso_.y_plus_position) denso_.y_plus_position->setValue(y_plus_position);
    if (denso_.y_minus_position) denso_.y_minus_position->setValue(y_minus_position);
    if (denso_.conveyor_to_platform_timeout_ticks) denso_.conveyor_to_platform_timeout_ticks->setValue(msFromTicks(cfg.value("conveyor_to_platform_timeout_ticks").toInt(1000)));
    if (denso_.platform_to_slot_timeout_ticks) denso_.platform_to_slot_timeout_ticks->setValue(msFromTicks(cfg.value("platform_to_slot_timeout_ticks").toInt(1000)));
    if (denso_.slot_to_platform_timeout_ticks) denso_.slot_to_platform_timeout_ticks->setValue(msFromTicks(cfg.value("slot_to_platform_timeout_ticks").toInt(1000)));
    if (denso_.platform_to_conveyor_timeout_ticks) denso_.platform_to_conveyor_timeout_ticks->setValue(msFromTicks(cfg.value("platform_to_conveyor_timeout_ticks").toInt(1000)));
    if (denso_.electric_latch_action_ticks) denso_.electric_latch_action_ticks->setValue(msFromTicks(cfg.value("electric_latch_action_ticks").toInt(1000)));
    setHardwareConfigStatus(QString::fromUtf8("下位机配置读取完成"));
}

} // namespace agv::ui
