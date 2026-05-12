#include "agv_ui/widgets/ActionCard.h"
#include "agv_ui/Theme.h"

#include <QHBoxLayout>
#include <QVBoxLayout>
#include <QLabel>
#include <QMouseEvent>
#include <QGraphicsDropShadowEffect>

namespace agv::ui {

using namespace theme;

ActionCard::ActionCard(const QString& title, const QString& subtitle,
                       const QString& iconChar, Variant v, QWidget* parent)
    : QFrame(parent), var_(v) {
    setMinimumHeight(110);
    setCursor(Qt::PointingHandCursor);

    auto* shadow = new QGraphicsDropShadowEffect(this);
    shadow->setBlurRadius(18);
    shadow->setOffset(0, 2);
    shadow->setColor(QColor(15, 23, 42, 22));
    setGraphicsEffect(shadow);

    auto* root = new QHBoxLayout(this);
    root->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    root->setSpacing(kCardPad);

    lbl_icon_ = new QLabel(iconChar);
    QFont f; f.setPointSize(34); f.setWeight(QFont::Bold);
    lbl_icon_->setFont(f);
    lbl_icon_->setFixedWidth(64);
    lbl_icon_->setAlignment(Qt::AlignCenter);
    lbl_icon_->setStyleSheet("background:transparent;");
    root->addWidget(lbl_icon_);

    auto* col = new QVBoxLayout;
    col->setSpacing(2);
    lbl_title_ = new QLabel(title);
    lbl_title_->setFont(fontHeadline());
    lbl_title_->setStyleSheet(QString("color:%1; background:transparent;").arg(kText.name()));
    lbl_sub_   = new QLabel(subtitle);
    lbl_sub_->setFont(fontCaption());
    lbl_sub_->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    col->addWidget(lbl_title_);
    col->addWidget(lbl_sub_);
    col->addStretch(1);
    root->addLayout(col, 1);

    applyStyle();
}

void ActionCard::setEnabled(bool on) { enabled_ = on; applyStyle(); }

void ActionCard::applyStyle() {
    QColor accent;
    switch (var_) {
        case Primary: accent = kAccent;  break;
        case Success: accent = kSuccess; break;
        case Warning: accent = kWarning; break;
        case Danger:  accent = kDanger;  break;
        case Neutral: accent = QColor("#475569"); break;
    }
    // Light background, faint accent tint when pressed/hover
    QColor bg = pressed_ ? QColor(accent.red(), accent.green(), accent.blue(), 35)
              : hovered_ ? QColor(accent.red(), accent.green(), accent.blue(), 18)
              : kBgSurface;
    int alpha = enabled_ ? 255 : 90;

    lbl_icon_->setStyleSheet(QString("color:%1; background:transparent;").arg(accent.name()));
    QColor fg = kText; fg.setAlpha(alpha);
    lbl_title_->setStyleSheet(QString("color:rgba(%1,%2,%3,%4); background:transparent;")
        .arg(fg.red()).arg(fg.green()).arg(fg.blue()).arg(alpha));

    setStyleSheet(QString(
        "ActionCard { background:%1; border:none; border-radius:%2px; }"
    ).arg(bg.name(QColor::HexArgb)).arg(kCardRadius));
}

void ActionCard::mousePressEvent(QMouseEvent* e) {
    if (e->button() == Qt::LeftButton && enabled_) { pressed_ = true; applyStyle(); }
}
void ActionCard::mouseReleaseEvent(QMouseEvent* e) {
    bool wasPressed = pressed_;
    pressed_ = false; applyStyle();
    if (wasPressed && enabled_ && rect().contains(e->pos())) emit clicked();
}
void ActionCard::enterEvent(QEnterEvent*) { hovered_ = true;  applyStyle(); }
void ActionCard::leaveEvent(QEvent*)      { hovered_ = false; applyStyle(); }

} // namespace agv::ui
