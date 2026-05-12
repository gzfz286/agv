#include "agv_ui/pages/DebugPage.h"
#include "agv_ui/widgets/ScanCanvas.h"
#include "agv_ui/widgets/LogPanel.h"
#include "agv_ui/widgets/TouchButton.h"
#include "agv_ui/Theme.h"
#include "agv_ui/RosBridge.h"

#include <QHBoxLayout>
#include <QVBoxLayout>
#include <QSplitter>
#include <QLabel>
#include <QFrame>

namespace agv::ui {

using namespace theme;

DebugPage::DebugPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {

    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(20, 20, 20, 20);
    root->setSpacing(kCardGap);

    auto* split = new QSplitter(Qt::Horizontal);

    // ---- Left: scan canvas card ----
    auto* leftCard = new QFrame;
    leftCard->setStyleSheet(qssCard());
    auto* leftLay = new QVBoxLayout(leftCard);
    leftLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    leftLay->setSpacing(8);

    auto* hd = new QLabel("实时点云 (/scan)");
    hd->setFont(fontHeadline());
    leftLay->addWidget(hd);

    scan_ = new ScanCanvas;
    leftLay->addWidget(scan_, 1);

    split->addWidget(leftCard);

    // ---- Right: log card ----
    auto* rightCard = new QFrame;
    rightCard->setStyleSheet(qssCard());
    auto* rightLay = new QVBoxLayout(rightCard);
    rightLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    rightLay->setSpacing(8);

    auto* hd2 = new QLabel("系统日志");
    hd2->setFont(fontHeadline());
    rightLay->addWidget(hd2);

    log_ = new LogPanel;
    rightLay->addWidget(log_, 1);

    split->addWidget(rightCard);
    split->setStretchFactor(0, 3);
    split->setStretchFactor(1, 2);

    root->addWidget(split, 1);

    connect(bridge_, &RosBridge::notification, log_, &LogPanel::append);
    log_->append("info", "调试页面就绪。订阅: /scan /battery_state /safety_state /robot_pose /task_status");
}

} // namespace agv::ui
