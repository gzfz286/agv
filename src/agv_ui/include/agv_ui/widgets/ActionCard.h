#pragma once

#include <QFrame>
class QLabel;

namespace agv::ui {

// Card-shaped clickable action: big icon + title + subtitle.
class ActionCard : public QFrame {
    Q_OBJECT
public:
    enum Variant { Primary, Success, Warning, Danger, Neutral };

    ActionCard(const QString& title, const QString& subtitle,
               const QString& iconChar, Variant v = Primary,
               QWidget* parent = nullptr);

    void setEnabled(bool on);

signals:
    void clicked();

protected:
    void mousePressEvent(QMouseEvent*) override;
    void mouseReleaseEvent(QMouseEvent*) override;
    void enterEvent(QEnterEvent*) override;
    void leaveEvent(QEvent*) override;

private:
    void applyStyle();

    QLabel* lbl_icon_{nullptr};
    QLabel* lbl_title_{nullptr};
    QLabel* lbl_sub_{nullptr};
    Variant var_;
    bool pressed_{false};
    bool hovered_{false};
    bool enabled_{true};
};

} // namespace agv::ui
