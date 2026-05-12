#include "agv_ui/widgets/StatusCard.h"
#include "agv_ui/Theme.h"

#include <QVBoxLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QGraphicsDropShadowEffect>

namespace agv::ui {

using namespace theme;

StatusCard::StatusCard(const QString& label, QWidget* parent)
    : QFrame(parent), accent_(kText) {

    setStyleSheet(qssCard());
    setMinimumHeight(118);

    // Subtle elevation shadow for "card on paper" feel
    auto* shadow = new QGraphicsDropShadowEffect(this);
    shadow->setBlurRadius(18);
    shadow->setOffset(0, 2);
    shadow->setColor(QColor(15, 23, 42, 22));
    setGraphicsEffect(shadow);

    auto* col = new QVBoxLayout(this);
    col->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    col->setSpacing(2);

    lbl_label_ = new QLabel(label);
    lbl_label_->setFont(fontStatLabel());
    lbl_label_->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    col->addWidget(lbl_label_);

    auto* row = new QHBoxLayout;
    row->setSpacing(6);
    row->setContentsMargins(0, 4, 0, 0);
    lbl_value_ = new QLabel("—");
    lbl_value_->setFont(fontStatNumber());
    lbl_value_->setStyleSheet(QString("color:%1; background:transparent;").arg(kText.name()));
    lbl_unit_ = new QLabel("");
    lbl_unit_->setFont(fontBody());
    lbl_unit_->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    lbl_unit_->setAlignment(Qt::AlignBottom);
    row->addWidget(lbl_value_, 0, Qt::AlignBottom);
    row->addWidget(lbl_unit_, 0, Qt::AlignBottom);
    row->addStretch(1);
    col->addLayout(row);

    lbl_sub_ = new QLabel("");
    lbl_sub_->setFont(fontCaption());
    lbl_sub_->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextMute.name()));
    col->addWidget(lbl_sub_);
    col->addStretch(1);
}

void StatusCard::setValue(const QString& v, const QString& unit) {
    lbl_value_->setText(v);
    lbl_unit_->setText(unit);
}

void StatusCard::setAccent(const QColor& c) {
    accent_ = c;
    lbl_value_->setStyleSheet(QString("color:%1; background:transparent;").arg(c.name()));
}

void StatusCard::setSubtext(const QString& s) { lbl_sub_->setText(s); }

} // namespace agv::ui
