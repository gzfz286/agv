#include "agv_ui/pages/HistoryPage.h"

#include "agv_ui/TaskHistory.h"
#include "agv_ui/Theme.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QHBoxLayout>
#include <QLabel>
#include <QListWidget>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

HistoryPage::HistoryPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(24, 20, 24, 20);
    root->setSpacing(16);

    auto* top = new QHBoxLayout;
    auto* back = new TouchButton(QString::fromUtf8("返回"), TouchButton::Ghost);
    back->setMinimumWidth(110);
    auto* title = new QLabel(QString::fromUtf8("导航历史"));
    title->setFont(fontTitle());
    title->setStyleSheet(QString("color:%1;").arg(kText.name()));
    top->addWidget(back);
    top->addWidget(title, 1);
    root->addLayout(top);

    list_ = new QListWidget;
    list_->setStyleSheet(QString(
        "QListWidget { background:white; border:0; border-radius:10px; }"
        "QListWidget::item { padding:16px; color:%1; font-size:18px; border-bottom:1px solid %2; }")
        .arg(kText.name(), kBorderSoft.name()));
    root->addWidget(list_, 1);

    connect(back, &TouchButton::clicked, this, [this]() { emit backRequested(); });
    reload();
}

void HistoryPage::reload() {
    list_->clear();
    QString error;
    const auto rows = readTaskHistory(defaultTaskHistoryDir(), 200, &error);
    for (const auto& row : rows) {
        list_->addItem(QString::fromUtf8("%1  %2  %3\n地图:%4  目标:%5  %6")
            .arg(row.started_at, row.mode, row.result, row.map_id, row.target, row.detail));
    }
    if (rows.isEmpty()) {
        list_->addItem(QString::fromUtf8("暂无历史记录"));
    }
}

} // namespace agv::ui
