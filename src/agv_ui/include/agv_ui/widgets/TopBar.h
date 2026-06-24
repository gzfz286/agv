#pragma once

#include <QFrame>
#include <QString>
class QLabel;
class QTimer;

namespace agv::ui {

class TopBar : public QFrame {
    Q_OBJECT
public:
    explicit TopBar(QWidget* parent = nullptr);

public slots:
    void showNotification(const QString& level, const QString& message);

private slots:
    void refresh();
    void tickClock();
    void clearNotification();

private:
    QLabel* lbl_title_{nullptr};
    QLabel* lbl_mode_{nullptr};
    QLabel* lbl_notice_{nullptr};
    QLabel* lbl_battery_{nullptr};
    QLabel* lbl_clock_{nullptr};
    QTimer* clock_timer_{nullptr};
    QTimer* notice_timer_{nullptr};
    QString last_battery_text_;
    QString last_battery_style_;
};

} // namespace agv::ui
