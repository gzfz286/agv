#include "agv_ui/pages/CruisePage.h"

#include "agv_ui/Theme.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QHBoxLayout>
#include <QLabel>
#include <QListWidget>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

CruisePage::CruisePage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(24, 20, 24, 20);
    root->setSpacing(16);

    auto* top = new QHBoxLayout;
    auto* back = new TouchButton(QString::fromUtf8("返回"), TouchButton::Ghost);
    back->setMinimumWidth(110);
    auto* title = new QLabel(QString::fromUtf8("巡航路线"));
    title->setFont(fontTitle());
    title->setStyleSheet(QString("color:%1;").arg(kText.name()));
    top->addWidget(back);
    top->addWidget(title, 1);
    root->addLayout(top);

    list_ = new QListWidget;
    list_->setStyleSheet(QString(
        "QListWidget { background:white; border:0; border-radius:10px; }"
        "QListWidget::item { padding:22px; color:%1; font-size:22px; border-bottom:1px solid %2; }"
        "QListWidget::item:selected { background:%3; color:white; }")
        .arg(kText.name(), kBorderSoft.name(), kAccent.name()));
    root->addWidget(list_, 1);

    auto* start = new TouchButton(QString::fromUtf8("启动巡航"), TouchButton::Primary);
    start->setMinimumHeight(kButtonHBig);
    root->addWidget(start);

    connect(back, &TouchButton::clicked, this, [this]() { emit backRequested(); });
    connect(start, &TouchButton::clicked, this, [this]() {
        const int row = list_->currentRow();
        if (row >= 0 && row < data_.cruise_routes.size()) {
            emit routeSelected(data_.cruise_routes[row].id);
        }
    });
}

void CruisePage::setNavigationData(const MapNavigationData& data) {
    data_ = data;
    rebuild();
}

void CruisePage::rebuild() {
    list_->clear();
    for (const auto& route : data_.cruise_routes) {
        list_->addItem(QString::fromUtf8("%1  (%2 个点)")
            .arg(route.name)
            .arg(route.point_ids.size()));
    }
    if (list_->count() > 0) list_->setCurrentRow(0);
}

} // namespace agv::ui
