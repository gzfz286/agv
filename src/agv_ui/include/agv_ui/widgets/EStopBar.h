#pragma once

#include <QFrame>
class QLabel;

namespace agv::ui {

class RosBridge;

// Bottom-anchored emergency stop bar - always visible, big red button.
class EStopBar : public QFrame {
    Q_OBJECT
public:
    explicit EStopBar(RosBridge* bridge, QWidget* parent = nullptr);

private slots:
    void onPressed();
    void refresh();

private:
    RosBridge* bridge_;
    QLabel*    lbl_state_{nullptr};
};

} // namespace agv::ui
