#include "agv_ui/pages/HomePage.h"
#include "agv_ui/widgets/StatusCard.h"
#include "agv_ui/widgets/ActionCard.h"
#include "agv_ui/widgets/ConfirmDialog.h"
#include "agv_ui/Theme.h"
#include "agv_ui/AppState.h"
#include "agv_ui/RosBridge.h"

#include "agv_msgs/msg/task_status.hpp"

#include <QVBoxLayout>
#include <QHBoxLayout>
#include <QGridLayout>
#include <QLabel>
#include <cmath>

namespace agv::ui {

using namespace theme;

HomePage::HomePage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {

    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(20, 20, 20, 20);
    root->setSpacing(kCardGap);

    // ---- Top row: 4 status cards ----
    auto* topRow = new QHBoxLayout;
    topRow->setSpacing(kCardGap);

    card_battery_ = new StatusCard("电量");
    card_battery_->setAccent(kSuccess);
    topRow->addWidget(card_battery_, 1);

    card_pose_ = new StatusCard("位置");
    card_pose_->setAccent(kInfo);
    topRow->addWidget(card_pose_, 1);

    card_speed_ = new StatusCard("速度");
    card_speed_->setAccent(kAccent);
    topRow->addWidget(card_speed_, 1);

    card_task_ = new StatusCard("当前任务");
    card_task_->setAccent(kWarning);
    topRow->addWidget(card_task_, 1);

    root->addLayout(topRow);

    // ---- Bottom: quick actions (large grid of cards) ----
    auto* gridFrame = new QFrame;
    gridFrame->setStyleSheet(qssCard());
    auto* gridLay = new QVBoxLayout(gridFrame);
    gridLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    gridLay->setSpacing(12);

    auto* lblHead = new QLabel("快捷操作");
    lblHead->setFont(fontHeadline());
    lblHead->setStyleSheet(QString("color:%1;").arg(kText.name()));
    gridLay->addWidget(lblHead);

    auto* grid = new QGridLayout;
    grid->setSpacing(kCardGap);

    auto* a1 = new ActionCard("开始配送", "选择任务列表中已选中的任务",
                              "▶", ActionCard::Success);
    auto* a2 = new ActionCard("巡航模式", "按预设路线循环", "↻", ActionCard::Primary);
    auto* a3 = new ActionCard("返回充电", "回到充电桩", "⌂", ActionCard::Warning);
    auto* a4 = new ActionCard("开始建图", "进入 SLAM 建图模式", "✚", ActionCard::Neutral);
    auto* a5 = new ActionCard("停止任务", "中止当前正在执行的任务", "■", ActionCard::Neutral);
    auto* a6 = new ActionCard("打开仓门", "向下位机发送开门命令", "⛀", ActionCard::Neutral);

    grid->addWidget(a1, 0, 0);
    grid->addWidget(a2, 0, 1);
    grid->addWidget(a3, 0, 2);
    grid->addWidget(a4, 1, 0);
    grid->addWidget(a5, 1, 1);
    grid->addWidget(a6, 1, 2);
    gridLay->addLayout(grid);
    gridLay->addStretch(1);

    root->addWidget(gridFrame, 1);

    // Wire actions
    connect(a1, &ActionCard::clicked, this, [this]() {
        if (ConfirmDialog::ask(this, "开始配送", "确认开始配送任务？")) {
            auto tasks = AppState::instance().tasks();
            if (!tasks.empty()) bridge_->startTask(tasks.front());
        }
    });
    connect(a2, &ActionCard::clicked, this, [this]() {
        if (ConfirmDialog::ask(this, "巡航模式", "切换到巡航模式？"))
            bridge_->startTaskById("cruise_default");
    });
    connect(a3, &ActionCard::clicked, this, [this]() {
        if (ConfirmDialog::ask(this, "返回充电", "确认返回充电桩？"))
            bridge_->requestReturnHome();
    });
    connect(a4, &ActionCard::clicked, this, [this]() {
        if (ConfirmDialog::ask(this, "开始建图", "进入建图模式？请确保环境安全。"))
            bridge_->requestStartMapping();
    });
    connect(a5, &ActionCard::clicked, this, [this]() {
        bridge_->cancelTask("");
    });
    connect(a6, &ActionCard::clicked, this, [this]() {
        // P3: dispatch via /mcu_command topic
    });

    connect(&AppState::instance(), &AppState::changed, this, &HomePage::refresh);
    refresh();
}

void HomePage::refresh() {
    auto& s = AppState::instance();

    auto bat = s.battery();
    if (bat.stamp.sec == 0 && bat.stamp.nanosec == 0) {
        card_battery_->setValue("—", "");
        card_battery_->setSubtext("等待 /battery_state");
        card_battery_->setAccent(kTextMute);
    } else {
        card_battery_->setValue(QString::number(bat.soc, 'f', 0), "%");
        card_battery_->setSubtext(QString("%1V  %2°C  %3").arg(bat.voltage, 0, 'f', 2)
            .arg(bat.temperature, 0, 'f', 1)
            .arg(bat.charging ? "充电中" : "放电"));
        card_battery_->setAccent(bat.soc > 30 ? kBatteryOk
                                   : bat.soc > 15 ? kBatteryLow : kBatteryCrit);
    }

    auto p = s.pose();
    card_pose_->setValue(QString("%1, %2").arg(p.x, 0, 'f', 1).arg(p.y, 0, 'f', 1), "m");
    card_pose_->setSubtext(QString("航向 %1°").arg(p.theta * 180.0 / M_PI, 0, 'f', 0));

    // Speed - placeholder until /odom integrated
    card_speed_->setValue("0.00", "m/s");
    card_speed_->setSubtext("线速度 / 角速度");

    auto ts = s.taskStatus();
    using TS = agv_msgs::msg::TaskStatus;
    QString stateText;
    switch (ts.state) {
        case TS::STATE_IDLE:      stateText = "无任务"; break;
        case TS::STATE_RUNNING:   stateText = "运行中"; break;
        case TS::STATE_PAUSED:    stateText = "暂停";   break;
        case TS::STATE_SUCCEEDED: stateText = "已完成"; break;
        case TS::STATE_FAILED:    stateText = "失败";   break;
        case TS::STATE_CANCELLED: stateText = "已取消"; break;
        default: stateText = "未知";
    }
    card_task_->setValue(stateText);
    card_task_->setSubtext(ts.task_id.empty() ? "等待任务"
                          : QString("ID %1, 路径点 %2").arg(QString::fromStdString(ts.task_id))
                              .arg(ts.current_waypoint_index));
}

} // namespace agv::ui
