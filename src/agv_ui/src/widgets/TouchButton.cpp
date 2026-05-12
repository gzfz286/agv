#include "agv_ui/widgets/TouchButton.h"
#include "agv_ui/Theme.h"

#include <QMouseEvent>

namespace agv::ui {

using namespace theme;

TouchButton::TouchButton(const QString& text, Variant v, QWidget* parent)
    : QPushButton(text, parent), var_(v) {
    setMinimumHeight(kButtonHMed);
    setCursor(Qt::PointingHandCursor);
    setFont(fontButton());
    setFocusPolicy(Qt::NoFocus);
    applyStyle();
}

void TouchButton::setVariant(Variant v) { var_ = v; applyStyle(); }

void TouchButton::setIconText(const QString& iconChar) {
    icon_ = iconChar;
    setText(icon_ + "  " + text());
}

void TouchButton::applyStyle() {
    QColor bg, hov, fg = QColor("#ffffff");
    switch (var_) {
        case Primary: bg = kAccent;  hov = kAccentHover; break;
        case Success: bg = kSuccess; hov = QColor("#15803d"); break;
        case Warning: bg = kWarning; hov = QColor("#b45309"); break;
        case Danger:  bg = kDanger;  hov = QColor("#b91c1c"); break;
        case Ghost:   bg = QColor("#ffffff"); hov = kBgHover; fg = kText; break;
    }

    QString border = (var_ == Ghost) ? QString("border:1px solid %1;").arg(kBorder.name())
                                     : "border:none;";
    setStyleSheet(QString(
        "QPushButton { background:%1; color:%2; %3 border-radius:10px; padding:0 18px; }"
        "QPushButton:hover    { background:%4; }"
        "QPushButton:pressed  { background:%4; padding-top:2px; }"
        "QPushButton:disabled { background:#e2e8f0; color:#94a3b8; border:none; }"
    ).arg(bg.name(), fg.name(), border, hov.name()));
}

void TouchButton::mousePressEvent(QMouseEvent* e)   { QPushButton::mousePressEvent(e); }
void TouchButton::mouseReleaseEvent(QMouseEvent* e) { QPushButton::mouseReleaseEvent(e); }

} // namespace agv::ui
