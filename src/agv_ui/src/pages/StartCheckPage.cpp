#include "agv_ui/pages/StartCheckPage.h"

#include "agv_ui/AppState.h"
#include "agv_ui/RosBridge.h"
#include "agv_ui/Theme.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QHBoxLayout>
#include <QLabel>
#include <QTimer>
#include <QVBoxLayout>
#include <cmath>

namespace agv::ui {

using namespace theme;

StartCheckPage::StartCheckPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(28, 22, 28, 22);
    root->setSpacing(18);

    auto* top = new QHBoxLayout;
    auto* back = new TouchButton(QString::fromUtf8("返回"), TouchButton::Ghost);
    back->setMinimumWidth(110);
    auto* title = new QLabel(QString::fromUtf8("起点确认"));
    title->setFont(fontTitle());
    title->setStyleSheet(QString("color:%1;").arg(kText.name()));
    top->addWidget(back);
    top->addWidget(title, 1);
    root->addLayout(top);

    auto* prompt = new QLabel(QString::fromUtf8("请将机器人推到起点位置，确认位置正确后开始导航。"));
    prompt->setWordWrap(true);
    prompt->setFont(fontHeadline());
    prompt->setStyleSheet(QString("color:%1;").arg(kText.name()));
    root->addWidget(prompt);

    status_ = new QLabel(QString::fromUtf8("等待检测"));
    status_->setAlignment(Qt::AlignCenter);
    status_->setFont(fontTitle());
    status_->setStyleSheet(QString("color:%1;").arg(kWarning.name()));
    root->addWidget(status_, 1);

    detail_ = new QLabel;
    detail_->setAlignment(Qt::AlignCenter);
    detail_->setFont(fontBody());
    detail_->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    root->addWidget(detail_);

    auto* relocalize = new TouchButton(QString::fromUtf8("已在起点，重置定位"), TouchButton::Warning);
    relocalize->setMinimumHeight(kButtonHBig);
    root->addWidget(relocalize);

    auto* ok = new TouchButton(QString::fromUtf8("确定并启动"), TouchButton::Primary);
    ok->setMinimumHeight(kButtonHBig);
    root->addWidget(ok);

    connect(back, &TouchButton::clicked, this, [this]() { emit backRequested(); });
    connect(relocalize, &TouchButton::clicked, this, [this]() {
        status_->setText(QString::fromUtf8("正在重置定位..."));
        status_->setStyleSheet(QString("color:%1;").arg(kWarning.name()));
        emit relocalizeAtStartRequested();
    });
    connect(ok, &TouchButton::clicked, this, &StartCheckPage::verifyStart);
    connect(&AppState::instance(), &AppState::changed, this, &StartCheckPage::refreshPose);
    refreshPose();
}

void StartCheckPage::setPendingTask(const MapNavigationData& data,
                                    const agv_msgs::msg::Task& task,
                                    const QString& target_name) {
    data_ = data;
    task_ = task;
    target_name_ = target_name;
    refreshPose();
}

void StartCheckPage::refreshPose() {
    double dist = 0.0;
    double yaw = 0.0;
    const bool ok = isStartPoseWithinTolerance(data_, AppState::instance().pose(), &dist, &yaw);
    status_->setText(ok ? QString::fromUtf8("起点位置正确")
                        : QString::fromUtf8("请推到起点"));
    status_->setStyleSheet(QString("color:%1;").arg(ok ? kSuccess.name() : kWarning.name()));
    detail_->setText(QString::fromUtf8("目标: %1\n距离误差 %2 m / 允许 %3 m，角度误差 %4 deg / 允许 %5 deg")
        .arg(target_name_)
        .arg(dist, 0, 'f', 2)
        .arg(data_.start_tolerance_position_m, 0, 'f', 2)
        .arg(yaw * 180.0 / M_PI, 0, 'f', 1)
        .arg(data_.start_tolerance_yaw_rad * 180.0 / M_PI, 0, 'f', 1));
}

void StartCheckPage::verifyStart() {
    double dist = 0.0;
    double yaw = 0.0;
    if (!isStartPoseWithinTolerance(data_, AppState::instance().pose(), &dist, &yaw)) {
        status_->setText(QString::fromUtf8("起点不正确"));
        status_->setStyleSheet(QString("color:%1;").arg(kDanger.name()));
        refreshPose();
        return;
    }
    emit startAccepted(task_, target_name_);
}

} // namespace agv::ui
