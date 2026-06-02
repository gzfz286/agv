#include "agv_ui/widgets/HoldButton.h"
#include "agv_ui/Theme.h"

#include <QEvent>
#include <QMouseEvent>
#include <QTouchEvent>

namespace agv::ui {

using namespace theme;

HoldButton::HoldButton(const QString& text, Variant v, QWidget* parent)
    : QPushButton(text, parent), var_(v) {
    setMinimumHeight(96);
    setMinimumWidth(96);
    setAttribute(Qt::WA_AcceptTouchEvents, true);
    setCursor(Qt::PointingHandCursor);
    setFocusPolicy(Qt::NoFocus);
    QFont f; f.setPointSize(15); f.setWeight(QFont::DemiBold);
    setFont(f);
    applyStyle();
}

void HoldButton::setVariant(Variant v) { var_ = v; applyStyle(); }
void HoldButton::setBigIcon(const QString& iconChar) {
    setText(iconChar + "\n" + text());
}

void HoldButton::applyStyle() {
    QColor bg, hov, fg = QColor("#ffffff");
    switch (var_) {
        case Primary: bg = kAccent;  hov = kAccentHover; break;
        case Success: bg = kSuccess; hov = QColor("#15803d"); break;
        case Warning: bg = kWarning; hov = QColor("#b45309"); break;
        case Danger:  bg = kDanger;  hov = QColor("#b91c1c"); break;
        case Neutral: bg = QColor("#475569"); hov = QColor("#334155"); break;
    }
    QColor pr = hov.darker(110);
    QString style = QString(
        "QPushButton { background:%1; color:%2; border:none; border-radius:14px; "
        "              padding:8px 12px; }"
        "QPushButton:hover    { background:%3; }"
        "QPushButton:pressed  { background:%4; }"
        "QPushButton:disabled { background:#e2e8f0; color:#94a3b8; }")
        .arg(bg.name(), fg.name(), hov.name(), pr.name());
    setStyleSheet(style);
}

void HoldButton::beginHold() {
    if (pressed_) return;
    pressed_ = true;
    setDown(true);
    emit pressed();
}

void HoldButton::endHold() {
    if (!pressed_) return;
    pressed_ = false;
    setDown(false);
    emit released();
}

bool HoldButton::event(QEvent* event) {
    if (event->type() == QEvent::TouchBegin ||
        event->type() == QEvent::TouchUpdate ||
        event->type() == QEvent::TouchEnd ||
        event->type() == QEvent::TouchCancel) {
        if (event->type() == QEvent::TouchBegin) {
            beginHold();
            event->accept();
            return true;
        }
        if (event->type() == QEvent::TouchUpdate) {
            auto* touch = static_cast<QTouchEvent*>(event);
            if (!touch->points().isEmpty()) {
                const QPointF pos = touch->points().first().position();
                if (!rect().contains(pos.toPoint())) {
                    endHold();
                }
            }
            event->accept();
            return true;
        }
        endHold();
        event->accept();
        return true;
    }
    return QPushButton::event(event);
}

void HoldButton::mousePressEvent(QMouseEvent* e) {
    if (e->button() == Qt::LeftButton) {
        beginHold();
        e->accept();
        return;
    }
    QPushButton::mousePressEvent(e);
}
void HoldButton::mouseReleaseEvent(QMouseEvent* e) {
    if (e->button() == Qt::LeftButton) {
        endHold();
        e->accept();
        return;
    }
    QPushButton::mouseReleaseEvent(e);
}
void HoldButton::leaveEvent(QEvent* e) {
    // Treat dragging out as release so robot stops.
    endHold();
    QPushButton::leaveEvent(e);
}

} // namespace agv::ui
