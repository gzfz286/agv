#include "agv_ui/pages/RunPage.h"

#include "agv_ui/AppState.h"
#include "agv_ui/RosBridge.h"
#include "agv_ui/TaskHistory.h"
#include "agv_ui/Theme.h"
#include "agv_ui/widgets/TouchButton.h"

#include "agv_msgs/msg/task_status.hpp"

#include <QHBoxLayout>
#include <QLabel>
#include <QProgressBar>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;
using TS = agv_msgs::msg::TaskStatus;

namespace {
QString stateText(int state) {
    switch (state) {
        case TS::STATE_RUNNING: return QString::fromUtf8("导航中");
        case TS::STATE_PAUSED: return QString::fromUtf8("等待确认");
        case TS::STATE_SUCCEEDED: return QString::fromUtf8("已完成");
        case TS::STATE_FAILED: return QString::fromUtf8("失败");
        case TS::STATE_CANCELLED: return QString::fromUtf8("已取消");
        default: return QString::fromUtf8("准备中");
    }
}

bool statusMatchesActiveTask(const agv_msgs::msg::TaskStatus& status,
                             const agv_msgs::msg::Task& task) {
    return !task.id.empty() && status.task_id == task.id;
}
}

RunPage::RunPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(28, 24, 28, 24);
    root->setSpacing(18);

    target_ = new QLabel(QString::fromUtf8("目标: -"));
    target_->setAlignment(Qt::AlignCenter);
    target_->setFont(fontTitle());
    target_->setStyleSheet(QString("color:%1;").arg(kText.name()));
    root->addWidget(target_);

    state_ = new QLabel(QString::fromUtf8("准备中"));
    state_->setAlignment(Qt::AlignCenter);
    state_->setFont(fontTitle());
    state_->setStyleSheet(QString("color:%1;").arg(kAccent.name()));
    root->addWidget(state_, 1);

    progress_ = new QProgressBar;
    progress_->setRange(0, 100);
    progress_->setTextVisible(false);
    progress_->setMinimumHeight(24);
    progress_->setStyleSheet(QString(
        "QProgressBar { background:#e2e8f0; border:0; border-radius:12px; }"
        "QProgressBar::chunk { background:%1; border-radius:12px; }")
        .arg(kAccent.name()));
    root->addWidget(progress_);

    detail_ = new QLabel;
    detail_->setAlignment(Qt::AlignCenter);
    detail_->setWordWrap(true);
    detail_->setFont(fontBody());
    detail_->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    root->addWidget(detail_);

    auto* row = new QHBoxLayout;
    row->setSpacing(14);
    cancel_ = new TouchButton(QString::fromUtf8("停止任务"), TouchButton::Warning);
    continue_ = new TouchButton(QString::fromUtf8("确认继续"), TouchButton::Primary);
    estop_ = new TouchButton(QString::fromUtf8("急停"), TouchButton::Danger);
    exit_ = new TouchButton(QString::fromUtf8("退出"), TouchButton::Primary);
    for (auto* button : {cancel_, continue_, estop_, exit_}) {
        button->setMinimumHeight(kButtonHBig);
    }
    row->addWidget(cancel_, 1);
    row->addWidget(continue_, 1);
    row->addWidget(estop_, 1);
    row->addWidget(exit_, 1);
    root->addLayout(row);

    connect(cancel_, &TouchButton::clicked, this, &RunPage::cancelCurrent);
    connect(continue_, &TouchButton::clicked, this, &RunPage::continueCurrent);
    connect(estop_, &TouchButton::clicked, bridge_, &RosBridge::requestEStop);
    connect(exit_, &TouchButton::clicked, this, &RunPage::exitCurrent);
    connect(&AppState::instance(), &AppState::changed, this, &RunPage::refresh);
    updateControlsForState(TS::STATE_IDLE);
}

void RunPage::setActiveTask(const agv_msgs::msg::Task& task, const QString& target_name) {
    task_ = task;
    target_name_ = target_name;
    started_at_ = QDateTime::currentDateTime();
    history_recorded_ = false;
    target_->setText(QString::fromUtf8("目标: %1").arg(target_name_));
    refresh();
}

void RunPage::refresh() {
    const auto ts = AppState::instance().taskStatus();
    if (!statusMatchesActiveTask(ts, task_)) {
        state_->setText(stateText(TS::STATE_IDLE));
        progress_->setValue(0);
        detail_->setText(QString());
        updateControlsForState(TS::STATE_IDLE);
        return;
    }
    state_->setText(stateText(ts.state));
    progress_->setValue(static_cast<int>(ts.progress * 100.0f));
    detail_->setText(QString::fromUtf8("路点 %1，动作 %2\n%3")
        .arg(ts.current_waypoint_index + 1)
        .arg(ts.current_action_index + 1)
        .arg(QString::fromStdString(ts.detail)));
    updateControlsForState(ts.state);
    maybeRecordFinished(ts, QString::fromStdString(ts.detail));
}

void RunPage::cancelCurrent() {
    bridge_->cancelTask(QString::fromStdString(task_.id));
}

void RunPage::continueCurrent() {
    bridge_->continueTask(QString::fromStdString(task_.id));
}

void RunPage::exitCurrent() {
    AppState::instance().setLightRunMode(false);
    emit finished();
}

void RunPage::maybeRecordFinished(const agv_msgs::msg::TaskStatus& status,
                                  const QString& detail_text) {
    if (history_recorded_) return;
    if (!statusMatchesActiveTask(status, task_)) return;
    const int state = status.state;
    if (state != TS::STATE_SUCCEEDED &&
        state != TS::STATE_FAILED &&
        state != TS::STATE_CANCELLED) {
        return;
    }
    history_recorded_ = true;

    TaskHistoryRecord record;
    record.started_at = started_at_.toString(Qt::ISODate);
    record.ended_at = QDateTime::currentDateTime().toString(Qt::ISODate);
    record.mode = task_.mode == agv_msgs::msg::Task::MODE_CRUISE ? "cruise" : "delivery";
    record.task_id = QString::fromStdString(task_.id);
    record.task_name = QString::fromStdString(task_.name);
    record.map_id = QString::fromStdString(task_.map_id);
    record.target = target_name_;
    record.result = stateText(state);
    record.cancelled = state == TS::STATE_CANCELLED;
    record.detail = detail_text;
    QString error;
    appendTaskHistory(defaultTaskHistoryDir(), record, &error);
    AppState::instance().setLightRunMode(false);
    updateControlsForState(state);
}

void RunPage::updateControlsForState(int state) {
    const bool terminal = state == TS::STATE_SUCCEEDED ||
                          state == TS::STATE_FAILED ||
                          state == TS::STATE_CANCELLED;
    if (cancel_) cancel_->setVisible(!terminal);
    if (continue_) {
        continue_->setVisible(!terminal);
        continue_->setEnabled(state == TS::STATE_PAUSED);
    }
    if (estop_) estop_->setVisible(!terminal);
    if (exit_) exit_->setVisible(terminal);
}

} // namespace agv::ui
