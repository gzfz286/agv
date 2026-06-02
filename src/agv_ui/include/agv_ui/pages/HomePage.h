#pragma once

#include <QWidget>

namespace agv::ui {
class RosBridge;

class HomePage : public QWidget {
    Q_OBJECT
public:
    explicit HomePage(RosBridge* bridge, QWidget* parent = nullptr);

signals:
    void deliveryRequested();
    void cruiseRequested();
    void manualRequested();
    void historyRequested();
    void settingsRequested();

private:
    RosBridge* bridge_;
};

} // namespace agv::ui
