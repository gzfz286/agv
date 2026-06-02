#include "agv_ui/pages/DeliveryPage.h"

#include "agv_ui/Theme.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QScrollArea>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

DeliveryPage::DeliveryPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(24, 20, 24, 20);
    root->setSpacing(16);

    auto* top = new QHBoxLayout;
    auto* back = new TouchButton(QString::fromUtf8("返回"), TouchButton::Ghost);
    back->setMinimumWidth(110);
    auto* title = new QLabel(QString::fromUtf8("配送目标"));
    title->setFont(fontTitle());
    title->setStyleSheet(QString("color:%1;").arg(kText.name()));
    top->addWidget(back);
    top->addWidget(title, 1);
    root->addLayout(top);

    auto* scroll = new QScrollArea;
    scroll->setWidgetResizable(true);
    scroll->setFrameShape(QFrame::NoFrame);
    scroll->setStyleSheet("QScrollArea { background:transparent; }");
    auto* body = new QWidget;
    grid_ = new QGridLayout(body);
    grid_->setContentsMargins(2, 2, 2, 2);
    grid_->setSpacing(14);
    scroll->setWidget(body);
    root->addWidget(scroll, 1);

    empty_label_ = new QLabel(QString::fromUtf8("当前地图没有导航点"));
    empty_label_->setAlignment(Qt::AlignCenter);
    empty_label_->setFont(fontHeadline());
    empty_label_->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    root->addWidget(empty_label_, 1);
    empty_label_->hide();

    connect(back, &TouchButton::clicked, this, [this]() { emit backRequested(); });
}

void DeliveryPage::setNavigationData(const MapNavigationData& data) {
    data_ = data;
    rebuild();
}

void DeliveryPage::rebuild() {
    if (!grid_) return;
    while (auto* item = grid_->takeAt(0)) {
        delete item->widget();
        delete item;
    }
    empty_label_->setVisible(data_.nav_points.isEmpty());
    int row = 0;
    int col = 0;
    for (const auto& point : data_.nav_points) {
        auto* btn = new TouchButton(point.name, TouchButton::Ghost);
        btn->setMinimumHeight(92);
        btn->setProperty("point_id", point.id);
        grid_->addWidget(btn, row, col);
        connect(btn, &TouchButton::clicked, this, [this, id = point.id]() {
            emit pointSelected(id);
        });
        if (++col == 3) {
            col = 0;
            ++row;
        }
    }
    grid_->setRowStretch(row + 1, 1);
}

} // namespace agv::ui
