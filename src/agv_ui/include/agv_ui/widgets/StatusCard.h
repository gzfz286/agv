#pragma once

#include <QFrame>
class QLabel;

namespace agv::ui {

// Flat status card: small label on top, big value, small subtext.
// No stripe, no border, no divider lines. Drop shadow via QGraphicsDropShadowEffect.
class StatusCard : public QFrame {
    Q_OBJECT
public:
    explicit StatusCard(const QString& label, QWidget* parent = nullptr);
    void setValue(const QString& v, const QString& unit = QString());
    void setAccent(const QColor& c);   // colors only the value text
    void setSubtext(const QString& s);

private:
    QLabel* lbl_label_{nullptr};
    QLabel* lbl_value_{nullptr};
    QLabel* lbl_unit_{nullptr};
    QLabel* lbl_sub_{nullptr};
    QColor  accent_;
};

} // namespace agv::ui
