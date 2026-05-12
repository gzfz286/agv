#include "agv_ui/pages/TasksPage.h"
#include "agv_ui/widgets/TouchButton.h"
#include "agv_ui/widgets/ConfirmDialog.h"
#include "agv_ui/Theme.h"
#include "agv_ui/AppState.h"
#include "agv_ui/RosBridge.h"

#include "agv_msgs/msg/task.hpp"

#include <QHBoxLayout>
#include <QVBoxLayout>
#include <QListWidget>
#include <QLabel>
#include <QFrame>

namespace agv::ui {

using namespace theme;

TasksPage::TasksPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {

    auto* root = new QHBoxLayout(this);
    root->setContentsMargins(20, 20, 20, 20);
    root->setSpacing(kCardGap);

    // ---- Left: task list card ----
    auto* leftCard = new QFrame;
    leftCard->setStyleSheet(qssCard());
    auto* leftLay = new QVBoxLayout(leftCard);
    leftLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    leftLay->setSpacing(10);

    auto* hdr = new QHBoxLayout;
    auto* lblHd = new QLabel("任务库");
    lblHd->setFont(fontHeadline());
    hdr->addWidget(lblHd);
    hdr->addStretch(1);
    auto* btnRefresh = new TouchButton("刷新", TouchButton::Ghost);
    btnRefresh->setMinimumWidth(100);
    btnRefresh->setMinimumHeight(48);
    hdr->addWidget(btnRefresh);
    leftLay->addLayout(hdr);

    list_ = new QListWidget;
    list_->setStyleSheet(QString(
        "QListWidget { background:%1; border:1px solid %2; border-radius:8px; }"
        "QListWidget::item { padding:14px; color:%3; font-size:14px; "
        "                    border-bottom:1px solid %4; }"
        "QListWidget::item:selected { background:%5; color:white; }"
    ).arg("#f8fafc", kBorderSoft.name(), kText.name(),
          kBorderSoft.name(), kAccent.name()));
    leftLay->addWidget(list_, 1);

    root->addWidget(leftCard, 3);

    // ---- Right: detail + actions card ----
    auto* rightCard = new QFrame;
    rightCard->setStyleSheet(qssCard());
    auto* rightLay = new QVBoxLayout(rightCard);
    rightLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    rightLay->setSpacing(12);

    auto* lblDH = new QLabel("任务详情");
    lblDH->setFont(fontHeadline());
    rightLay->addWidget(lblDH);

    lbl_detail_ = new QLabel("从左侧选择任务");
    lbl_detail_->setWordWrap(true);
    lbl_detail_->setAlignment(Qt::AlignTop);
    lbl_detail_->setFont(fontBody());
    lbl_detail_->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    rightLay->addWidget(lbl_detail_, 1);

    auto* btnRow = new QHBoxLayout;
    btnRow->setSpacing(10);
    auto* btnStart  = new TouchButton("▶  开始", TouchButton::Success);
    auto* btnCancel = new TouchButton("■  停止", TouchButton::Warning);
    btnStart->setMinimumHeight(kButtonHBig);
    btnCancel->setMinimumHeight(kButtonHBig);
    btnRow->addWidget(btnStart, 1);
    btnRow->addWidget(btnCancel, 1);
    rightLay->addLayout(btnRow);

    root->addWidget(rightCard, 2);

    connect(btnRefresh, &TouchButton::clicked, this, &TasksPage::onRefresh);
    connect(btnStart,   &TouchButton::clicked, this, &TasksPage::onStartSelected);
    connect(btnCancel,  &TouchButton::clicked, this, &TasksPage::onCancelSelected);
    connect(list_,      &QListWidget::itemSelectionChanged,
            this, &TasksPage::onSelectionChanged);
    connect(&AppState::instance(), &AppState::taskListUpdated,
            this, &TasksPage::onTaskListUpdated);

    onRefresh();
}

void TasksPage::onRefresh() {
    bridge_->refreshTaskList();

    // Until task service responds with real list, show local demo entries
    auto tasks = AppState::instance().tasks();
    if (tasks.empty()) {
        list_->clear();
        list_->addItem("等待任务列表... (检查 agv_task 节点是否启动)");
    }
}

void TasksPage::onTaskListUpdated() {
    list_->clear();
    auto tasks = AppState::instance().tasks();
    for (const auto& t : tasks) {
        QString tag = t.mode == 0 ? "[配送]" : "[巡航]";
        QString item = QString("%1  %2  (%3 个目标点)")
            .arg(tag, QString::fromStdString(t.name)).arg(t.waypoints.size());
        list_->addItem(item);
    }
    if (!tasks.empty()) list_->setCurrentRow(0);
}

void TasksPage::onSelectionChanged() {
    int idx = list_->currentRow();
    auto tasks = AppState::instance().tasks();
    if (idx < 0 || idx >= (int)tasks.size()) {
        lbl_detail_->setText("从左侧选择任务");
        return;
    }
    const auto& t = tasks[idx];
    QString s = QString("名称: %1\nID: %2\n模式: %3\n目标点数量: %4\n"
                        "失败策略: %5\n最大重试: %6\n地图: %7\n\n目标点:\n")
        .arg(QString::fromStdString(t.name), QString::fromStdString(t.id),
             t.mode == 0 ? "配送" : "巡航")
        .arg(t.waypoints.size())
        .arg(t.on_fail == 0 ? "重试" : t.on_fail == 1 ? "跳过" : "中止")
        .arg(t.max_retries)
        .arg(QString::fromStdString(t.map_id));
    for (size_t i = 0; i < t.waypoints.size(); ++i) {
        const auto& w = t.waypoints[i];
        s += QString("  %1. %2  (x=%3, y=%4) — %5 个动作\n")
            .arg(i + 1).arg(QString::fromStdString(w.name))
            .arg(w.pose.x, 0, 'f', 2).arg(w.pose.y, 0, 'f', 2)
            .arg(w.actions_on_arrival.size());
    }
    lbl_detail_->setText(s);
}

void TasksPage::onStartSelected() {
    int idx = list_->currentRow();
    auto tasks = AppState::instance().tasks();
    if (idx < 0 || idx >= (int)tasks.size()) return;
    const auto& t = tasks[idx];
    if (ConfirmDialog::ask(this, "开始任务",
        QString("确认开始任务: %1?").arg(QString::fromStdString(t.name)))) {
        bridge_->startTask(t);
    }
}

void TasksPage::onCancelSelected() {
    auto ts = AppState::instance().taskStatus();
    if (ConfirmDialog::ask(this, "停止任务", "确认停止当前任务?", "停止", "继续")) {
        bridge_->cancelTask(QString::fromStdString(ts.task_id));
    }
}

} // namespace agv::ui
